"""Passwords, session cookies and cart tokens.

Small and boring on purpose: PBKDF2-SHA256 for passwords, an HMAC-signed
random session id in an HttpOnly cookie, and a cart id that lives on the
session row so signing in keeps the basket.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import db

BASE_DIR = Path(__file__).resolve().parent.parent
ITERATIONS = 120_000
SESSION_DAYS = 30
COOKIE_NAME = "mz_s"


def _secret() -> bytes:
    env = os.environ.get("MARZOUK_SECRET")
    if env:
        return env.encode("utf-8")
    path = BASE_DIR / "data" / ".secret"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(secrets.token_bytes(32))
        path.chmod(0o600)
    return path.read_bytes()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                 bytes.fromhex(salt_hex), int(iterations))
    return hmac.compare_digest(digest.hex(), digest_hex)


def sign(value: str) -> str:
    mac = hmac.new(_secret(), value.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    return f"{value}.{mac}"


def unsign(signed: str) -> str | None:
    if not signed or "." not in signed:
        return None
    value, _, mac = signed.rpartition(".")
    expected = hmac.new(_secret(), value.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(mac, expected):
        return None
    return value


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


def create_session(user_id: int | None = None) -> tuple[str, str]:
    """Returns (signed cookie value, cart id)."""
    sid = secrets.token_urlsafe(24)
    cart_id = secrets.token_urlsafe(12)
    created = now()
    db.execute(
        "INSERT INTO sessions(id,user_id,cart_id,created,expires) VALUES (?,?,?,?,?)",
        (sid, user_id, cart_id, iso(created), iso(created + timedelta(days=SESSION_DAYS))),
    )
    return sign(sid), cart_id


def load_session(cookie: str | None):
    """Returns the session row, or None. Never creates one."""
    sid = unsign(cookie or "")
    if not sid:
        return None
    row = db.one("SELECT * FROM sessions WHERE id=?", (sid,))
    if not row:
        return None
    if row["expires"] < iso(now()):
        db.execute("DELETE FROM sessions WHERE id=?", (sid,))
        return None
    return row


def session_sid(cookie: str | None) -> str | None:
    return unsign(cookie or "")


def login_session(sid: str, user_id: int) -> None:
    db.execute("UPDATE sessions SET user_id=? WHERE id=?", (user_id, sid))


def logout_session(sid: str) -> None:
    db.execute("DELETE FROM sessions WHERE id=?", (sid,))
