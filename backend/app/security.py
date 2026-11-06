import base64
import hashlib
import hmac
import io
import secrets
from datetime import datetime, timedelta, timezone

import pyotp
import qrcode
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from cryptography.fernet import Fernet
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import settings
from .models import AuditLog, SessionRecord, User

PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
# Valid Argon2 hash ensures comparable cost even for nonexistent accounts.
DUMMY_HASH = PASSWORD_HASHER.hash("dummy-password-not-a-real-account")


def encrypt_secret(value: str) -> str:
    if not settings.totp_encryption_key:
        raise RuntimeError("TOTP_ENCRYPTION_KEY must be set before MFA enrollment")
    return Fernet(settings.totp_encryption_key.encode()).encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    if not settings.totp_encryption_key:
        raise RuntimeError("TOTP_ENCRYPTION_KEY is not configured")
    return Fernet(settings.totp_encryption_key.encode()).decrypt(value.encode()).decode()


def token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def audit(db: Session, event: str, user_id: int | None = None, client_ip: str = "") -> None:
    db.add(AuditLog(event=event, user_id=user_id, client_ip=client_ip[:64]))


def normalize_dt(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def locked(value: datetime | None) -> bool:
    date = normalize_dt(value)
    return bool(date and date > datetime.now(timezone.utc))


def password_matches(stored_hash: str | None, password: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(stored_hash or DUMMY_HASH, password)
    except (VerifyMismatchError, VerificationError, ValueError):
        return False


def create_session(db: Session, user_id: int, state: str = "pending") -> tuple[str, SessionRecord]:
    raw = secrets.token_urlsafe(48)
    record = SessionRecord(
        user_id=user_id,
        token_hash=token_hash(raw),
        csrf_token=secrets.token_urlsafe(32),
        state=state,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=8),
    )
    db.add(record)
    return raw, record


def totp_step(secret: str, code: str) -> int | None:
    if not (isinstance(code, str) and len(code) == 6 and code.isascii() and code.isdecimal()):
        return None
    totp = pyotp.TOTP(secret)
    current = int(datetime.now(timezone.utc).timestamp() // 30)
    for step in (current - 1, current, current + 1):
        if hmac.compare_digest(totp.at(step * 30), code):
            return step
    return None


def qr_data_url(uri: str) -> str:
    image = qrcode.make(uri)
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()
