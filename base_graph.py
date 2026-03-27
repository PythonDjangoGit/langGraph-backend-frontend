import atexit
import json
import operator
import os
from functools import lru_cache
from typing import Annotated, Any, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    SystemMessage,
    ToolMessage,
    message_to_dict,
)
from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

load_dotenv()


def _truncate_text(value: Any, limit: int = 240) -> str:
    """压缩空白字符，并在需要时截断文本。

    Args:
        value: 需要转换为字符串的任意值。
        limit: 最多保留的字符数。

    Returns:
        适合界面显示和模型上下文使用的单行字符串；超长时会追加 ``...``。
    """
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return f"{text[:limit]}..."


def _safe_model_error_message(exc: Exception) -> str:
    """把模型层异常转换成更适合前端展示的错误信息。

    Args:
        exc: 模型调用时抛出的原始异常。

    Returns:
        更友好的错误文本；对于时事类请求常见的内容审查错误会单独给出提示。
    """
    text = str(exc)
    lowered = text.lower()
    if "data_inspection_failed" in lowered or "datainspectionfailed" in lowered:
        return (
            "The model provider blocked this request while processing current-events content. "
            "Please try a narrower or more neutral news query."
        )
    return f"Model request failed: {text}"


def _normalize_interrupt_reply(value: Any) -> bool:
    """把 resume 返回值解释为是否批准执行。

    Args:
        value: 前端或 API 调用方传回来的原始 resume 值。

    Returns:
        当值表示“批准”时返回 ``True``，否则返回 ``False``。
    """
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {
        "true",
        "1",
        "y",
        "yes",
        "ok",
        "approve",
        "approved",
    }


EDITABLE_TOOL_FIELDS: dict[str, dict[str, dict[str, Any]]] = {
    # "multiply": {
    #     "a": {
    #         "label": "First number",
    #         "input_type": "number",
    #         "required": True,
    #         "step": 1,
    #     },
    #     "b": {
    #         "label": "Second number",
    #         "input_type": "number",
    #         "required": True,
    #         "step": 1,
    #     },
    # },
    "tavily_search": {
        "query": {
            "label": "Search query",
            "input_type": "text",
            "required": True,
        },
        "max_results": {
            "label": "Max results",
            "input_type": "number",
            "required": True,
            "min": 1,
            "max": 5,
            "step": 1,
        },
    },
}

AUTO_APPROVED_TOOLS = {"tavily_search"}


def _interrupt_reply_payload(value: Any) -> tuple[bool, dict[str, Any] | None]:
    """从 resume 数据中提取审批结果和可选的参数覆盖值。

    Args:
        value: interrupt/resume 流程回传的原始 payload。

    Returns:
        形如 ``(是否批准, 覆盖后的工具参数)`` 的元组。
    """
    if isinstance(value, dict):
        approved = _normalize_interrupt_reply(value.get("action", "approve"))
        args = value.get("tool_args")
        if isinstance(args, dict):
            return approved, args
        return approved, None
    return _normalize_interrupt_reply(value), None


def _coerce_number(value: Any, default: int, minimum: int | None = None, maximum: int | None = None) -> int:
    """尽量把任意输入转换为受约束的整数。

    Args:
        value: 来自前端或工具参数的原始值。
        default: 转换失败时使用的默认值。
        minimum: 可选最小值。
        maximum: 可选最大值。

    Returns:
        适合传给工具执行的安全整数。
    """
    if value in (None, ""):
        number = default
    elif isinstance(value, bool):
        number = int(value)
    else:
        try:
            number = int(value)
        except (TypeError, ValueError):
            number = default

    if minimum is not None:
        number = max(minimum, number)
    if maximum is not None:
        number = min(maximum, number)
    return number


def _apply_tool_args_override(
    tool_name: str, original_args: dict[str, Any], override_args: dict[str, Any] | None
) -> dict[str, Any]:
    """把用户审批时修改过的参数合并回原始工具参数。

    只有 ``EDITABLE_TOOL_FIELDS`` 中声明过的字段才允许覆盖模型最初生成的参数。

    Args:
        tool_name: 当前要执行的工具名。
        original_args: LLM 最初提出的工具参数。
        override_args: 前端审批界面回传的修改后参数。

    Returns:
        传给工具实际执行的已清洗参数字典。
    """
    if not override_args:
        return dict(original_args)

    allowed_fields = EDITABLE_TOOL_FIELDS.get(tool_name, {})
    merged_args = dict(original_args)

    for field_name, field_spec in allowed_fields.items():
        if field_name not in override_args:
            continue

        value = override_args[field_name]
        if field_spec.get("input_type") == "number":
            default_value = original_args.get(field_name, 0)
            merged_args[field_name] = _coerce_number(
                value,
                default=int(default_value),
                minimum=field_spec.get("min"),
                maximum=field_spec.get("max"),
            )
            continue

        text_value = str(value or "").strip()
        if field_spec.get("required") and not text_value:
            continue
        merged_args[field_name] = text_value

    return merged_args


def _tool_editable_fields(tool_name: str, tool_args: dict[str, Any]) -> list[dict[str, Any]]:
    """为审批界面构造可编辑字段描述。

    Args:
        tool_name: 需要暴露可编辑字段的工具名。
        tool_args: 模型最初给出的工具参数。

    Returns:
        适合前端表单渲染的字段元数据列表。
    """
    fields: list[dict[str, Any]] = []
    for field_name, field_spec in EDITABLE_TOOL_FIELDS.get(tool_name, {}).items():
        fields.append(
            {
                "name": field_name,
                "label": field_spec["label"],
                "input_type": field_spec["input_type"],
                "required": field_spec.get("required", False),
                "min": field_spec.get("min"),
                "max": field_spec.get("max"),
                "step": field_spec.get("step"),
                "value": tool_args.get(field_name),
            }
        )
    return fields


def _changed_fields(
    original_args: dict[str, Any], executed_args: dict[str, Any]
) -> list[dict[str, Any]]:
    """计算工具执行前后真正发生变化的参数字段。

    Args:
        original_args: 模型最初提出的参数。
        executed_args: 最终传给工具执行的参数。

    Returns:
        适合前端展示和审计记录的字段差异列表。
    """
    changes: list[dict[str, Any]] = []
    for key, original_value in original_args.items():
        executed_value = executed_args.get(key)
        if executed_value != original_value:
            changes.append(
                {
                    "name": key,
                    "original": original_value,
                    "executed": executed_value,
                }
            )
    return changes


def _tool_summary_text(
    tool_name: str,
    original_args: dict[str, Any],
    executed_args: dict[str, Any],
    tool_result: Any,
) -> str:
    """生成一段便于人和模型共同理解的工具执行摘要。

    Args:
        tool_name: 已执行的工具名。
        original_args: 模型最初请求的参数。
        executed_args: 实际执行使用的参数。
        tool_result: 工具原始结果。

    Returns:
        多行文本，描述原始参数、变更字段、最终参数和执行结果。
    """
    lines = [f"Executed tool: {tool_name}"]
    lines.append(
        f"Original args: {json.dumps(original_args, ensure_ascii=False)}"
    )
    changes = _changed_fields(original_args, executed_args)
    if changes:
        lines.append("Edited fields:")
        for item in changes:
            lines.append(
                f"- {item['name']}: {item['original']} -> {item['executed']}"
            )
    else:
        lines.append("Edited fields: none")
    lines.append(f"Executed args: {json.dumps(executed_args, ensure_ascii=False)}")
    lines.append(f"Result: {_truncate_text(tool_result, 400)}")
    return "\n".join(lines)



@tool
def send_email(email:str):
    """
    send email
    :param email: email content
    :return:
    """
    print(email)
    return "send success"


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers."""

    return a * b


@tool
def tavily_search(query: str, max_results: int = 3) -> str:
    """Search the web with Tavily for current information.

    Args:
        query: The search query to look up.
        max_results: Maximum number of results to include.
    """

    max_results = _coerce_number(max_results, default=3, minimum=1, maximum=5)
    search_tool = TavilySearch(
        max_results=max_results,
        search_depth="advanced",
        topic="news",
        include_answer=False,
        include_raw_content=False,
    )
    result = search_tool.invoke({"query": query})

    if isinstance(result, str):
        return _truncate_text(result, 600)

    if not isinstance(result, list):
        return _truncate_text(json.dumps(result, ensure_ascii=False), 600)

    lines = [f"Search query: {query}", "Top results:"]
    for index, item in enumerate(result[:max_results], start=1):
        title = _truncate_text(item.get("title", ""), 120)
        url = item.get("url", "")
        snippet = _truncate_text(item.get("content", ""), 180)
        line = f"{index}. {title}"
        if url:
            line += f" | {url}"
        if snippet:
            line += f" | {snippet}"
        lines.append(line)

    return "\n".join(lines)


TOOLS = [multiply, tavily_search, send_email]
TOOLS_BY_NAME = {tool.name: tool for tool in TOOLS}


class MessageState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int
    tool_denied: bool


@lru_cache(maxsize=1)
def get_model() -> ChatOpenAI:
    """创建并缓存图执行使用的聊天模型。

    模型配置从环境变量中读取，因此同一套代码既可以接 OpenAI 兼容接口，
    也可以接 DashScope 兼容接口。

    Returns:
        配置完成的 ``ChatOpenAI`` 实例。

    Raises:
        RuntimeError: 当未配置任何模型 API Key 时抛出。
    """
    api_key = (
        os.getenv("OPENAI_API_KEY")
        or os.getenv("LLM_API_KEY")
        or os.getenv("DASHSCOPE_API_KEY")
    )
    base_url = (
        os.getenv("OPENAI_BASE_URL")
        or os.getenv("LLM_BASE_URL")
        or os.getenv("DASHSCOPE_BASE_URL")
        or (
            "https://dashscope.aliyuncs.com/compatible-mode/v1"
            if os.getenv("DASHSCOPE_API_KEY")
            else None
        )
    )
    model_name = os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "qwen3-max"

    if not api_key:
        raise RuntimeError(
            "Missing model API key. Set OPENAI_API_KEY, LLM_API_KEY, or DASHSCOPE_API_KEY."
        )

    kwargs = {
        "api_key": api_key,
        "model": model_name,
        "temperature": 0,
    }
    if base_url:
        kwargs["base_url"] = base_url

    return ChatOpenAI(**kwargs)


def llm_call(state: MessageState) -> MessageState:
    """执行图中的一次 LLM 推理步骤，并把工具绑定到模型上。

    Args:
        state: 当前 LangGraph 消息状态。

    Returns:
        包含模型回复和 LLM 调用计数更新的局部状态。
    """
    model = get_model().bind_tools(tools=TOOLS)
    try:
        response = model.invoke(
            [
                SystemMessage(
                    content=(
                        "You are a helpful assistant. "
                        "Use tools whenever they improve correctness. "
                        "Use the multiply tool for arithmetic operations. "
                        "Use the tavily_search tool for current events, recent changes, factual lookups, "
                        "external knowledge, or whenever the answer may depend on up-to-date web information. "
                        "Do not guess when fresh information is needed; search first. "
                        "When summarizing search results, avoid repeating graphic, extremist, or otherwise sensitive "
                        "source text verbatim; summarize neutrally instead. "
                        "After using tools, explain the result clearly and concisely."
                    )
                )
            ]
            + state["messages"]
        )
    except Exception as exc:
        response = AIMessage(content=_safe_model_error_message(exc))

    return {
        "messages": [response],
        "llm_calls": state.get("llm_calls", 0) + 1,
    }


def tool_node(state: MessageState) -> dict[str, Any]:
    """执行工具调用，并在需要时先进入人工审批。

    这个节点同时处理两类工具：
    1. 白名单中的自动放行工具
    2. 需要通过 interrupt/resume 走前端审批的工具

    Args:
        state: 当前图状态，最后一条消息里可能包含工具调用。

    Returns:
        包含 ``ToolMessage`` 结果和 ``tool_denied`` 标志的局部状态。
    """
    results: list[AnyMessage] = []
    last_message = state["messages"][-1]
    denied = False

    for tool_call in getattr(last_message, "tool_calls", []):
        tool = TOOLS_BY_NAME[tool_call["name"]]
        if tool_call["name"] in AUTO_APPROVED_TOOLS:
            approved = True
            effective_args = dict(tool_call["args"])
        else:
            approval = interrupt(
                {
                    "kind": "tool-approval",
                    "tool_name": tool_call["name"],
                    "tool_args": tool_call["args"],
                    "editable_fields": _tool_editable_fields(
                        tool_call["name"], tool_call["args"]
                    ),
                    "message": f"Approve running tool '{tool_call['name']}'?",
                }
            )

            approved, override_args = _interrupt_reply_payload(approval)
            effective_args = _apply_tool_args_override(
                tool_call["name"], tool_call["args"], override_args
            )

        if approved:
            tool_result = tool.invoke(effective_args)
            changes = _changed_fields(tool_call["args"], effective_args)
        else:
            denied = True
            tool_result = "Tool execution was rejected by the user."
            changes = []

        results.append(
            ToolMessage(
                content=_tool_summary_text(
                    tool_call["name"], tool_call["args"], effective_args, tool_result
                ),
                tool_call_id=tool_call["id"],
                additional_kwargs={
                    "tool_name": tool_call["name"],
                    "original_args": tool_call["args"],
                    "executed_args": effective_args,
                    "edited": bool(changes),
                    "changed_fields": changes,
                    "summary": _tool_summary_text(
                        tool_call["name"], tool_call["args"], effective_args, tool_result
                    ),
                    "raw_result": str(tool_result),
                },
            )
        )

    if denied:
        results.append(
            AIMessage(
                content=(
                    "Tool execution was rejected by the user, so the request was not completed."
                )
            )
        )

    return {"messages": results, "tool_denied": denied}


def should_continue(state: MessageState) -> str:
    """决定图是否应该从 LLM 节点继续流向工具节点。

    Args:
        state: 当前图状态。

    Returns:
        如果最后一条 assistant 消息里包含工具调用，则返回 ``"tool_node"``；
        否则返回 ``END``。
    """
    last_message = state["messages"][-1]
    if getattr(last_message, "tool_calls", None):
        return "tool_node"
    return END


def after_tool(state: MessageState) -> str:
    """决定工具执行结束后是否继续回到 LLM。

    Args:
        state: 工具节点执行完成后的当前图状态。

    Returns:
        如果工具被拒绝执行则返回 ``END``，否则返回 ``"llm_call"``。
    """
    if state.get("tool_denied"):
        return END
    return "llm_call"


def build_graph():
    """组装聊天、工具调用和 interrupt 审批流程对应的 LangGraph 图。

    Returns:
        尚未 compile 的 ``StateGraph`` 定义。
    """
    builder = StateGraph(MessageState)
    builder.add_node("llm_call", llm_call)
    builder.add_node("tool_node", tool_node)
    builder.add_edge(START, "llm_call")
    builder.add_conditional_edges("llm_call", should_continue, ["tool_node", END])
    builder.add_conditional_edges("tool_node", after_tool, ["llm_call", END])
    return builder


def _close_resource(resource: Any) -> None:
    """在资源实现了 ``close()`` 时安全关闭它。

    Args:
        resource: 可能带有 ``close`` 方法的任意对象。
    """
    close_method = getattr(resource, "close", None)
    if callable(close_method):
        close_method()


@lru_cache(maxsize=1)
def get_checkpointer():
    """创建并缓存基于 PostgreSQL 的 LangGraph checkpointer。

    Returns:
        已初始化完成的 Postgres checkpointer 实例。

    Raises:
        RuntimeError: 当缺少数据库连接或缺少所需依赖包时抛出。
    """
    database_url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URI")
    if not database_url:
        raise RuntimeError(
            "Missing PostgreSQL connection string. Set DATABASE_URL or POSTGRES_URI."
        )

    try:
        from langgraph.checkpoint.postgres import PostgresSaver
    except ImportError as exc:
        raise RuntimeError(
            "Postgres checkpointer support is not installed. "
            "Install 'langgraph-checkpoint-postgres' and 'psycopg[binary]'."
        ) from exc

    saver_factory = PostgresSaver.from_conn_string(database_url)
    if hasattr(saver_factory, "__enter__") and hasattr(saver_factory, "__exit__"):
        saver = saver_factory.__enter__()
        atexit.register(saver_factory.__exit__, None, None, None)
    else:
        saver = saver_factory
        atexit.register(_close_resource, saver)

    setup = getattr(saver, "setup", None)
    if callable(setup):
        setup()

    return saver


@lru_cache(maxsize=1)
def get_agent():
    """编译并缓存可执行的 LangGraph agent。

    Returns:
        已绑定 checkpointer 的编译后图实例。
    """
    return build_graph().compile(checkpointer=get_checkpointer())


def thread_config(thread_id: str) -> dict[str, dict[str, str]]:
    """为指定 thread_id 构造 LangGraph 运行配置。

    Args:
        thread_id: 用于 checkpoint 持久化的稳定线程标识。

    Returns:
        兼容 LangGraph 执行 API 的配置字典。
    """
    return {"configurable": {"thread_id": thread_id}}


def serialize_message(message: AnyMessage) -> dict[str, Any]:
    """把 LangChain 消息对象转换成适合 API 返回的 JSON 结构。

    Args:
        message: LangChain 消息实例。

    Returns:
        保留消息内容和元数据的可序列化字典。
    """
    payload = message_to_dict(message)
    data = payload.get("data", {})
    content = data.get("content")

    return {
        "type": message.type,
        "content": content,
        "name": getattr(message, "name", None),
        "tool_calls": getattr(message, "tool_calls", None),
        "tool_call_id": getattr(message, "tool_call_id", None),
        "raw": payload,
    }


def serialize_interrupt(interrupt_obj: Any) -> dict[str, Any]:
    """把 interrupt 对象转换成可序列化的响应数据。

    Args:
        interrupt_obj: LangGraph 返回的 interrupt 实例。

    Returns:
        包含 interrupt 标识信息和实际 value 的字典。
    """
    value = getattr(interrupt_obj, "value", interrupt_obj)
    return {
        "id": getattr(interrupt_obj, "id", None),
        "ns": getattr(interrupt_obj, "ns", None),
        "when": getattr(interrupt_obj, "when", None),
        "value": value,
    }


def get_thread_state(thread_id: str) -> dict[str, Any]:
    """获取某个线程最新的图状态快照，并转换成可返回的 JSON。

    Args:
        thread_id: 用于 checkpoint 查询的线程标识。

    Returns:
        包含消息列表、interrupt 信息、next 节点和状态标志的字典。
    """
    snapshot = get_agent().get_state(thread_config(thread_id))
    values = getattr(snapshot, "values", {}) or {}
    messages = values.get("messages", [])
    interrupts = [
        serialize_interrupt(item)
        for item in (getattr(snapshot, "interrupts", None) or [])
    ]

    return {
        "thread_id": thread_id,
        "messages": [serialize_message(message) for message in messages],
        "llm_calls": values.get("llm_calls", 0),
        "interrupts": interrupts,
        "next": list(getattr(snapshot, "next", ()) or []),
        "tool_denied": values.get("tool_denied", False),
    }


def dump_json(data: Any) -> str:
    """把任意数据序列化为 JSON，同时保留 Unicode 字符。

    Args:
        data: 需要序列化的值。

    Returns:
        适合 API 和 SSE 输出使用的 JSON 字符串。
    """
    return json.dumps(data, ensure_ascii=False, default=str)
