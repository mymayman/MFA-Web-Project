"""M-PAY same-origin Flask application. Never enable the debugger in deployment."""
import os
from pathlib import Path
import secrets
import time

from argon2 import PasswordHasher, Type
from flask import Flask, g, jsonify, redirect, request, send_from_directory
from werkzeug.exceptions import HTTPException

from . import auth, db


def create_app(test_config=None):
    from . import mfa, totp_crypto

    app = Flask(__name__, static_folder=None,
                instance_path=str(Path(__file__).resolve().parents[1] / "instance"))
    app.config.from_mapping(
        DATABASE=str(Path(app.instance_path) / "mpay.sqlite3"),
        MAX_CONTENT_LENGTH=8192,
        SESSION_COOKIE_NAME="mpay_session",
        SESSION_COOKIE_SECURE=os.environ.get("MPAY_COOKIE_SECURE") == "1",
        SESSION_IDLE_SECONDS=1800,
        SESSION_ABSOLUTE_SECONDS=28800,
        LOGIN_ACCOUNT_LIMIT=5,
        LOGIN_IP_LIMIT=30,
        REGISTER_IP_LIMIT=10,
        AUTH_RATE_WINDOW=900,
        CSRF_IP_LIMIT=60,
        CSRF_RATE_WINDOW=60,
        TOTP_KEY_FILE=os.environ.get("MPAY_TOTP_KEY_FILE"),
        MFA_CHALLENGE_SECONDS=300,
        MFA_ENROLLMENT_SECONDS=300,
        MFA_CHALLENGE_LIMIT=5,
        MFA_ACCOUNT_LIMIT=5,
        MFA_IP_LIMIT=30,
        MFA_RATE_WINDOW=900,
        MFA_REAUTH_ACCOUNT_LIMIT=5,
        MFA_REAUTH_IP_LIMIT=30,
        TRUSTED_HOSTS=os.environ.get("MPAY_TRUSTED_HOSTS", "localhost,127.0.0.1,[::1]").split(","),
        TIME_PROVIDER=time.time,
    )
    if test_config:
        app.config.update(test_config)
    if app.config["DATABASE"] == ":memory:":
        raise ValueError("Use a file-backed SQLite database with request-scoped connections.")
    # Validate the persistent encryption key before touching the database.
    totp_crypto.init_app(app)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    app.extensions["password_hasher"] = PasswordHasher(type=Type.ID)
    app.extensions["dummy_password_hash"] = app.extensions["password_hasher"].hash(secrets.token_urlsafe(32))
    db.init_app(app)
    with app.app_context():
        db.init_db()
        mfa.check_stored_secrets()
    app.before_request(auth.load_session)
    app.register_blueprint(auth.bp)
    app.register_blueprint(mfa.bp)
    frontend = Path(__file__).resolve().parents[2] / "frontend"

    @app.get("/")
    @app.get("/index.html")
    def index():
        return send_from_directory(frontend, "index.html")

    @app.get("/dashboard")
    def dashboard_page():
        if g.user is None:
         return redirect("/#login")
        return send_from_directory(frontend, "index.html")

    @app.get("/api/dashboard")
    @auth.require_login
    def dashboard_data():
        # Only identity is server-backed. No financial fixtures become DB rows.
        return jsonify(user=auth.public_user(g.user), wallet_mode="browser-demo")

    @app.get("/<path:filename>")
    def frontend_asset(filename):
        if filename not in {"style.css", "app.js", "demo-data.js", "auth-client.js"}:
            return jsonify(message="Không tìm thấy tài nguyên."), 404
        return send_from_directory(frontend, filename)

    @app.after_request
    def security_headers(response):
        auth.set_session_cookie(response)
        response.headers["Cache-Control"] = "no-store"
        response.vary.add("Cookie")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @app.errorhandler(HTTPException)
    def http_error(exc):
        messages = {400: "Yêu cầu không hợp lệ.", 404: "Không tìm thấy tài nguyên.",
                    405: "Phương thức không được hỗ trợ.", 413: "Dữ liệu yêu cầu quá lớn."}
        return jsonify(message=messages.get(exc.code, "Không thể xử lý yêu cầu.")), exc.code

    return app
