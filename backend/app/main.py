import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import pyotp
from argon2.exceptions import HashingError
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, SessionLocal, engine
from .models import AuditLog, LedgerEntry, SessionRecord, Transfer, User, Wallet
from .security import (
    PASSWORD_HASHER, audit, create_session, decrypt_secret, encrypt_secret,
    locked, normalize_dt, password_matches, qr_data_url, token_hash, totp_step,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="M-PAY API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.origins, allow_credentials=True,
    allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-CSRF-Token"],
)


def database():
    with SessionLocal() as db:
        yield db


def ip(request: Request) -> str:
    # Never trust X-Forwarded-For without a configured trusted proxy.
    return request.client.host if request.client else ""


def session_context(request: Request, db: Session = Depends(database)):
    token = request.cookies.get("mpay_session", "")
    if not token:
        raise HTTPException(401, "Chưa đăng nhập")
    record = db.scalar(select(SessionRecord).where(SessionRecord.token_hash == token_hash(token)))
    if not record or normalize_dt(record.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn")
    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(401, "Tài khoản không tồn tại")
    return db, user, record


def require_csrf(request: Request, session=Depends(session_context)):
    db, user, record = session
    csrf = request.headers.get("X-CSRF-Token", "")
    if not csrf or not secrets.compare_digest(csrf, record.csrf_token):
        raise HTTPException(403, "CSRF token không hợp lệ")
    origin = request.headers.get("Origin")
    if origin and origin not in settings.origins:
        raise HTTPException(403, "Origin không được phép")
    return session


def full_session(session=Depends(session_context)):
    if session[2].state != "full":
        raise HTTPException(403, "Cần hoàn tất xác thực MFA")
    return session


def full_csrf(session=Depends(require_csrf)):
    return full_session(session)


def issue_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        "mpay_session", token, httponly=True, secure=settings.cookie_secure,
        samesite="lax", path="/", max_age=8 * 3600,
    )


def user_payload(user: User, csrf: str, state: str) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email,
            "mfa_enabled": user.mfa_enabled, "state": state, "csrf_token": csrf}


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class OTPIn(BaseModel):
    code: str = Field(min_length=6, max_length=6)


class TransferIn(BaseModel):
    recipient_email: EmailStr
    amount: int = Field(gt=0, le=100_000_000)
    note: str = Field(default="", max_length=200)
    otp: str = Field(min_length=6, max_length=6)
    idempotency_key: str = Field(min_length=12, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "m-pay"}


@app.post("/api/auth/register", status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(database)):
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Email đã được đăng ký")
    user = User(name=data.name.strip(), email=email, password_hash=PASSWORD_HASHER.hash(data.password))
    db.add(user)
    db.flush()
    db.add(Wallet(user_id=user.id))
    audit(db, "account.registered", user.id, ip(request))
    db.commit()
    return {"message": "Đăng ký thành công. Hãy đăng nhập để thiết lập MFA."}


@app.post("/api/auth/login")
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(database)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    # Verify dummy hash to avoid a fast path for nonexistent accounts.
    good = password_matches(user.password_hash if user else None, data.password)
    if not user or locked(user.login_locked_until) or not good:
        if user and not locked(user.login_locked_until):
            user.login_failures += 1
            if user.login_failures >= 5:
                user.login_locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
                user.login_failures = 0
        audit(db, "auth.password_failed", user.id if user else None, ip(request))
        db.commit()
        raise HTTPException(401, "Thông tin đăng nhập không hợp lệ hoặc tạm thời bị khóa")
    user.login_failures = 0
    user.login_locked_until = None
    raw, record = create_session(db, user.id)
    db.flush()
    audit(db, "auth.password_ok", user.id, ip(request))
    db.commit()
    issue_cookie(response, raw)
    return user_payload(user, record.csrf_token, "pending")


@app.get("/api/auth/me")
def me(session=Depends(session_context)):
    _, user, record = session
    return user_payload(user, record.csrf_token, record.state)


@app.post("/api/auth/mfa/setup")
def mfa_setup(request: Request, session=Depends(require_csrf)):
    db, user, record = session
    if record.state != "pending" or user.mfa_enabled:
        raise HTTPException(403, "Không thể thiết lập MFA ở trạng thái này")
    secret = pyotp.random_base32()
    user.mfa_pending_secret = encrypt_secret(secret)
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="M-PAY Demo")
    audit(db, "mfa.setup_started", user.id, ip(request))
    db.commit()
    return {"qr": qr_data_url(uri), "manual_key": secret}


def verify_user_otp(db: Session, user: User, code: str, request: Request, secret: str) -> None:
    if locked(user.otp_locked_until):
        raise HTTPException(429, "MFA bị khóa tạm thời. Hãy thử lại sau")
    step = totp_step(secret, code)
    if step is None or step <= user.last_totp_step:
        user.otp_failures += 1
        if user.otp_failures >= 5:
            user.otp_locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
            user.otp_failures = 0
        audit(db, "mfa.failed", user.id, ip(request))
        db.commit()
        raise HTTPException(401, "Mã OTP không hợp lệ, đã sử dụng hoặc hết hạn")
    user.last_totp_step = step
    user.otp_failures = 0
    user.otp_locked_until = None


@app.post("/api/auth/mfa/confirm")
def mfa_confirm(data: OTPIn, request: Request, session=Depends(require_csrf)):
    db, user, record = session
    if record.state != "pending" or user.mfa_enabled or not user.mfa_pending_secret:
        raise HTTPException(403, "Không có yêu cầu thiết lập MFA")
    verify_user_otp(db, user, data.code, request, decrypt_secret(user.mfa_pending_secret))
    user.mfa_secret = user.mfa_pending_secret
    user.mfa_pending_secret = None
    user.mfa_enabled = True
    record.state = "full"
    audit(db, "mfa.enabled", user.id, ip(request))
    db.commit()
    return user_payload(user, record.csrf_token, "full")


@app.post("/api/auth/mfa/verify")
def mfa_verify(data: OTPIn, request: Request, session=Depends(require_csrf)):
    db, user, record = session
    if record.state != "pending" or not user.mfa_enabled or not user.mfa_secret:
        raise HTTPException(403, "Không có yêu cầu xác thực MFA")
    verify_user_otp(db, user, data.code, request, decrypt_secret(user.mfa_secret))
    record.state = "full"
    audit(db, "mfa.verified", user.id, ip(request))
    db.commit()
    return user_payload(user, record.csrf_token, "full")


@app.post("/api/auth/logout")
def logout(request: Request, response: Response, session=Depends(require_csrf)):
    db, user, record = session
    audit(db, "auth.logout", user.id, ip(request))
    db.delete(record)
    db.commit()
    response.delete_cookie("mpay_session", path="/")
    return {"message": "Đã đăng xuất"}


@app.get("/api/wallet")
def wallet(session=Depends(full_session)):
    db, user, _ = session
    item = db.scalar(select(Wallet).where(Wallet.user_id == user.id))
    return {"balance": item.balance, "currency": "VND", "demo_topup_used": item.demo_topup_used}


@app.post("/api/wallet/demo-topup")
def demo_topup(request: Request, session=Depends(full_csrf)):
    db, user, _ = session
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    item = db.scalar(select(Wallet).where(Wallet.user_id == user.id))
    if item.demo_topup_used:
        raise HTTPException(409, "Bạn đã nhận tiền demo một lần")
    amount = 1_000_000
    item.balance += amount
    item.demo_topup_used = True
    db.add_all([
        LedgerEntry(wallet_id=item.id, amount=amount, description="Demo top-up"),
        LedgerEntry(wallet_id=None, amount=-amount, description="Demo issuance"),
    ])
    audit(db, "wallet.demo_topup", user.id, ip(request))
    db.commit()
    return {"balance": item.balance, "credited": amount}


@app.post("/api/wallet/transfer")
def transfer(data: TransferIn, request: Request, session=Depends(full_csrf)):
    db, user, _ = session
    if not user.mfa_enabled or not user.mfa_secret:
        raise HTTPException(403, "Cần bật MFA trước khi giao dịch")
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    existing = db.scalar(select(Transfer).where(
        Transfer.sender_id == user.id, Transfer.idempotency_key == data.idempotency_key))
    if existing:
        if (existing.amount != data.amount or existing.note != data.note
                or db.get(User, existing.recipient_id).email != data.recipient_email.lower()):
            raise HTTPException(409, "Khóa idempotency đã được dùng cho giao dịch khác")
        return {"id": existing.id, "status": "completed", "duplicate": True}
    recipient = db.scalar(select(User).where(User.email == data.recipient_email.lower()))
    if not recipient or recipient.id == user.id:
        raise HTTPException(400, "Người nhận không hợp lệ")
    sender_wallet = db.scalar(select(Wallet).where(Wallet.user_id == user.id))
    receiver_wallet = db.scalar(select(Wallet).where(Wallet.user_id == recipient.id))
    if sender_wallet.balance < data.amount:
        raise HTTPException(400, "Số dư không đủ")
    verify_user_otp(db, user, data.otp, request, decrypt_secret(user.mfa_secret))
    sender_wallet.balance -= data.amount
    receiver_wallet.balance += data.amount
    item = Transfer(sender_id=user.id, recipient_id=recipient.id,
                    amount=data.amount, note=data.note, idempotency_key=data.idempotency_key)
    db.add(item)
    db.flush()
    db.add_all([
        LedgerEntry(wallet_id=sender_wallet.id, transfer_id=item.id, amount=-data.amount, description="Transfer debit"),
        LedgerEntry(wallet_id=receiver_wallet.id, transfer_id=item.id, amount=data.amount, description="Transfer credit"),
    ])
    audit(db, "wallet.transfer", user.id, ip(request))
    db.commit()
    return {"id": item.id, "status": "completed", "duplicate": False}


@app.get("/api/wallet/transactions")
def transactions(session=Depends(full_session)):
    db, user, _ = session
    items = db.scalars(select(Transfer).where(
        (Transfer.sender_id == user.id) | (Transfer.recipient_id == user.id)
    ).order_by(Transfer.id.desc()).limit(50)).all()
    result = []
    for item in items:
        other_id = item.recipient_id if item.sender_id == user.id else item.sender_id
        other = db.get(User, other_id)
        result.append({"id": item.id, "type": "sent" if item.sender_id == user.id else "received",
                       "counterparty": other.name, "counterparty_email": other.email,
                       "amount": item.amount, "note": item.note,
                       "created_at": item.created_at.isoformat()})
    return result


@app.get("/api/security/events")
def security_events(session=Depends(full_session)):
    db, user, _ = session
    items = db.scalars(select(AuditLog).where(AuditLog.user_id == user.id)
                       .order_by(AuditLog.id.desc()).limit(30)).all()
    return [{"event": a.event, "created_at": a.created_at.isoformat()} for a in items]
