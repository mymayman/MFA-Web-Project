"""Password authentication with opaque, revocable server-side sessions."""
from functools import wraps
from hashlib import sha256
import hmac
import re
import secrets
import sqlite3
import unicodedata
from uuid import uuid4

from argon2.exceptions import VerificationError, InvalidHashError
from flask import Blueprint, current_app, g, jsonify, request

from .db import get_db, transaction

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
LOGIN_FAILURE = "Email hoặc mật khẩu không hợp lệ."
REGISTER_MESSAGE = "Đăng ký thành công. Bạn có thể đăng nhập."
REGISTER_CONFLICT = "Email đã được sử dụng."
PASSWORD_MIN_LENGTH = 7
PASSWORD_MAX_LENGTH = 128
PASSWORD_ERROR = "Mật khẩu phải có từ 7 đến 128 ký tự và không chứa ký tự NUL."
PASSWORD_COMPLEXITY_ERROR = "Mật khẩu phải có chữ hoa, chữ số (0–9) và ký tự đặc biệt."
EMAIL_PATTERN = re.compile(
    r"[a-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}@"
    r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", re.ASCII
)


def now():
    return int(current_app.config["TIME_PROVIDER"]())


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def error(message, status):
    return jsonify(message=message), status


def valid_password(value, minimum=PASSWORD_MIN_LENGTH):
    """Count Unicode code points, without trimming/normalizing or truncation."""
    return (
        isinstance(value, str)
        and minimum <= len(value) <= PASSWORD_MAX_LENGTH
        and "\x00" not in value
        # JSON can carry lone UTF-16 surrogates, which cannot be hashed as UTF-8.
        and not any(0xD800 <= ord(char) <= 0xDFFF for char in value)
    )


def registration_password_error(value):
    if not valid_password(value):
        return PASSWORD_ERROR
    if not (any(unicodedata.category(char) == "Lu" for char in value)
            and any("0" <= char <= "9" for char in value)
            and any(unicodedata.category(char)[0] in {"P", "S"} for char in value)):
        return PASSWORD_COMPLEXITY_ERROR
    return ""


def normalize_email(value):
    if not isinstance(value, str):
        raise ValueError("Email không hợp lệ.")
    email = value.strip().lower()
    local = email.split("@", 1)[0]
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email) or local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValueError("Email không hợp lệ. Vui lòng sử dụng địa chỉ email dạng ASCII.")
    return email


def normalize_name(value):
    if not isinstance(value, str):
        raise ValueError("Tên hiển thị không hợp lệ.")
    # Reject control characters before collapsing whitespace.
    if any(unicodedata.category(char).startswith("C") for char in value):
        raise ValueError("Tên hiển thị chứa ký tự không hợp lệ.")
    name = " ".join(unicodedata.normalize("NFC", value).split())
    if not 1 <= len(name) <= 60:
        raise ValueError("Tên hiển thị phải có từ 1 đến 60 ký tự.")
    return name


def load_session():
    g.auth_session = None
    g.user = None
    g.clear_auth_cookie = False
    raw_token = request.cookies.get(current_app.config["SESSION_COOKIE_NAME"], "")
    if not raw_token:
        return
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", raw_token):
        g.clear_auth_cookie = True
        return
    row = get_db().execute("SELECT * FROM auth_sessions WHERE token_hash = ?", (digest(raw_token),)).fetchone()
    timestamp = now()
    if row is None:
        g.clear_auth_cookie = True
        return
    if row["expires_at"] <= timestamp or row["last_seen_at"] + current_app.config["SESSION_IDLE_SECONDS"] <= timestamp:
        get_db().execute("DELETE FROM auth_sessions WHERE token_hash = ?", (row["token_hash"],))
        g.clear_auth_cookie = True
        return
    if row["user_id"]:
        user = get_db().execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (row["user_id"],)).fetchone()
        if user is None:
            get_db().execute("DELETE FROM auth_sessions WHERE token_hash = ?", (row["token_hash"],))
            g.clear_auth_cookie = True
            return
        g.user = user
    g.auth_session = dict(row)
    get_db().execute("UPDATE auth_sessions SET last_seen_at = ? WHERE token_hash = ?", (timestamp, row["token_hash"]))


def create_session(user_id=None):
    token = secrets.token_urlsafe(32)
    timestamp = now()
    lifetime = current_app.config["SESSION_ABSOLUTE_SECONDS"] if user_id else current_app.config["SESSION_IDLE_SECONDS"]
    row = {"token_hash": digest(token), "user_id": user_id, "csrf_token": secrets.token_urlsafe(32),
           "created_at": timestamp, "last_seen_at": timestamp, "expires_at": timestamp + lifetime}
    with transaction() as db:
        if g.auth_session:
            db.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (g.auth_session["token_hash"],))
        db.execute("INSERT INTO auth_sessions VALUES (:token_hash, :user_id, :csrf_token, :created_at, :last_seen_at, :expires_at)", row)
    g.auth_session = row
    g.new_auth_cookie = token
    g.clear_auth_cookie = False
    return row


def set_session_cookie(response):
    options = dict(httponly=True, secure=request.is_secure or current_app.config["SESSION_COOKIE_SECURE"], samesite="Lax", path="/")
    if getattr(g, "new_auth_cookie", None):
        response.set_cookie(current_app.config["SESSION_COOKIE_NAME"], g.new_auth_cookie,
                            max_age=g.auth_session["expires_at"] - now(), **options)
    elif getattr(g, "clear_auth_cookie", False):
        response.delete_cookie(current_app.config["SESSION_COOKIE_NAME"], **options)
    return response


def require_login(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return error("Vui lòng đăng nhập để tiếp tục.", 401)
        return view(*args, **kwargs)
    return wrapped


def require_csrf(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        origin = request.headers.get("Origin")
        if (origin and origin != request.host_url.rstrip("/")) or request.headers.get("Sec-Fetch-Site") == "cross-site":
            return error("Nguồn yêu cầu không hợp lệ.", 403)
        supplied = request.headers.get("X-CSRF-Token", "")
        if not g.auth_session or not supplied.isascii() or not hmac.compare_digest(supplied, g.auth_session["csrf_token"]):
            return error("Phiên hoặc mã CSRF không hợp lệ. Vui lòng tải lại trang.", 403)
        return view(*args, **kwargs)
    return wrapped


def consume_limits(limits, window):
    """Atomically count every attempt, regardless of whether an account exists."""
    timestamp = now()
    blocked_until = 0
    with transaction() as db:
        for bucket, key, maximum in limits:
            key_hash = digest(key)
            row = db.execute("SELECT * FROM rate_limits WHERE bucket = ? AND key_hash = ?", (bucket, key_hash)).fetchone()
            if row is None or row["window_start"] + window <= timestamp:
                db.execute("INSERT INTO rate_limits VALUES (?, ?, ?, 1) ON CONFLICT(bucket, key_hash) DO UPDATE SET window_start = excluded.window_start, attempts = 1",
                           (bucket, key_hash, timestamp))
            elif row["attempts"] >= maximum:
                blocked_until = max(blocked_until, row["window_start"] + window)
            else:
                db.execute("UPDATE rate_limits SET attempts = attempts + 1 WHERE bucket = ? AND key_hash = ?", (bucket, key_hash))
    if blocked_until:
        response = jsonify(message="Có quá nhiều yêu cầu. Vui lòng thử lại sau.")
        response.status_code = 429
        response.headers["Retry-After"] = str(max(1, blocked_until - timestamp))
        return response
    return None


def json_fields():
    if not request.is_json:
        raise ValueError("Yêu cầu phải sử dụng JSON.")
    fields = request.get_json(silent=True)
    if not isinstance(fields, dict):
        raise ValueError("Dữ liệu yêu cầu không hợp lệ.")
    return fields


def public_user(user):
    return {key: user[key] for key in ("id", "email", "display_name", "is_active", "created_at")}


@bp.get("/csrf")
def csrf():
    if not g.auth_session:
        limited = consume_limits([("csrf-ip", request.remote_addr or "unknown", current_app.config["CSRF_IP_LIMIT"])], current_app.config["CSRF_RATE_WINDOW"])
        if limited is not None:
            return limited
        create_session()
    return jsonify(csrf_token=g.auth_session["csrf_token"])


@bp.post("/register")
@require_csrf
def register():
    limited = consume_limits([("register-ip", request.remote_addr or "unknown", current_app.config["REGISTER_IP_LIMIT"])], current_app.config["AUTH_RATE_WINDOW"])
    if limited is not None:
        return limited
    try:
        fields = json_fields()
        email = normalize_email(fields.get("email"))
        name = normalize_name(fields.get("display_name"))
        password = fields.get("password")
        password_error = registration_password_error(password)
        if password_error:
            raise ValueError(password_error)
    except ValueError as exc:
        return error(str(exc), 400)
    password_hash = current_app.extensions["password_hasher"].hash(password)
    try:
        with transaction() as db:
            db.execute("INSERT INTO users (id, email, display_name, password_hash) VALUES (?, ?, ?, ?)",
                       (uuid4().hex, email, name, password_hash))
    except sqlite3.IntegrityError as exc:
        if exc.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            return error(REGISTER_CONFLICT, 409)
        raise
    return jsonify(message=REGISTER_MESSAGE), 201


@bp.post("/login")
@require_csrf
def login():
    try:
        fields = json_fields()
        email = normalize_email(fields.get("email"))
    except ValueError:
        fields = request.get_json(silent=True)
        fields = fields if isinstance(fields, dict) else {}
        email = "invalid-email"
    limited = consume_limits([
        ("login-email", email, current_app.config["LOGIN_ACCOUNT_LIMIT"]),
        ("login-ip", request.remote_addr or "unknown", current_app.config["LOGIN_IP_LIMIT"])
    ], current_app.config["AUTH_RATE_WINDOW"])
    if limited is not None:
        return limited
    password = fields.get("password")
    if not valid_password(password, minimum=1):
        return error(LOGIN_FAILURE, 401)
    user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    hasher = current_app.extensions["password_hasher"]
    encoded = user["password_hash"] if user else current_app.extensions["dummy_password_hash"]
    try:
        valid = hasher.verify(encoded, password)
    except (VerificationError, InvalidHashError):
        valid = False
    if not valid or user is None or not user["is_active"]:
        return error(LOGIN_FAILURE, 401)
    if hasher.check_needs_rehash(encoded):
        get_db().execute("UPDATE users SET password_hash = ? WHERE id = ?", (hasher.hash(password), user["id"]))
    create_session(user["id"])
    return jsonify(user=public_user(user), csrf_token=g.auth_session["csrf_token"])


@bp.get("/me")
@require_login
def me():
    return jsonify(user=public_user(g.user), csrf_token=g.auth_session["csrf_token"])


@bp.post("/logout")
@require_csrf
@require_login
def logout():
    get_db().execute("DELETE FROM auth_sessions WHERE token_hash = ?", (g.auth_session["token_hash"],))
    g.auth_session = None
    g.user = None
    g.clear_auth_cookie = True
    return jsonify(message="Đã đăng xuất.")
