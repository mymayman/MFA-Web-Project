"""Password authentication with revocable sessions and anonymous MFA challenges."""
from contextlib import nullcontext
from functools import wraps
from hashlib import sha256
import hmac
import re
import secrets
import unicodedata
from uuid import uuid4

from argon2.exceptions import VerificationError, InvalidHashError
from flask import Blueprint, current_app, g, jsonify, request

from .db import get_db, transaction

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
LOGIN_FAILURE = "Email hoặc mật khẩu không hợp lệ."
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


def normalize_email(value):
    if not isinstance(value, str):
        raise ValueError("Email không hợp lệ.")
    email = value.strip().lower()
    local = email.split("@", 1)[0]
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email) or local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValueError("Email không hợp lệ.")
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


def valid_password_input(value):
    return (isinstance(value, str) and 1 <= len(value) <= 128 and "\x00" not in value
            and not any(0xD800 <= ord(char) <= 0xDFFF for char in value))


def check_password(user, password):
    """Keep invalid and unknown-account verification failures generic."""
    if not valid_password_input(password):
        return False
    encoded = user["password_hash"] if user else current_app.extensions["dummy_password_hash"]
    try:
        return current_app.extensions["password_hasher"].verify(encoded, password)
    except (VerificationError, InvalidHashError):
        return False


def session_expired(session):
    timestamp = now()
    return (session["expires_at"] <= timestamp
            or session["last_seen_at"] + current_app.config["SESSION_IDLE_SECONDS"] <= timestamp)


def live_session(db):
    """Re-read a session under the caller's write lock before changing auth state."""
    if not g.auth_session:
        return None
    session = db.execute("SELECT * FROM auth_sessions WHERE token_hash = ?",
                         (g.auth_session["token_hash"],)).fetchone()
    return session if session is not None and not session_expired(session) else None


def live_user(db):
    session = live_session(db)
    if session is None or session["user_id"] is None:
        return None
    user = db.execute("SELECT * FROM users WHERE id = ? AND is_active = 1",
                      (session["user_id"],)).fetchone()
    if user is None or user["auth_version"] != session["auth_version"]:
        return None
    if session["mfa_verified_at"] is None and db.execute(
            "SELECT 1 FROM user_totp WHERE user_id = ?", (user["id"],)).fetchone():
        return None
    return user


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
    if session_expired(row):
        get_db().execute("DELETE FROM auth_sessions WHERE token_hash = ?", (row["token_hash"],))
        g.clear_auth_cookie = True
        return
    g.auth_session = dict(row)
    if row["user_id"]:
        user = live_user(get_db())
        if user is None:
            get_db().execute("DELETE FROM auth_sessions WHERE token_hash = ?", (row["token_hash"],))
            g.auth_session = None
            g.clear_auth_cookie = True
            return
        g.user = user
    get_db().execute("UPDATE auth_sessions SET last_seen_at = ? WHERE token_hash = ?", (timestamp, row["token_hash"]))


def create_session(user_id=None, *, db=None, auth_version=0, mfa_verified_at=None):
    token = secrets.token_urlsafe(32)
    timestamp = now()
    lifetime = current_app.config["SESSION_ABSOLUTE_SECONDS"] if user_id else current_app.config["SESSION_IDLE_SECONDS"]
    row = {"token_hash": digest(token), "user_id": user_id, "csrf_token": secrets.token_urlsafe(32),
           "created_at": timestamp, "last_seen_at": timestamp, "expires_at": timestamp + lifetime,
           "auth_version": auth_version, "mfa_verified_at": mfa_verified_at}
    # MFA operations already hold a transaction; keep rotation in the same one.
    with (transaction() if db is None else nullcontext(db)) as connection:
        if g.auth_session:
            connection.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (g.auth_session["token_hash"],))
        connection.execute("""INSERT INTO auth_sessions
            (token_hash,user_id,csrf_token,created_at,last_seen_at,expires_at,auth_version,mfa_verified_at)
            VALUES (:token_hash,:user_id,:csrf_token,:created_at,:last_seen_at,:expires_at,:auth_version,:mfa_verified_at)""", row)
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
        if not valid_password_input(password) or len(password) < 7:
            raise ValueError("Mật khẩu phải có từ 7 đến 128 ký tự và không chứa ký tự NUL.")
        if (not any(unicodedata.category(char) == "Lu" for char in password)
                or not any("0" <= char <= "9" for char in password)
                or not any(unicodedata.category(char).startswith(("P", "S")) for char in password)):
            raise ValueError("Mật khẩu phải có chữ hoa, chữ số (0–9) và ký tự đặc biệt.")
    except ValueError as exc:
        return error(str(exc), 400)
    # Hash even duplicate requests to avoid a fast account-existence branch.
    password_hash = current_app.extensions["password_hasher"].hash(password)
    with transaction() as db:
        inserted = db.execute("INSERT INTO users (id, email, display_name, password_hash) VALUES (?, ?, ?, ?) ON CONFLICT(email) DO NOTHING",
                              (uuid4().hex, email, name, password_hash))
    if inserted.rowcount != 1:
        return error("Email đã được sử dụng.", 409)
    return jsonify(message="Đăng ký thành công. Bạn có thể đăng nhập."), 201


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
    user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    hasher = current_app.extensions["password_hasher"]
    valid = check_password(user, password)
    if not valid or user is None or not user["is_active"]:
        return error(LOGIN_FAILURE, 401)
    replacement_hash = hasher.hash(password) if hasher.check_needs_rehash(user["password_hash"]) else None
    with transaction() as db:
        # Password verification runs outside the lock. Reject account/session
        # changes made while it was in flight, including enabling/disabling MFA.
        current_user = db.execute("SELECT * FROM users WHERE id = ? AND is_active = 1", (user["id"],)).fetchone()
        if (live_session(db) is None or current_user is None
                or current_user["auth_version"] != user["auth_version"]
                or current_user["password_hash"] != user["password_hash"]):
            return error(LOGIN_FAILURE, 401)
        if replacement_hash is not None:
            db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (replacement_hash, user["id"]))
        if db.execute("SELECT 1 FROM user_totp WHERE user_id = ?", (user["id"],)).fetchone():
            session = create_session(db=db, auth_version=current_user["auth_version"])
            timestamp = now()
            expiry = timestamp + current_app.config["MFA_CHALLENGE_SECONDS"]
            db.execute("""INSERT INTO mfa_challenges
                (session_hash,user_id,auth_version,created_at,expires_at)
                VALUES (?,?,?,?,?)""", (session["token_hash"], user["id"], current_user["auth_version"], timestamp, expiry))
            return jsonify(mfa_required=True, csrf_token=session["csrf_token"], expires_at=expiry), 202
        create_session(user["id"], db=db, auth_version=current_user["auth_version"])
    return jsonify(user=public_user(current_user), csrf_token=g.auth_session["csrf_token"])


@bp.get("/me")
@require_login
def me():
    return jsonify(user=public_user(g.user), csrf_token=g.auth_session["csrf_token"])


@bp.post("/logout")
@require_csrf
def logout():
    get_db().execute("DELETE FROM auth_sessions WHERE token_hash = ?", (g.auth_session["token_hash"],))
    g.auth_session = None
    g.user = None
    g.clear_auth_cookie = True
    return jsonify(message="Đã đăng xuất.")
