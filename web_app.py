import uuid
from http import HTTPStatus
from pathlib import Path
from typing import Any

from fastapi import Cookie, Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel

from auth_store import (
    SESSION_COOKIE,
    authenticate_user,
    create_session,
    create_user,
    delete_session,
    get_user_by_session,
    init_auth_store,
)
from base_graph import dump_json, get_agent, get_thread_state, thread_config
from thread_store import (
    delete_thread,
    get_thread,
    init_thread_store,
    list_threads,
    make_preview,
    make_thread_title,
    rename_thread,
    upsert_thread,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="LangGraph Interrupt Demo")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ChatRequest(BaseModel):
    """向线程发送用户消息时使用的请求体。"""
    message: str


class ResumeRequest(BaseModel):
    """恢复被 interrupt 中断的图执行时使用的请求体。"""
    resume: Any


class AuthRequest(BaseModel):
    """用户注册和登录共用的请求体。"""
    username: str
    password: str


class ThreadUpdateRequest(BaseModel):
    """重命名线程时使用的请求体。"""
    title: str


def sse_event(payload: dict[str, Any]) -> str:
    """把一个 JSON payload 格式化成 SSE 的 ``data:`` 事件文本。

    Args:
        payload: 可序列化的事件数据。

    Returns:
        可直接被 ``StreamingResponse`` 持续 yield 的文本块。
    """
    return f"data: {dump_json(payload)}\n\n"


def content_to_text(content: Any) -> str:
    """把 LangChain 风格的 content 结构压平成纯文本。

    Args:
        content: 字符串内容，或结构化的内容块列表。

    Returns:
        拼接后的纯文本表示。
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "".join(parts)
    return str(content or "")


def normalize_stream_item(item: Any) -> tuple[str | None, Any]:
    """把 LangGraph 流式输出标准化成 ``(mode, payload)`` 结构。

    Args:
        item: ``agent.stream`` 返回的原始条目。

    Returns:
        包含流模式和 payload 的元组；如果格式不匹配，则返回 ``(None, item)``。
    """
    if (
        isinstance(item, tuple)
        and len(item) == 2
        and isinstance(item[0], str)
        and item[0] in {"messages", "updates", "values", "custom", "debug"}
    ):
        return item[0], item[1]
    return None, item


def user_friendly_error_message(exc: Exception) -> str:
    """把后端异常映射成更适合前端显示的错误文本。

    Args:
        exc: 流式执行或请求处理过程中抛出的后端异常。

    Returns:
        更简化、更可读的错误消息。
    """
    text = str(exc)
    lowered = text.lower()
    if "data_inspection_failed" in lowered or "datainspectionfailed" in lowered:
        return (
            "The model provider blocked this news request while processing sensitive current-events content. "
            "Please try a narrower or more neutral query."
        )
    return text


def iter_stream(input_payload: Any, config: dict[str, Any]):
    """把 LangGraph 的流式输出桥接成前端可消费的 SSE 事件。

    这个生成器会把 token 增量、interrupt、最终 state 以及执行错误，
    转换成 Web UI 所使用的 SSE 事件格式。

    Args:
        input_payload: 图的初始输入，或 resume 时传入的 ``Command``。
        config: 当前线程对应的 LangGraph 执行配置。

    Yields:
        适合 ``StreamingResponse`` 输出的 SSE 文本块。
    """
    thread_id = config["configurable"]["thread_id"]
    try:
        for item in get_agent().stream(
            input_payload,
            config=config,
            stream_mode=["messages", "updates"],
        ):
            mode, payload = normalize_stream_item(item)

            if mode == "messages":
                if (
                    isinstance(payload, tuple)
                    and len(payload) == 2
                    and hasattr(payload[0], "content")
                ):
                    chunk, _metadata = payload
                else:
                    chunk = payload
                text = content_to_text(getattr(chunk, "content", None))
                if text:
                    yield sse_event({"type": "token", "content": text})
                continue

            updates = payload if mode == "updates" else item
            if isinstance(updates, dict) and "__interrupt__" in updates:
                for interrupt_item in updates["__interrupt__"]:
                    yield sse_event(
                        {"type": "interrupt", "data": getattr(interrupt_item, "value", interrupt_item)}
                    )

        state = get_thread_state(thread_id)
        yield sse_event({"type": "state", "data": state})
        yield sse_event({"type": "done"})
    except Exception as exc:
        try:
            state = get_thread_state(thread_id)
            if state.get("interrupts"):
                yield sse_event({"type": "state", "data": state})
                yield sse_event({"type": "done"})
                return
        except Exception:
            pass
        yield sse_event({"type": "error", "message": user_friendly_error_message(exc)})


def require_user(session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict[str, Any]:
    """从 session cookie 中解析当前登录用户。

    Args:
        session_token: FastAPI 自动提取出的 session cookie。

    Returns:
        已序列化的用户字典。

    Raises:
        HTTPException: 当请求未登录或 session 已过期时抛出。
    """
    if not session_token:
        raise HTTPException(status_code=HTTPStatus.UNAUTHORIZED, detail="Not authenticated.")
    user = get_user_by_session(session_token)
    if not user:
        raise HTTPException(status_code=HTTPStatus.UNAUTHORIZED, detail="Session expired.")
    return user


def require_thread_owner(thread_id: str, user_id: str) -> None:
    """确保当前用户确实拥有指定线程。

    Args:
        thread_id: 要检查的线程标识。
        user_id: 当前登录用户 id。

    Raises:
        HTTPException: 当该线程不属于当前用户时抛出。
    """
    if not get_thread(thread_id, user_id):
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Thread not found.")


def build_auto_title(thread_id: str, incoming_message: str) -> str:
    """根据线程前几条用户消息自动生成会话标题。

    Args:
        thread_id: 需要检查已有消息的线程 id。
        incoming_message: 正在追加到线程中的新消息。

    Returns:
        自动生成的线程标题。
    """
    state = get_thread_state(thread_id)
    user_messages = []
    for message in state.get("messages", []):
        if message.get("type") == "human":
            content = content_to_text(message.get("content"))
            if content:
                user_messages.append(content)
        if len(user_messages) >= 3:
            break

    if len(user_messages) < 3 and incoming_message.strip():
        user_messages.append(incoming_message)

    return make_thread_title(user_messages[:3])


@app.get("/")
async def index() -> FileResponse:
    """返回前端构建后的入口页面。"""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, str]:
    """返回简单的健康检查响应，供监控和 SDK 探活使用。"""
    return {"status": "ok"}


@app.post("/api/auth/register")
async def register(body: AuthRequest, response: Response) -> dict[str, Any]:
    """创建新用户并下发登录 session cookie。

    Args:
        body: 注册请求体。
        response: 用于设置 cookie 的 FastAPI 响应对象。

    Returns:
        新创建用户的信息。
    """
    try:
        user = create_user(body.username, body.password)
    except Exception as exc:
        raise HTTPException(status_code=HTTPStatus.BAD_REQUEST, detail=str(exc)) from exc

    session = create_session(user["id"])
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session["session_token"],
        httponly=True,
        samesite="lax",
        max_age=14 * 24 * 60 * 60,
    )
    return {"user": user}


@app.post("/api/auth/login")
async def login(body: AuthRequest, response: Response) -> dict[str, Any]:
    """验证用户身份并签发 session cookie。

    Args:
        body: 登录请求体。
        response: 用于设置 cookie 的 FastAPI 响应对象。

    Returns:
        已认证用户的信息。
    """
    user = authenticate_user(body.username, body.password)
    if not user:
        raise HTTPException(status_code=HTTPStatus.UNAUTHORIZED, detail="Invalid credentials.")

    session = create_session(user["id"])
    response.set_cookie(
        key=SESSION_COOKIE,
        value=session["session_token"],
        httponly=True,
        samesite="lax",
        max_age=14 * 24 * 60 * 60,
    )
    return {"user": user}


@app.post("/api/auth/logout")
async def logout(
    response: Response, session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE)
) -> dict[str, bool]:
    """删除当前会话，并清除浏览器中的 cookie。

    Args:
        response: 用于清除 cookie 的 FastAPI 响应对象。
        session_token: 当前已有的 session cookie。

    Returns:
        简单的成功标记。
    """
    if session_token:
        delete_session(session_token)
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@app.get("/api/auth/me")
async def me(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    """返回当前登录用户信息。"""
    return {"user": user}


@app.get("/api/threads")
async def get_threads(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    """列出当前用户拥有的所有线程。"""
    return {"threads": list_threads(user["id"])}


@app.post("/api/threads")
async def create_thread(user: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    """为当前用户创建一个空线程。"""
    thread_id = str(uuid.uuid4())
    upsert_thread(user["id"], thread_id)
    return {"thread_id": thread_id}


@app.patch("/api/threads/{thread_id}")
async def update_thread(
    thread_id: str,
    body: ThreadUpdateRequest,
    user: dict[str, Any] = Depends(require_user),
) -> dict[str, Any]:
    """重命名当前用户拥有的某个线程。

    Args:
        thread_id: 要重命名的线程。
        body: 重命名请求体。
        user: 当前登录用户。

    Returns:
        更新后的线程元数据。
    """
    require_thread_owner(thread_id, user["id"])
    try:
        updated = rename_thread(thread_id, user["id"], body.title)
    except ValueError as exc:
        raise HTTPException(status_code=HTTPStatus.BAD_REQUEST, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND, detail="Thread not found.")
    return {"thread": updated}


@app.delete("/api/threads/{thread_id}")
async def remove_thread(thread_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, bool]:
    """删除当前用户拥有的线程。"""
    require_thread_owner(thread_id, user["id"])
    return {"ok": delete_thread(thread_id, user["id"])}


@app.get("/api/threads/{thread_id}/state")
async def thread_state(thread_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    """返回指定线程当前最新的序列化图状态。

    Args:
        thread_id: 线程标识。
        user: 当前登录用户。

    Returns:
        序列化后的图状态数据。
    """
    try:
        require_thread_owner(thread_id, user["id"])
        return get_thread_state(thread_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/threads/{thread_id}/messages/stream")
async def message_stream(
    thread_id: str,
    body: ChatRequest,
    user: dict[str, Any] = Depends(require_user),
) -> StreamingResponse:
    """为线程中的一条新用户消息流式返回助手输出。

    Args:
        thread_id: 目标会话线程。
        body: 用户消息请求体。
        user: 当前登录用户。

    Returns:
        前端可消费的 SSE 流式响应。
    """
    require_thread_owner(thread_id, user["id"])
    upsert_thread(
        user["id"],
        thread_id,
        title=build_auto_title(thread_id, body.message),
        last_message_preview=make_preview(body.message),
    )
    return StreamingResponse(
        iter_stream(
            {"messages": [HumanMessage(content=body.message)]},
            thread_config(thread_id),
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/threads/{thread_id}/resume/stream")
async def resume_stream(
    thread_id: str,
    body: ResumeRequest,
    user: dict[str, Any] = Depends(require_user),
) -> StreamingResponse:
    """恢复某个线程里被 interrupt 中断的图执行。

    Args:
        thread_id: 目标会话线程。
        body: resume 请求体，包含批准/拒绝或修改后的参数。
        user: 当前登录用户。

    Returns:
        包含恢复后执行结果的 SSE 流式响应。
    """
    require_thread_owner(thread_id, user["id"])
    upsert_thread(user["id"], thread_id)
    return StreamingResponse(
        iter_stream(Command(resume=body.resume), thread_config(thread_id)),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.on_event("startup")
async def startup_event() -> None:
    """在应用启动时初始化认证和线程历史相关的数据表。"""
    init_auth_store()
    init_thread_store()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("web_app:app", host="127.0.0.1", port=8000, reload=True)
