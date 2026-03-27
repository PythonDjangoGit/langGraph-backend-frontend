import os
from contextlib import contextmanager
from datetime import datetime
from functools import lru_cache
from typing import Any

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()


def _database_url() -> str:
    """从环境变量中解析 PostgreSQL 连接串。"""
    database_url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URI")
    if not database_url:
        raise RuntimeError(
            "Missing PostgreSQL connection string. Set DATABASE_URL or POSTGRES_URI."
        )
    return database_url


@lru_cache(maxsize=1)
def _conninfo() -> str:
    """缓存标准化后的数据库连接串，供重复复用。"""
    return _database_url()


@contextmanager
def get_connection():
    """返回一个会产生字典行结果的 PostgreSQL 连接上下文。"""
    with psycopg.connect(_conninfo(), row_factory=dict_row) as conn:
        yield conn


def init_thread_store() -> None:
    """创建并迁移 Web UI 使用的线程历史表。"""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS app_users (
                    id UUID PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS thread_history (
                    thread_id TEXT PRIMARY KEY,
                    user_id UUID REFERENCES app_users(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    title_source TEXT NOT NULL DEFAULT 'auto',
                    last_message_preview TEXT NOT NULL DEFAULT '',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                """
                ALTER TABLE thread_history
                ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES app_users(id) ON DELETE CASCADE
                """
            )
            cur.execute(
                """
                ALTER TABLE thread_history
                ADD COLUMN IF NOT EXISTS title_source TEXT NOT NULL DEFAULT 'auto'
                """
            )
        conn.commit()


def list_threads(user_id: str) -> list[dict[str, Any]]:
    """列出某个用户拥有的全部线程。"""
    init_thread_store()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT thread_id, user_id, title, title_source, last_message_preview, created_at, updated_at
                FROM thread_history
                WHERE user_id = %s
                ORDER BY updated_at DESC
                """,
                (user_id,),
            )
            return [serialize_thread(row) for row in cur.fetchall()]


def upsert_thread(
    user_id: str,
    thread_id: str,
    *,
    title: str | None = None,
    title_source: str = "auto",
    last_message_preview: str | None = None,
) -> dict[str, Any]:
    """为用户插入或更新线程元数据。"""
    init_thread_store()
    safe_title = (title or "New Conversation").strip() or "New Conversation"
    safe_preview = (last_message_preview or "").strip()
    safe_source = "manual" if title_source == "manual" else "auto"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO thread_history (thread_id, user_id, title, title_source, last_message_preview)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (thread_id) DO UPDATE
                SET
                    user_id = EXCLUDED.user_id,
                    title = CASE
                        WHEN EXCLUDED.title_source = 'manual' AND EXCLUDED.title <> ''
                            THEN EXCLUDED.title
                        WHEN thread_history.title_source = 'auto' AND EXCLUDED.title <> ''
                            THEN EXCLUDED.title
                        ELSE thread_history.title
                    END,
                    title_source = CASE
                        WHEN EXCLUDED.title_source = 'manual'
                            THEN 'manual'
                        ELSE thread_history.title_source
                    END,
                    last_message_preview = CASE
                        WHEN EXCLUDED.last_message_preview <> ''
                            THEN EXCLUDED.last_message_preview
                        ELSE thread_history.last_message_preview
                    END,
                    updated_at = NOW()
                RETURNING thread_id, user_id, title, title_source, last_message_preview, created_at, updated_at
                """,
                (thread_id, user_id, safe_title, safe_source, safe_preview),
            )
            row = cur.fetchone()
        conn.commit()
    return serialize_thread(row)


def get_thread(thread_id: str, user_id: str) -> dict[str, Any] | None:
    """查询某个用户的指定线程。"""
    init_thread_store()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT thread_id, user_id, title, title_source, last_message_preview, created_at, updated_at
                FROM thread_history
                WHERE thread_id = %s AND user_id = %s
                """,
                (thread_id, user_id),
            )
            row = cur.fetchone()
    return serialize_thread(row) if row else None


def rename_thread(thread_id: str, user_id: str, title: str) -> dict[str, Any] | None:
    """重命名线程，并把标题来源标记为手动。"""
    init_thread_store()
    safe_title = " ".join(title.strip().split())
    if not safe_title:
        raise ValueError("Title cannot be empty.")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE thread_history
                SET title = %s, title_source = 'manual', updated_at = NOW()
                WHERE thread_id = %s AND user_id = %s
                RETURNING thread_id, user_id, title, title_source, last_message_preview, created_at, updated_at
                """,
                (safe_title, thread_id, user_id),
            )
            row = cur.fetchone()
        conn.commit()
    return serialize_thread(row) if row else None


def delete_thread(thread_id: str, user_id: str) -> bool:
    """删除某个用户拥有的线程及其对应的 LangGraph checkpoint 数据。

    Args:
        thread_id: 线程标识。
        user_id: 用户 id。

    Returns:
        删除成功时返回 ``True``，否则返回 ``False``。
    """
    init_thread_store()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM checkpoint_writes
                WHERE thread_id = %s
                """,
                (thread_id,),
            )
            cur.execute(
                """
                DELETE FROM checkpoint_blobs
                WHERE thread_id = %s
                """,
                (thread_id,),
            )
            cur.execute(
                """
                DELETE FROM checkpoints
                WHERE thread_id = %s
                """,
                (thread_id,),
            )
            cur.execute(
                """
                DELETE FROM thread_history
                WHERE thread_id = %s AND user_id = %s
                """,
                (thread_id, user_id),
            )
            deleted = cur.rowcount > 0
        conn.commit()
    return deleted


def serialize_thread(row: dict[str, Any]) -> dict[str, Any]:
    """把线程历史数据库行转换成适合 JSON 返回的数据。"""
    def iso(value: Any) -> str | None:
        if isinstance(value, datetime):
            return value.isoformat()
        return value

    return {
        "thread_id": row["thread_id"],
        "user_id": str(row["user_id"]) if row.get("user_id") is not None else None,
        "title": row["title"],
        "title_source": row.get("title_source", "auto"),
        "last_message_preview": row["last_message_preview"],
        "created_at": iso(row["created_at"]),
        "updated_at": iso(row["updated_at"]),
    }


def make_thread_title(messages: list[str]) -> str:
    """根据前几条用户消息生成简短的自动标题。"""
    combined = " ".join(" ".join(message.strip().split()) for message in messages if message.strip())
    text = " ".join(combined.split())
    if not text:
        return "New Conversation"
    return text[:60] + ("..." if len(text) > 60 else "")


def make_preview(message: str) -> str:
    """根据消息内容生成线程列表里的短预览文本。"""
    text = " ".join(message.strip().split())
    if not text:
        return ""
    return text[:100] + ("..." if len(text) > 100 else "")
