"""SQLite must serialize OTP consumption and concurrent MFA state transitions."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event, current_thread

from app.db import get_db
from conftest import csrf_headers, login
from test_mfa import PASSWORD, enable, otp_for, post, setup


def test_same_challenge_and_otp_can_only_authenticate_once(app, client):
    secret, _ = enable(app, client)
    app.extensions["test_clock"]["now"] += 30
    waiting = app.test_client()
    assert login(waiting).status_code == 202
    cookie = waiting.get_cookie("mpay_session").value
    headers = csrf_headers(waiting)
    code = otp_for(app, secret)
    barrier = Barrier(2)

    def verify(_):
        other = app.test_client()
        other.set_cookie("mpay_session", cookie)
        barrier.wait(timeout=10)
        result = other.post("/api/auth/mfa/verify", json={"otp": code}, headers=headers)
        return result.status_code, other.get("/api/auth/me").status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(verify, range(2)))
    assert sorted(status for status, _ in results).count(200) == 1
    assert all(status in {200, 401, 403, 409, 410} for status, _ in results)
    assert sum(authenticated == 200 for _, authenticated in results) == 1


def test_distinct_challenges_for_same_user_cannot_reuse_same_time_step(app, client):
    secret, _ = enable(app, client)
    app.extensions["test_clock"]["now"] += 30
    clients = [app.test_client(), app.test_client()]
    for other in clients:
        assert login(other).status_code == 202
    headers = [csrf_headers(other) for other in clients]
    barrier = Barrier(2)
    code = otp_for(app, secret)

    def verify(index):
        barrier.wait(timeout=10)
        return clients[index].post("/api/auth/mfa/verify", json={"otp": code}, headers=headers[index]).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(verify, range(2)))
    assert sorted(results) == [200, 401]


def test_password_login_started_before_mfa_enable_cannot_issue_password_session(app, client):
    secret, _ = setup(app, client)
    other = app.test_client()
    headers = csrf_headers(other)
    verified = Event()
    resume = Event()
    original = app.extensions["password_hasher"]

    class PausedHasher:
        def verify(self, encoded, password):
            result = original.verify(encoded, password)
            if current_thread().name.startswith("pending-login"):
                verified.set()
                assert resume.wait(10)
            return result

        def __getattr__(self, name):
            return getattr(original, name)

    app.extensions["password_hasher"] = PausedHasher()
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="pending-login") as pool:
        future = pool.submit(other.post, "/api/auth/login", json={"email": "research@example.test", "password": PASSWORD}, headers=headers)
        try:
            assert verified.wait(10)
            assert post(client, "confirm", {"otp": otp_for(app, secret)}).status_code == 200
        finally:
            resume.set()
        result = future.result(timeout=10)
    assert result.status_code in {202, 401, 409}
    assert other.get("/api/auth/me").status_code == 401


def test_disable_and_pending_verification_serialize_without_stale_sessions(app, client):
    secret, _ = enable(app, client)
    app.extensions["test_clock"]["now"] += 30
    waiting = app.test_client()
    assert login(waiting).status_code == 202
    headers = [csrf_headers(client), csrf_headers(waiting)]
    barrier = Barrier(2)
    code = otp_for(app, secret)

    def disable():
        barrier.wait(timeout=10)
        return client.post("/api/auth/mfa/disable", json={"password": PASSWORD, "otp": code}, headers=headers[0]).status_code

    def verify():
        barrier.wait(timeout=10)
        return waiting.post("/api/auth/mfa/verify", json={"otp": code}, headers=headers[1]).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.submit(disable), pool.submit(verify)
        results = a.result(timeout=15), b.result(timeout=15)
    assert results.count(200) == 1
    assert all(status in {200, 401, 403, 409, 410} for status in results)
    if results[0] == 200:
        assert waiting.get("/api/auth/me").status_code == 401
        with app.app_context():
            assert get_db().execute("SELECT count(*) FROM user_totp").fetchone()[0] == 0
    else:
        assert waiting.get("/api/auth/me").status_code == 200
