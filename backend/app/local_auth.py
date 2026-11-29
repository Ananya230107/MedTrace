import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from .shared import store


SESSION_COOKIE = "medtrace_session"
SESSION_DAYS = 7
ITERATIONS = 200_000
ALLOWED_ROLES = {
    "citizen",
    "doctor",
    "pharmacist",
    "investigator",
    "administrator",
}

DEMO_ACCOUNTS = (
    {"username": "citizen", "role": "citizen", "display_name": "Citizen Demonstration"},
    {"username": "doctor", "role": "doctor", "display_name": "Doctor Demonstration"},
    {"username": "pharmacist", "role": "pharmacist", "display_name": "Pharmacist Demonstration"},
    {"username": "investigator", "role": "investigator", "display_name": "Investigator Demonstration"},
    {"username": "admin", "role": "administrator", "display_name": "Administrator Demonstration"},
)


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=128)


class ProfileRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=100)


class RoleRequest(BaseModel):
    role: str


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str, salt: bytes | None = None) -> str:
    actual_salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), actual_salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${actual_salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt_hex, expected_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            iterations,
        ).hex()
        return hmac.compare_digest(actual, expected_hex)
    except (ValueError, TypeError):
        return False


class LocalAuthStore:
    def __init__(self) -> None:
        self.path = store.path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        if store.aws_mode:
            return
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    actor_id TEXT,
                    action TEXT NOT NULL,
                    target_id TEXT,
                    detail TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )
            # The local demonstration password is intentionally public and only seeded for demo accounts.
            demo_password = "MedTraceDemo123!"
            now = _utcnow().isoformat()
            for account in DEMO_ACCOUNTS:
                row = connection.execute(
                    "SELECT id FROM users WHERE username = ?", (account["username"],)
                ).fetchone()
                if row:
                    continue
                connection.execute(
                    """
                    INSERT INTO users
                    (id, username, password_hash, display_name, role, is_demo, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        f"user-{account['username']}",
                        account["username"],
                        hash_password(demo_password),
                        account["display_name"],
                        account["role"],
                        now,
                        now,
                    ),
                )

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        if store.aws_mode:
            raise HTTPException(status_code=501, detail="Local accounts are unavailable in AWS mode.")
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM users WHERE username = ?", (username.strip().lower(),)
            ).fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            return None
        return dict(row)

    def create_session(self, user_id: str) -> tuple[str, str]:
        token = secrets.token_urlsafe(32)
        now = _utcnow()
        expires = now + timedelta(days=SESSION_DAYS)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (token, user_id, expires.isoformat(), now.isoformat()),
            )
        return token, expires.isoformat()

    def user_for_session(self, token: str | None) -> dict[str, Any] | None:
        if not token:
            return None
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT u.* FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token = ? AND s.expires_at > ?
                """,
                (token, _utcnow().isoformat()),
            ).fetchone()
        return dict(row) if row else None

    def delete_session(self, token: str | None) -> None:
        if not token:
            return
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions WHERE token = ?", (token,))

    def update_profile(self, user_id: str, display_name: str) -> dict[str, Any]:
        with self._connect() as connection:
            connection.execute(
                "UPDATE users SET display_name = ?, updated_at = ? WHERE id = ?",
                (display_name, _utcnow().isoformat(), user_id),
            )
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        return dict(row)

    def register_citizen(self, payload: LoginRequest) -> dict[str, Any]:
        username = payload.username.strip().lower()
        if len(username) < 2:
            raise HTTPException(status_code=422, detail="Username is required")
        if any(username == account["username"] for account in DEMO_ACCOUNTS):
            raise HTTPException(status_code=409, detail="This demonstration username is reserved")
        with self._connect() as connection:
            if connection.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
                raise HTTPException(status_code=409, detail="Username already exists")
            now = _utcnow().isoformat()
            user_id = f"user-{secrets.token_hex(12)}"
            connection.execute(
                """
                INSERT INTO users
                (id, username, password_hash, display_name, role, is_demo, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'citizen', 0, ?, ?)
                """,
                (user_id, username, hash_password(payload.password), username, now, now),
            )
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(row)

    def users(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, username, display_name, role, is_demo, created_at, updated_at "
                "FROM users ORDER BY username"
            ).fetchall()
        return [dict(row) for row in rows]

    def set_role(self, actor_id: str, user_id: str, role: str) -> dict[str, Any]:
        if role not in ALLOWED_ROLES:
            raise HTTPException(status_code=422, detail="Invalid MedTrace role")
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="User not found")
            connection.execute(
                "UPDATE users SET role = ?, updated_at = ? WHERE id = ?",
                (role, _utcnow().isoformat(), user_id),
            )
            self._audit(connection, actor_id, "role_changed", user_id, f"role={role}")
            updated = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return dict(updated)

    def _audit(
        self,
        connection: sqlite3.Connection,
        actor_id: str,
        action: str,
        target_id: str | None,
        detail: str,
    ) -> None:
        connection.execute(
            "INSERT INTO audit_log (actor_id, action, target_id, detail, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (actor_id, action, target_id, detail, _utcnow().isoformat()),
        )

    def audit(self) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_log ORDER BY created_at DESC LIMIT 200"
            ).fetchall()
        return [dict(row) for row in rows]


local_auth_store = LocalAuthStore()
router = APIRouter(prefix="/api/auth", tags=["local authentication"])


def current_local_user(
    request: Request,
    medtrace_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> dict[str, Any]:
    token = medtrace_session or request.headers.get("X-MedTrace-Session")
    user = local_auth_store.user_for_session(token)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Login required")
    return user


def require_local_roles(*roles: str):
    def dependency(user: dict[str, Any] = None) -> dict[str, Any]:
        raise RuntimeError("Use require_local_roles as a route dependency factory")
    return dependency


def local_role_dependency(*roles: str):
    def dependency(
        request: Request,
        medtrace_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    ) -> dict[str, Any]:
        token = medtrace_session or request.headers.get("X-MedTrace-Session")
        user = local_auth_store.user_for_session(token)
        if not user:
            raise HTTPException(status_code=401, detail="Login required")
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="MedTrace role is not permitted")
        return user
    return dependency


@router.post("/login")
def login(payload: LoginRequest, response: Response):
    user = local_auth_store.authenticate(payload.username, payload.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token, expires = local_auth_store.create_session(user["id"])
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=SESSION_DAYS * 24 * 60 * 60,
        expires=expires,
    )
    return {
        "user": {
            "id": user["id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "role": user["role"],
            "is_demo": bool(user["is_demo"]),
        },
        "session_expires": expires,
        "session_token": token,
    }


@router.post("/register")
def register(payload: LoginRequest, response: Response):
    user = local_auth_store.register_citizen(payload)
    token, expires = local_auth_store.create_session(user["id"])
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_DAYS * 24 * 60 * 60,
        expires=expires,
    )
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "role": user["role"],
        "is_demo": False,
        "session_expires": expires,
        "session_token": token,
    }


@router.post("/logout")
def logout(
    response: Response,
    medtrace_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
):
    local_auth_store.delete_session(medtrace_session)
    response.delete_cookie(SESSION_COOKIE)
    return {"logged_out": True}


@router.get("/me")
def me(user: dict[str, Any] = Depends(current_local_user)):
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
        "role": user["role"],
        "is_demo": bool(user["is_demo"]),
    }


@router.put("/profile")
def update_profile(
    payload: ProfileRequest,
    user: dict[str, Any] = Depends(current_local_user),
):
    updated = local_auth_store.update_profile(user["id"], payload.display_name)
    return {
        "id": updated["id"],
        "username": updated["username"],
        "display_name": updated["display_name"],
        "role": updated["role"],
        "is_demo": bool(updated["is_demo"]),
    }


@router.get("/demo-accounts")
def demo_accounts():
    return [
        {
            "username": account["username"],
            "role": account["role"],
            "display_name": account["display_name"],
            "password": "MedTraceDemo123!",
            "is_demo": True,
        }
        for account in DEMO_ACCOUNTS
    ]


admin_router = APIRouter(prefix="/api/admin", tags=["local administration"])


@admin_router.get("/users")
def admin_users(
    user: dict[str, Any] = Depends(local_role_dependency("administrator")),
):
    return {"users": local_auth_store.users()}


@admin_router.put("/users/{user_id}/role")
def admin_set_role(
    user_id: str,
    payload: RoleRequest,
    user: dict[str, Any] = Depends(local_role_dependency("administrator")),
):
    updated = local_auth_store.set_role(user["id"], user_id, payload.role)
    return {
        "id": updated["id"],
        "username": updated["username"],
        "display_name": updated["display_name"],
        "role": updated["role"],
        "is_demo": bool(updated["is_demo"]),
    }


@admin_router.get("/audit")
def admin_audit(
    user: dict[str, Any] = Depends(local_role_dependency("administrator")),
):
    return {"audit": local_auth_store.audit()}
