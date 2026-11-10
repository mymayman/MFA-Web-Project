"""Real TOTP enrollment and password-verified, anonymous MFA challenges."""
from base64 import b64encode
import hashlib
import hmac
import re

import pyotp
import qrcode
from qrcode.image.svg import SvgPathImage
from flask import Blueprint, current_app, g, jsonify, request

from . import auth
from .db import get_db, transaction
from .totp_crypto import SecretError, decrypt_secret, encrypt_secret

bp = Blueprint("mfa", __name__, url_prefix="/api/auth/mfa")
OTP_FAILURE = "Mã xác thực không hợp lệ hoặc đã được sử dụng. Hãy chờ mã mới rồi thử lại."
EXPIRED = "Yêu cầu xác thực đã hết hạn. Vui lòng bắt đầu lại."
SESSION_FAILURE = "Phiên xác thực không còn hợp lệ. Vui lòng đăng nhập lại."


def totp(secret):
    return pyotp.TOTP(secret, digits=6, interval=30, digest=hashlib.sha1)


def accepted_step(secret, otp):
    """Return the matched counter, not just a boolean, for atomic replay checks."""
    counter = auth.now() // 30
    generator = totp(secret)
    matches = [step for step in range(max(0, counter - 1), counter + 2)
               if hmac.compare_digest(generator.at(step * 30), otp)]
    return max(matches) if matches else None


def valid_otp(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9]{6}", value) is not None


def fields():
    try:
        return auth.json_fields()
    except ValueError:
        return None


def limit_user(user_id, *, reauth=False):
    prefix = "mfa-reauth" if reauth else "mfa-otp"
    account_limit = "MFA_REAUTH_ACCOUNT_LIMIT" if reauth else "MFA_ACCOUNT_LIMIT"
    ip_limit = "MFA_REAUTH_IP_LIMIT" if reauth else "MFA_IP_LIMIT"
    return auth.consume_limits([
        (prefix + "-account", user_id, current_app.config[account_limit]),
        (prefix + "-ip", request.remote_addr or "unknown", current_app.config[ip_limit])
    ], current_app.config["MFA_RATE_WINDOW"])


def attempt(db, table, record):
    # table is a fixed internal name, never request input.
    if record["expires_at"] <= auth.now():
        return auth.error(EXPIRED, 410)
    if record["attempts"] >= current_app.config["MFA_CHALLENGE_LIMIT"]:
        response = jsonify(message="Có quá nhiều yêu cầu. Vui lòng bắt đầu lại sau.")
        response.status_code = 429
        response.headers["Retry-After"] = str(max(1, record["expires_at"] - auth.now()))
        return response
    db.execute(f"UPDATE {table} SET attempts = attempts + 1 WHERE session_hash = ?",
               (record["session_hash"],))
    return None


def read_secret(user_id, ciphertext):
    try:
        return decrypt_secret(user_id, ciphertext)
    except SecretError:
        # Never substitute a secret or fall back to password-only authentication.
        return None


def crypto_error():
    return auth.error("Không thể sử dụng cấu hình MFA. Vui lòng liên hệ người quản trị.", 503)


def revoke_and_rotate(db, user_id, *, verified):
    """Version bump, revocation and replacement session share the write lock."""
    db.execute("UPDATE users SET auth_version = auth_version + 1 WHERE id = ?", (user_id,))
    db.execute("""DELETE FROM auth_sessions WHERE user_id = ? OR token_hash IN
        (SELECT session_hash FROM mfa_challenges WHERE user_id = ?)""", (user_id, user_id))
    db.execute("DELETE FROM totp_enrollments WHERE user_id = ?", (user_id,))
    db.execute("DELETE FROM mfa_challenges WHERE user_id = ?", (user_id,))
    user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    auth.create_session(user_id, db=db, auth_version=user["auth_version"],
                        mfa_verified_at=auth.now() if verified else None)
    return user


@bp.get("/status")
@auth.require_login
def status():
    row = get_db().execute("SELECT enabled_at FROM user_totp WHERE user_id = ?", (g.user["id"],)).fetchone()
    return jsonify(enabled=row is not None, enabled_at=row["enabled_at"] if row else None)


@bp.get("/challenge")
def challenge():
    if not g.auth_session or g.user is not None:
        return jsonify(mfa_required=False)
    row = get_db().execute("""SELECT c.expires_at FROM mfa_challenges c
        JOIN users u ON u.id = c.user_id AND u.is_active = 1 AND u.auth_version = c.auth_version
        JOIN user_totp t ON t.user_id = c.user_id
        WHERE c.session_hash = ? AND c.expires_at > ?""",
                           (g.auth_session["token_hash"], auth.now())).fetchone()
    return jsonify(mfa_required=bool(row), **({"expires_at": row["expires_at"]} if row else {}))


@bp.post("/setup")
@auth.require_csrf
@auth.require_login
def setup():
    limited = limit_user(g.user["id"], reauth=True)
    if limited is not None:
        return limited
    payload = fields()
    if payload is None:
        return auth.error("Dữ liệu yêu cầu không hợp lệ.", 400)
    if not auth.check_password(g.user, payload.get("password")):
        return auth.error("Thông tin xác thực lại không hợp lệ.", 401)
    secret = pyotp.random_base32()
    ciphertext = encrypt_secret(g.user["id"], secret)
    # The URI and image exist only in memory. No GET URL or external QR service.
    uri = totp(secret).provisioning_uri(name=g.user["email"], issuer_name="M-PAY")
    image = qrcode.make(uri, image_factory=SvgPathImage, box_size=6, border=4)
    qr = "data:image/svg+xml;base64," + b64encode(image.to_string()).decode("ascii")
    with transaction() as db:
        user = auth.live_user(db)
        if user is None or user["auth_version"] != g.user["auth_version"] or user["password_hash"] != g.user["password_hash"]:
            return auth.error(SESSION_FAILURE, 401)
        if db.execute("SELECT 1 FROM user_totp WHERE user_id = ?", (user["id"],)).fetchone():
            return auth.error("MFA đã được bật. Hãy tắt bằng yếu tố hiện tại trước khi liên kết lại.", 409)
        db.execute("DELETE FROM totp_enrollments WHERE user_id = ?", (user["id"],))
        timestamp = auth.now()
        expiry = timestamp + current_app.config["MFA_ENROLLMENT_SECONDS"]
        db.execute("""INSERT INTO totp_enrollments
            (session_hash,user_id,ciphertext,auth_version,created_at,expires_at,attempts)
            VALUES (?,?,?,?,?,?,0)""", (g.auth_session["token_hash"], user["id"], ciphertext,
                                        user["auth_version"], timestamp, expiry))
    return jsonify(qr_data_url=qr, expires_at=expiry)


@bp.post("/confirm")
@auth.require_csrf
@auth.require_login
def confirm():
    limited = limit_user(g.user["id"])
    if limited is not None:
        return limited
    payload = fields()
    with transaction() as db:
        user = auth.live_user(db)
        if user is None:
            return auth.error(SESSION_FAILURE, 401)
        row = db.execute("SELECT * FROM totp_enrollments WHERE session_hash = ? AND user_id = ?",
                         (g.auth_session["token_hash"], user["id"])).fetchone()
        if row is None or row["auth_version"] != user["auth_version"]:
            return auth.error("Không có yêu cầu liên kết còn hiệu lực. Vui lòng bắt đầu lại.", 410)
        rejected = attempt(db, "totp_enrollments", row)
        if rejected is not None:
            return rejected
        if payload is None or not valid_otp(payload.get("otp")):
            return auth.error("Mã xác thực phải gồm đúng 6 chữ số (0–9).", 400)
        secret = read_secret(user["id"], row["ciphertext"])
        if secret is None:
            return crypto_error()
        step = accepted_step(secret, payload["otp"])
        if step is None:
            return auth.error(OTP_FAILURE, 401)
        if db.execute("SELECT 1 FROM user_totp WHERE user_id = ?", (user["id"],)).fetchone():
            return auth.error("MFA đã được bật.", 409)
        db.execute("INSERT INTO user_totp (user_id,ciphertext,enabled_at,last_accepted_step) VALUES (?,?,?,?)",
                   (user["id"], row["ciphertext"], auth.now(), step))
        user = revoke_and_rotate(db, user["id"], verified=True)
    return jsonify(enabled=True, user=auth.public_user(user), csrf_token=g.auth_session["csrf_token"],
                   message="Đã bật xác thực hai yếu tố bằng Authenticator.")


@bp.post("/verify")
@auth.require_csrf
def verify():
    if not g.auth_session or g.user is not None:
        return auth.error(SESSION_FAILURE, 401)
    pending = get_db().execute("SELECT * FROM mfa_challenges WHERE session_hash = ?",
                               (g.auth_session["token_hash"],)).fetchone()
    if pending is None:
        return auth.error(SESSION_FAILURE, 401)
    limited = limit_user(pending["user_id"])
    if limited is not None:
        return limited
    payload = fields()
    with transaction() as db:
        session = auth.live_session(db)
        row = db.execute("SELECT * FROM mfa_challenges WHERE session_hash = ?",
                         (g.auth_session["token_hash"],)).fetchone()
        if session is None or session["user_id"] is not None or row is None:
            return auth.error(SESSION_FAILURE, 401)
        user = db.execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (row["user_id"],)).fetchone()
        credential = db.execute("SELECT * FROM user_totp WHERE user_id = ?", (row["user_id"],)).fetchone()
        if user is None or credential is None or row["auth_version"] != user["auth_version"]:
            return auth.error(SESSION_FAILURE, 401)
        rejected = attempt(db, "mfa_challenges", row)
        if rejected is not None:
            return rejected
        if payload is None or not valid_otp(payload.get("otp")):
            return auth.error("Mã xác thực phải gồm đúng 6 chữ số (0–9).", 400)
        secret = read_secret(user["id"], credential["ciphertext"])
        if secret is None:
            return crypto_error()
        step = accepted_step(secret, payload["otp"])
        if step is None or step <= credential["last_accepted_step"]:
            return auth.error(OTP_FAILURE, 401)
        updated = db.execute("""UPDATE user_totp SET last_accepted_step = ?
            WHERE user_id = ? AND last_accepted_step < ?""", (step, user["id"], step))
        if updated.rowcount != 1:
            return auth.error(OTP_FAILURE, 401)
        # create_session deletes the anonymous session and cascades its challenge.
        auth.create_session(user["id"], db=db, auth_version=user["auth_version"], mfa_verified_at=auth.now())
    return jsonify(user=auth.public_user(user), csrf_token=g.auth_session["csrf_token"])


@bp.post("/disable")
@auth.require_csrf
@auth.require_login
def disable():
    for reauth in (True, False):
        limited = limit_user(g.user["id"], reauth=reauth)
        if limited is not None:
            return limited
    payload = fields()
    if payload is None:
        return auth.error("Dữ liệu yêu cầu không hợp lệ.", 400)
    if not auth.check_password(g.user, payload.get("password")):
        return auth.error("Thông tin xác thực lại không hợp lệ.", 401)
    with transaction() as db:
        user = auth.live_user(db)
        if user is None or user["auth_version"] != g.user["auth_version"] or user["password_hash"] != g.user["password_hash"]:
            return auth.error(SESSION_FAILURE, 401)
        row = db.execute("SELECT * FROM user_totp WHERE user_id = ?", (user["id"],)).fetchone()
        if row is None:
            return auth.error("MFA chưa được bật.", 409)
        if not valid_otp(payload.get("otp")):
            return auth.error("Mã xác thực phải gồm đúng 6 chữ số (0–9).", 400)
        secret = read_secret(user["id"], row["ciphertext"])
        if secret is None:
            return crypto_error()
        step = accepted_step(secret, payload["otp"])
        if step is None or step <= row["last_accepted_step"]:
            return auth.error(OTP_FAILURE, 401)
        updated = db.execute("""UPDATE user_totp SET last_accepted_step = ?
            WHERE user_id = ? AND last_accepted_step < ?""", (step, user["id"], step))
        if updated.rowcount != 1:
            return auth.error(OTP_FAILURE, 401)
        db.execute("DELETE FROM user_totp WHERE user_id = ?", (user["id"],))
        user = revoke_and_rotate(db, user["id"], verified=False)
    return jsonify(enabled=False, user=auth.public_user(user), csrf_token=g.auth_session["csrf_token"],
                   message="Đã tắt xác thực hai yếu tố. Các phiên cũ đã được thu hồi.")


@bp.post("/cancel")
@auth.require_csrf
def cancel():
    with transaction() as db:
        session = auth.live_session(db)
        if session is None:
            return auth.error(SESSION_FAILURE, 401)
        db.execute("DELETE FROM totp_enrollments WHERE session_hash = ?", (session["token_hash"],))
        if session["user_id"] is None:
            db.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (session["token_hash"],))
            g.auth_session = None
            g.user = None
            g.clear_auth_cookie = True
    return jsonify(message="Đã hủy yêu cầu xác thực.", mfa_required=False)


def check_stored_secrets():
    """A wrong persistent key must not start an apparently working server."""
    for table in ("user_totp", "totp_enrollments"):
        for row in get_db().execute(f"SELECT user_id,ciphertext FROM {table}"):
            try:
                decrypt_secret(row["user_id"], row["ciphertext"])
            except SecretError:
                raise RuntimeError("TOTP encrypted data cannot be opened with the configured key. No MFA bypass is allowed.") from None
