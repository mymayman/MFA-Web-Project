"""Independent protocol, throttling and race regressions on disposable SQLite."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, current_thread

import pytest

from app.db import get_db
from conftest import csrf_headers, login, register
from test_mfa import PASSWORD, enable, otp_for, post, setup


def wrong_code(app, secret):
    accepted = {otp_for(app, secret, offset) for offset in (-30, 0, 30)}
    return next(f"{number:06d}" for number in range(4) if f"{number:06d}" not in accepted)


@pytest.mark.parametrize("otp", [None, "bad"])
def test_malformed_confirmation_does_not_activate_mfa(app, client, otp):
    setup(app, client)
    assert post(client, "confirm", {"otp": otp}).status_code == 400
    assert client.get("/api/auth/mfa/status").json["enabled"] is False
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM user_totp").fetchone()[0] == 0


def test_incorrect_well_formed_confirmation_keeps_enrollment_pending(app, client):
    secret, _ = setup(app, client)
    assert post(client, "confirm", {"otp": wrong_code(app, secret)}).status_code == 401
    assert client.get("/api/auth/mfa/status").json["enabled"] is False
    # An incorrect attempt must not consume or enable the credential.
    assert post(client, "confirm", {"otp": otp_for(app, secret)}).status_code == 200


def test_challenge_attempt_limit_is_enforced_independently_of_account_limit(app, client):
    secret, _ = enable(app, client)
    app.config.update(MFA_ACCOUNT_LIMIT=100, MFA_IP_LIMIT=100)
    app.extensions["test_clock"]["now"] += 30
    waiting = app.test_client()
    assert login(waiting).status_code == 202
    headers = csrf_headers(waiting)
    incorrect = wrong_code(app, secret)
    for _ in range(5):
        assert waiting.post("/api/auth/mfa/verify", json={"otp": incorrect}, headers=headers).status_code == 401
    result = waiting.post("/api/auth/mfa/verify", json={"otp": otp_for(app, secret)}, headers=headers)
    assert result.status_code == 429
    assert int(result.headers["Retry-After"]) > 0
    assert waiting.get("/api/auth/me").status_code == 401
    with app.app_context():
        assert get_db().execute("SELECT attempts FROM mfa_challenges").fetchone()[0] == 5


def test_otp_ip_limit_spans_accounts_and_does_not_trust_forwarded_for(app, client):
    first_secret, _ = setup(app, client)
    other = app.test_client()
    assert register(other, email="second@example.test").status_code == 201
    assert login(other, email="second@example.test").status_code == 200
    assert post(other, "setup", {"password": PASSWORD}).status_code == 200
    app.config.update(MFA_ACCOUNT_LIMIT=100, MFA_IP_LIMIT=2)
    for index, browser in enumerate((client, other)):
        headers = {**csrf_headers(browser), "X-Forwarded-For": f"198.51.100.{index + 1}"}
        assert browser.post("/api/auth/mfa/confirm", json={"otp": "bad"}, headers=headers).status_code == 400
    headers = {**csrf_headers(client), "X-Forwarded-For": "203.0.113.99"}
    result = client.post("/api/auth/mfa/confirm", json={"otp": otp_for(app, first_secret)}, headers=headers)
    assert result.status_code == 429
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM user_totp").fetchone()[0] == 0


def test_setup_password_reauthentication_has_persistent_account_limit(app, client):
    assert register(client).status_code == 201
    assert login(client).status_code == 200
    app.config.update(MFA_REAUTH_ACCOUNT_LIMIT=2, MFA_REAUTH_IP_LIMIT=100)
    for index in range(2):
        headers = {**csrf_headers(client), "X-Forwarded-For": f"198.51.100.{index + 1}"}
        assert client.post("/api/auth/mfa/setup", json={"password": "Wrong-password-1!"}, headers=headers).status_code == 401
    assert post(client, "setup", {"password": PASSWORD}).status_code == 429
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM totp_enrollments").fetchone()[0] == 0


def test_disable_shares_password_reauthentication_limit_with_setup(app, client):
    secret, _ = enable(app, client)
    # Setup already consumed one password reauthentication attempt.
    app.config.update(MFA_REAUTH_ACCOUNT_LIMIT=2, MFA_REAUTH_IP_LIMIT=100,
                      MFA_ACCOUNT_LIMIT=100, MFA_IP_LIMIT=100)
    app.extensions["test_clock"]["now"] += 30
    assert post(client, "disable", {"password": "Wrong-password-1!", "otp": otp_for(app, secret)}).status_code == 401
    assert post(client, "disable", {"password": PASSWORD, "otp": otp_for(app, secret)}).status_code == 429
    assert client.get("/api/auth/mfa/status").json["enabled"] is True


def test_concurrent_confirmation_only_activates_and_rotates_once(app, client):
    secret, _ = setup(app, client)
    cookie = client.get_cookie("mpay_session").value
    headers = csrf_headers(client)
    code = otp_for(app, secret)
    barrier = Barrier(2)

    def confirm(_):
        browser = app.test_client()
        browser.set_cookie("mpay_session", cookie)
        barrier.wait(timeout=10)
        result = browser.post("/api/auth/mfa/confirm", json={"otp": code}, headers=headers)
        return result.status_code, browser.get("/api/auth/me").status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(confirm, range(2)))
    assert sum(status == 200 for status, _ in results) == 1
    assert sum(authenticated == 200 for _, authenticated in results) == 1
    assert all(status in {200, 401, 403, 409, 410} for status, _ in results)
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT count(*) FROM user_totp").fetchone()[0] == 1
        assert db.execute("SELECT auth_version FROM users").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM totp_enrollments").fetchone()[0] == 0


def pause_password_verification(app, monkeypatch, prefix):
    verified, resume = Event(), Event()
    original = app.extensions["password_hasher"]

    class PausedHasher:
        def verify(self, encoded, password):
            valid = original.verify(encoded, password)
            if current_thread().name.startswith(prefix):
                verified.set()
                assert resume.wait(15)
            return valid

        def __getattr__(self, name):
            return getattr(original, name)

    monkeypatch.setitem(app.extensions, "password_hasher", PausedHasher())
    return verified, resume


def test_password_login_paused_before_disable_cannot_issue_stale_session(app, client, monkeypatch):
    secret, _ = enable(app, client)
    app.extensions["test_clock"]["now"] += 30
    waiting = app.test_client()
    headers = csrf_headers(waiting)
    prefix = "login-before-disable"
    verified, resume = pause_password_verification(app, monkeypatch, prefix)
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix=prefix) as pool:
        future = pool.submit(waiting.post, "/api/auth/login", json={"email": "research@example.test", "password": PASSWORD}, headers=headers)
        try:
            assert verified.wait(15)
            assert post(client, "disable", {"password": PASSWORD, "otp": otp_for(app, secret)}).status_code == 200
        finally:
            resume.set()
        result = future.result(timeout=15)
    assert result.status_code == 401
    assert waiting.get("/api/auth/me").status_code == 401
    assert login(waiting).status_code == 200


def test_setup_reauthentication_in_flight_cannot_survive_other_session_enabling_mfa(app, client, monkeypatch):
    secret, _ = setup(app, client)
    other = app.test_client()
    assert login(other).status_code == 200
    headers = csrf_headers(other)
    prefix = "setup-before-confirm"
    verified, resume = pause_password_verification(app, monkeypatch, prefix)
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix=prefix) as pool:
        future = pool.submit(other.post, "/api/auth/mfa/setup", json={"password": PASSWORD}, headers=headers)
        try:
            assert verified.wait(15)
            assert post(client, "confirm", {"otp": otp_for(app, secret)}).status_code == 200
        finally:
            resume.set()
        result = future.result(timeout=15)
    assert result.status_code == 401
    assert other.get("/api/auth/me").status_code == 401
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT count(*) FROM user_totp").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM totp_enrollments").fetchone()[0] == 0
