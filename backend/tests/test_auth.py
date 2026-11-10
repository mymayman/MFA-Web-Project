from concurrent.futures import ThreadPoolExecutor
import sqlite3
from uuid import UUID

import pytest

from app import create_app
from app.auth import digest
from app.db import get_db
from conftest import csrf_headers, login, register


def test_registration_normalization_hash_and_unique_identity(app, client):
    assert register(client).status_code == 201
    with app.app_context():
        user = get_db().execute("SELECT * FROM users").fetchone()
        assert UUID(user["id"]).version == 4
        assert user["email"] == "research@example.test"
        assert user["display_name"] == "Research User"
        assert user["is_active"] == 1
        assert user["created_at"].endswith("Z")
        assert user["password_hash"].startswith("$argon2id$v=19$m=65536,t=3,p=4$")
        assert app.extensions["password_hasher"].verify(user["password_hash"], "Research-only-password-2026!")
        assert "Research-only-password-2026!" not in user["password_hash"]
    assert client.get("/api/auth/me").status_code == 401


def test_duplicate_email_is_rejected_without_replacing_user(app, client):
    first = register(client)
    duplicate = register(client, email="RESEARCH@example.test", password="Another-test-password-2026!")
    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json["message"] == "Email đã được sử dụng."
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 1
    assert login(client, password="Another-test-password-2026!").status_code == 401
    assert login(client).status_code == 200


@pytest.mark.parametrize("overrides", [
    {"email": "bad"}, {"email": "a..b@example.test"}, {"email": "a@-bad.test"},
    {"email": "x\r\n@example.test"}, {"email": "người@example.test"},
    {"email": ["list@example.test"]}, {"password": "short6"},
    {"password": "x" * 129}, {"password": None}, {"display_name": " "},
    {"display_name": "x" * 61}, {"display_name": "bad\x00name"},
])
def test_registration_validates_input(app, client, overrides):
    assert register(client, **overrides).status_code == 400
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 0


@pytest.mark.parametrize("length", [7, 128])
def test_password_at_allowed_boundary_can_register_and_login(client, length):
    password = "A1!" + "p" * (length - 3)
    assert register(client, password=password).status_code == 201
    assert login(client, password=password).status_code == 200


def test_password_spaces_preserved_and_unicode_name_normalized(app, client):
    password = "  Password with spaces 1!  "
    assert register(client, password=password, display_name="Nguye\u0302\u0303n Minh").status_code == 201
    assert login(client, password=password.strip()).status_code == 401
    assert login(client, password=password).status_code == 200


def test_wrong_unknown_and_inactive_accounts_have_same_login_error(app, client):
    register(client)
    wrong = login(client, password="incorrect-test-password")
    unknown = login(client, email="nobody@example.test")
    with app.app_context():
        get_db().execute("UPDATE users SET is_active = 0")
    inactive = login(client)
    assert wrong.status_code == unknown.status_code == inactive.status_code == 401
    assert wrong.json == unknown.json == inactive.json
    assert client.get("/api/auth/me").status_code == 401


def test_login_rotates_anonymous_session_and_csrf(app, client):
    register(client)
    old_cookie = client.get_cookie("mpay_session").value
    old_csrf = csrf_headers(client)["X-CSRF-Token"]
    response = login(client)
    assert response.status_code == 200
    new_cookie = client.get_cookie("mpay_session").value
    assert new_cookie != old_cookie
    assert response.json["csrf_token"] != old_csrf
    assert "password_hash" not in response.json["user"]
    assert client.get("/api/auth/me").status_code == 200
    assert client.get("/api/dashboard").json["wallet_mode"] == "browser-demo"
    assert client.get("/dashboard").status_code == 200
    attacker = app.test_client()
    attacker.set_cookie("mpay_session", old_cookie)
    assert attacker.get("/api/auth/me").status_code == 401
    with app.app_context():
        session = get_db().execute("SELECT * FROM auth_sessions").fetchone()
        assert session["token_hash"] == digest(new_cookie)
        assert session["token_hash"] != new_cookie


def test_guest_cannot_access_protected_dashboard(client):
    assert client.get("/api/dashboard").status_code == 401
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert response.headers["Location"] == "/#login"
    assert client.get("/").status_code == 200  # Public login shell, not private data.


def test_logout_deletes_session_and_old_cookie_cannot_be_replayed(app, client):
    register(client)
    login(client)
    cookie = client.get_cookie("mpay_session").value
    assert client.post("/api/auth/logout", json={}, headers=csrf_headers(client)).status_code == 200
    assert client.get_cookie("mpay_session") is None
    assert client.get("/api/dashboard").status_code == 401
    replay = app.test_client()
    replay.set_cookie("mpay_session", cookie)
    assert replay.get("/api/auth/me").status_code == 401
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM auth_sessions WHERE token_hash = ?", (digest(cookie),)).fetchone()[0] == 0


@pytest.mark.parametrize("endpoint", ["register", "login", "logout"])
def test_csrf_required_for_every_auth_mutation(app, client, endpoint):
    register(client)
    login(client)
    valid = csrf_headers(client)
    for supplied in ({}, {"X-CSRF-Token": "wrong"}, {"X-CSRF-Token": "非ASCII"},
                     {**valid, "Origin": "https://attacker.test"},
                     {**valid, "Sec-Fetch-Site": "cross-site"}):
        response = client.post(f"/api/auth/{endpoint}", json={}, headers=supplied)
        assert response.status_code == 403
    other = app.test_client()
    assert client.post(f"/api/auth/{endpoint}", json={}, headers=csrf_headers(other)).status_code == 403
    assert client.get("/api/auth/me").status_code == 200


def test_csrf_is_bound_to_session_and_old_token_fails_after_login(client):
    register(client)
    old = csrf_headers(client)
    login(client)
    assert client.post("/api/auth/logout", json={}, headers=old).status_code == 403
    assert client.post("/api/auth/logout", json={}, headers=csrf_headers(client)).status_code == 200


def test_login_account_limits_unknown_and_known_with_same_policy(app, client):
    register(client)
    app.config.update(LOGIN_ACCOUNT_LIMIT=2, LOGIN_IP_LIMIT=100)
    for email in ("research@example.test", "unknown@example.test"):
        for _ in range(2):
            assert login(client, email=email, password="incorrect-test-password").status_code == 401
        blocked = login(client, email=email)
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) == 900
    app.extensions["test_clock"]["now"] += 901
    assert login(client).status_code == 200


def test_ip_limit_cannot_be_bypassed_with_forwarded_for(app, client):
    app.config.update(LOGIN_ACCOUNT_LIMIT=100, LOGIN_IP_LIMIT=2)
    headers = csrf_headers(client)
    for i in range(3):
        response = client.post("/api/auth/login", json={"email": f"nobody{i}@example.test", "password": "incorrect-test-password"},
                               headers={**headers, "X-Forwarded-For": f"192.0.2.{i}"})
        assert response.status_code == (401 if i < 2 else 429)


def test_rate_limits_are_atomic_across_concurrent_requests(app):
    app.config.update(LOGIN_ACCOUNT_LIMIT=3, LOGIN_IP_LIMIT=100)
    clients = [app.test_client() for _ in range(8)]
    headers = [csrf_headers(client) for client in clients]
    def attempt(index):
        return clients[index].post("/api/auth/login", json={"email": "nobody@example.test", "password": "incorrect-test-password"}, headers=headers[index]).status_code
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(attempt, range(8)))
    assert statuses.count(401) == 3
    assert statuses.count(429) == 5


def test_registration_and_anonymous_session_creation_are_limited(app, client):
    app.config["REGISTER_IP_LIMIT"] = 1
    assert register(client).status_code == 201
    assert register(client, email="second@example.test").status_code == 429
    app.config["CSRF_IP_LIMIT"] = 1
    assert app.test_client().get("/api/auth/csrf").status_code == 429


@pytest.mark.parametrize("expiry", ["idle", "absolute"])
def test_session_expiration_revokes_cookie(app, client, expiry):
    register(client)
    login(client)
    clock = app.extensions["test_clock"]
    if expiry == "idle":
        clock["now"] += app.config["SESSION_IDLE_SECONDS"]
    else:
        # Keep last_seen fresh to isolate the absolute timeout.
        clock["now"] += app.config["SESSION_ABSOLUTE_SECONDS"]
        with app.app_context():
            get_db().execute("UPDATE auth_sessions SET last_seen_at = ?", (clock["now"],))
    assert client.get("/api/dashboard").status_code == 401
    assert client.get_cookie("mpay_session") is None


def test_deactivated_user_loses_existing_session(app, client):
    register(client)
    login(client)
    with app.app_context():
        get_db().execute("UPDATE users SET is_active = 0")
    assert client.get("/api/auth/me").status_code == 401


def test_unknown_and_forged_session_cookies_are_rejected(client):
    for token in ("forged", "a" * 43):
        client.set_cookie("mpay_session", token)
        assert client.get("/api/auth/me").status_code == 401
        assert client.get_cookie("mpay_session") is None


def test_cookie_flags_http_https_and_explicit_secure(app):
    local = app.test_client().get("/api/auth/csrf")
    cookie = local.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie and "Path=/" in cookie
    assert "Secure;" not in cookie and "Domain=" not in cookie
    secure = app.test_client().get("/api/auth/csrf", base_url="https://localhost")
    assert "Secure;" in secure.headers["Set-Cookie"]
    assert "Strict-Transport-Security" in secure.headers
    app.config["SESSION_COOKIE_SECURE"] = True
    assert "Secure;" in app.test_client().get("/api/auth/csrf").headers["Set-Cookie"]


def test_schema_setup_is_idempotent_and_stores_no_finances(app, client):
    register(client)
    runner = app.test_cli_runner()
    assert runner.invoke(args=["init-db"]).exit_code == 0
    assert runner.invoke(args=["init-db"]).exit_code == 0
    with app.app_context():
        assert get_db().execute("PRAGMA user_version").fetchone()[0] == 3
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 1
        tables = {row[0] for row in get_db().execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert tables == {"users", "auth_sessions", "rate_limits", "user_totp", "totp_enrollments", "mfa_challenges"}


def test_newer_schema_is_refused_without_data_loss(app, client):
    register(client)
    with app.app_context():
        get_db().execute("PRAGMA user_version = 99")
    with pytest.raises(RuntimeError, match="newer"):
        create_app({"TESTING": True, "DATABASE": app.config["DATABASE"]})
    with sqlite3.connect(app.config["DATABASE"]) as connection:
        assert connection.execute("SELECT count(*) FROM users").fetchone()[0] == 1


def test_sessions_and_limits_survive_app_restart(app, client):
    register(client)
    login(client)
    cookie = client.get_cookie("mpay_session").value
    restarted = create_app({"TESTING": True, "DATABASE": app.config["DATABASE"], "TIME_PROVIDER": app.config["TIME_PROVIDER"]})
    other = restarted.test_client()
    other.set_cookie("mpay_session", cookie)
    assert other.get("/api/auth/me").status_code == 200
    with restarted.app_context():
        assert get_db().execute("SELECT count(*) FROM rate_limits WHERE bucket = 'login-email'").fetchone()[0] == 1


def test_unversioned_existing_database_requires_review(tmp_path):
    database = str(tmp_path / "legacy.sqlite3")
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE legacy_notes (note TEXT)")
        connection.execute("INSERT INTO legacy_notes VALUES ('preserve this record')")
    with pytest.raises(RuntimeError, match="Unversioned"):
        create_app({"TESTING": True, "DATABASE": database})
    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 0
        assert connection.execute("SELECT note FROM legacy_notes").fetchone()[0] == "preserve this record"
        assert connection.execute("SELECT count(*) FROM sqlite_master WHERE name = 'users'").fetchone()[0] == 0


def test_request_limits_and_security_headers(client):
    response = client.get("/")
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "script-src 'self'" in response.headers["Content-Security-Policy"]
    assert "Access-Control-Allow-Origin" not in response.headers
    assert client.get("/../backend/instance/mpay.sqlite3").status_code == 404
    assert client.get("/api/auth/me", base_url="http://attacker.test").status_code == 400
    assert client.post("/api/auth/register", json={"large": "x" * 9000}, headers=csrf_headers(client)).status_code == 413


def test_pruning_removes_only_expired_metadata(app, client):
    register(client)
    login(client)
    app.extensions["test_clock"]["now"] += 9000
    assert app.test_cli_runner().invoke(args=["prune-auth"]).exit_code == 0
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 1
        assert get_db().execute("SELECT count(*) FROM auth_sessions").fetchone()[0] == 0
