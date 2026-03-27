import hashlib
import hmac
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from thread_store import get_connection
from psycopg.errors import UniqueViolation

SESSION_COOKIE = "langgraph_session"
SESSION_TTL_DAYS = 14


def _utc_now() -> datetime:
    """返回当前 UTC 时间。"""
    return datetime.now(timezone.utc)


def _hash_password(password: str, salt: bytes | None = None) -> str:
    """使用 PBKDF2-HMAC-SHA256 对明文密码做哈希。

    Args:
        password: 明文密码。
        salt: 可选盐值；校验密码时会复用已存储的盐值。

    Returns:
        形如 ``salt_hex:digest_hex`` 的存储字符串。
    """
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120000)
    return f"{salt.hex()}:{derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """校验明文密码是否与已存储哈希匹配。"""
    try:
        salt_hex, digest_hex = stored_hash.split(":", 1)
    except ValueError:
        return False
    candidate = _hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(candidate, stored_hash)


def init_auth_store() -> None:
    """创建认证相关数据表，并清理过期 session。"""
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
                CREATE TABLE IF NOT EXISTS auth_sessions (
                    session_token TEXT PRIMARY KEY,
                    user_id UUID NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    expires_at TIMESTAMPTZ NOT NULL
                )
                """
            )
            cur.execute(
                """
                DELETE FROM auth_sessions
                WHERE expires_at < NOW()
                """
            )
        conn.commit()


def create_user(username: str, password: str) -> dict[str, Any]:
    """创建新的应用用户。"""
    init_auth_store()
    normalized = username.strip().lower()
    if len(normalized) < 3:
        raise ValueError("Username must be at least 3 characters.")
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")

    user_id = uuid.uuid4()
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO app_users (id, username, password_hash)
                    VALUES (%s, %s, %s)
                    RETURNING id, username, created_at
                    """,
                    (str(user_id), normalized, _hash_password(password)),
                )
                row = cur.fetchone()
            conn.commit()
    except UniqueViolation as exc:
        raise ValueError(
            "That username is already taken. Try a different username or sign in instead."
        ) from exc
    return serialize_user(row)


def get_user_by_username(username: str) -> dict[str, Any] | None:
    """根据归一化后的用户名查询原始用户记录。"""
    init_auth_store()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, username, password_hash, created_at
                FROM app_users
                WHERE username = %s
                """,
                (username.strip().lower(),),
            )
            return cur.fetchone()


def create_session(user_id: str) -> dict[str, Any]:
    """为用户创建一个新的登录 session。"""
    init_auth_store()
    token = secrets.token_urlsafe(32)
    expires_at = _utc_now() + timedelta(days=SESSION_TTL_DAYS)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO auth_sessions (session_token, user_id, expires_at)
                VALUES (%s, %s, %s)
                RETURNING session_token, user_id, created_at, expires_at
                """,
                (token, user_id, expires_at),
            )
            row = cur.fetchone()
        conn.commit()
    return row


def get_user_by_session(session_token: str) -> dict[str, Any] | None:
    """把有效 session token 解析成对应的用户信息。"""
    init_auth_store()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT u.id, u.username, u.created_at
                FROM auth_sessions s
                JOIN app_users u ON u.id = s.user_id
                WHERE s.session_token = %s
                  AND s.expires_at > NOW()
                """,
                (session_token,),
            )
            row = cur.fetchone()
        conn.commit()
    return serialize_user(row) if row else None


def delete_session(session_token: str) -> None:
    """根据 token 删除一个已持久化的认证 session。"""
    init_auth_store()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM auth_sessions
                WHERE session_token = %s
                """,
                (session_token,),
            )
        conn.commit()


def authenticate_user(username: str, password: str) -> dict[str, Any] | None:
    """校验用户名和密码是否正确。"""
    user = get_user_by_username(username)
    if not user or not verify_password(password, user["password_hash"]):
        return None
    return serialize_user(user)


def serialize_user(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """把用户数据库行转换成适合 API 返回的 JSON 结构。"""
    if not row:
        return None

    created_at = row.get("created_at")
    return {
        "id": str(row["id"]),
        "username": row["username"],
        "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
    }
