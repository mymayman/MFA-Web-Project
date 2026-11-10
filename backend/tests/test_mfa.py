"""Real TOTP flows use only disposable accounts, keys and SQLite databases."""
import base64
import re
from urllib.parse import parse_qs, unquote, urlsplit

import pyotp
import pytest

from app.db import get_db
from app.totp_crypto import decrypt_secret
from conftest import csrf_headers, login, register


PASSWORD = "Research-only-password-2026!"


@pytest.mark.parametrize("timestamp,expected", [
    (59, "287082"), (1111111109, "081804"), (1111111111, "050471"),
    (1234567890, "005924"), (2000000000, "279037"), (20000000000, "353130"),
])
def test_totp_matches_rfc6238_sha1_vectors_at_six_digits(timestamp, expected):
    from app.mfa import totp
    # Public RFC 6238 Appendix B key; never used by an application account.
    published_key = base64.b32encode(b"12345678901234567890").decode("ascii")
    assert totp(published_key).at(timestamp) == expected


def post(client, action, fields=None):
    return client.post("/api/auth/mfa/" + action, json=fields or {}, headers=csrf_headers(client))


def secret_for(app, table="totp_enrollments"):
    assert table in {"totp_enrollments", "user_totp"}
    with app.app_context():
        row = get_db().execute(f"SELECT user_id,ciphertext FROM {table}").fetchone()
        assert row is not None
        return decrypt_secret(row["user_id"], row["ciphertext"])


def otp_for(app, secret, offset=0):
    return pyotp.TOTP(secret).at(app.extensions["test_clock"]["now"] + offset)


def setup(app, client):
    assert register(client).status_code == 201
    assert login(client).status_code == 200
    result = post(client, "setup", {"password": PASSWORD})
    assert result.status_code == 200
    return secret_for(app), result


def enable(app, client):
    secret, _ = setup(app, client)
    result = post(client, "confirm", {"otp": otp_for(app, secret)})
    assert result.status_code == 200
    return secret, result


def challenge(app, client, secret):
    assert client.post("/api/auth/logout", json={}, headers=csrf_headers(client)).status_code == 200
    app.extensions["test_clock"]["now"] += 30
    response = login(client)
    assert response.status_code == 202
    assert response.json["mfa_required"] is True
    assert "user" not in response.json
    return response


def test_setup_is_encrypted_pending_and_qr_has_standard_totp_parameters(app, client, monkeypatch):
    provisioning = {}
    original = pyotp.TOTP.provisioning_uri

    def inspect_uri(self, *args, **kwargs):
        uri = original(self, *args, **kwargs)
        parsed = urlsplit(uri)
        provisioning.update(scheme=parsed.scheme, host=parsed.netloc,
                            label=unquote(parsed.path), query=parse_qs(parsed.query))
        return uri

    monkeypatch.setattr(pyotp.TOTP, "provisioning_uri", inspect_uri)
    secret, result = setup(app, client)
    assert provisioning["scheme"] == "otpauth" and provisioning["host"] == "totp"
    assert provisioning["label"] == "/M-PAY:research@example.test"
    assert provisioning["query"]["issuer"] == ["M-PAY"]
    # Omitted parameters have these standard defaults in Authenticator apps.
    assert provisioning["query"].get("algorithm", ["SHA1"]) == ["SHA1"]
    assert provisioning["query"].get("digits", ["6"]) == ["6"]
    assert provisioning["query"].get("period", ["30"]) == ["30"]
    assert len(secret) >= 32 and re.fullmatch("[A-Z2-7]+", secret)
    assert result.headers["Cache-Control"] == "no-store"
    assert result.json["qr_data_url"].startswith("data:image/svg+xml;base64,")
    svg = base64.b64decode(result.json["qr_data_url"].split(",", 1)[1])
    assert b"<svg" in svg and b"<path" in svg
    assert "secret" not in result.json and "uri" not in result.json
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT count(*) FROM user_totp").fetchone()[0] == 0
        blob = bytes(db.execute("SELECT ciphertext FROM totp_enrollments").fetchone()[0])
        assert secret.encode() not in blob
    assert client.get("/api/auth/mfa/status").json["enabled"] is False
    # Pending enrollment must not accidentally turn password login into MFA.
    other = app.test_client()
    assert login(other).status_code == 200


def test_enrollment_confirmation_rotates_session_and_survives_reload(app, client):
    secret, _ = setup(app, client)
    old_cookie = client.get_cookie("mpay_session").value
    old_csrf = csrf_headers(client)["X-CSRF-Token"]
    response = post(client, "confirm", {"otp": otp_for(app, secret)})
    assert response.status_code == 200 and response.json["enabled"] is True
    assert client.get_cookie("mpay_session").value != old_cookie
    assert response.json["csrf_token"] != old_csrf
    assert client.get("/api/auth/mfa/status").json["enabled"] is True
    assert secret_for(app, "user_totp") == secret
    with app.app_context():
        db = get_db()
        assert db.execute("SELECT count(*) FROM totp_enrollments").fetchone()[0] == 0
        assert db.execute("SELECT last_accepted_step FROM user_totp").fetchone()[0] == app.extensions["test_clock"]["now"] // 30
    replay = app.test_client()
    replay.set_cookie("mpay_session", old_cookie)
    assert replay.get("/api/auth/me").status_code == 401


def test_setup_requires_password_reauthentication_and_cannot_replace_enabled_factor(app, client):
    assert register(client).status_code == 201
    assert login(client).status_code == 200
    assert post(client, "setup", {"password": "Wrong-password-1!"}).status_code == 401
    assert post(client, "setup", {"password": PASSWORD}).status_code == 200
    secret = secret_for(app)
    assert post(client, "confirm", {"otp": otp_for(app, secret)}).status_code == 200
    assert post(client, "setup", {"password": PASSWORD}).status_code == 409
    assert secret_for(app, "user_totp") == secret


def test_unconfirmed_enrollment_expires_and_cannot_be_confirmed(app, client):
    secret, _ = setup(app, client)
    app.extensions["test_clock"]["now"] += 301
    assert post(client, "confirm", {"otp": otp_for(app, secret)}).status_code == 410
    assert client.get("/api/auth/mfa/status").json["enabled"] is False


def test_enrollment_bound_to_session_and_cancel_does_not_logout_user(app, client):
    secret, _ = setup(app, client)
    other = app.test_client()
    assert login(other).status_code == 200
    assert post(other, "confirm", {"otp": otp_for(app, secret)}).status_code in {401, 409, 410}
    assert post(client, "cancel").status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert post(client, "confirm", {"otp": otp_for(app, secret)}).status_code in {401, 409, 410}


def test_login_requires_second_factor_and_rotates_cookie_and_csrf(app, client):
    secret, _ = enable(app, client)
    response = challenge(app, client, secret)
    waiting_cookie = client.get_cookie("mpay_session").value
    waiting_csrf = response.json["csrf_token"]
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/dashboard").status_code == 302
    assert client.get("/api/auth/mfa/status").status_code == 401
    assert client.get("/api/auth/mfa/challenge").json["mfa_required"] is True
    with app.app_context():
        from app.auth import digest
        session = get_db().execute("SELECT * FROM auth_sessions WHERE token_hash=?", (digest(waiting_cookie),)).fetchone()
        assert session["user_id"] is None
    response = post(client, "verify", {"otp": otp_for(app, secret)})
    assert response.status_code == 200 and response.json["user"]["email"] == "research@example.test"
    assert client.get_cookie("mpay_session").value != waiting_cookie
    assert response.json["csrf_token"] != waiting_csrf
    assert client.get("/api/auth/me").status_code == 200
    assert client.get("/api/dashboard").status_code == 200
    old = app.test_client()
    old.set_cookie("mpay_session", waiting_cookie)
    assert old.get("/api/auth/me").status_code == 401
    assert old.post("/api/auth/mfa/verify", json={"otp": otp_for(app, secret)}, headers={"X-CSRF-Token": waiting_csrf}).status_code != 200


@pytest.mark.parametrize("otp", [None, 123456, True, "", "12345", "1234567", " 123456", "123456 ", "１２３４５６", "١٢٣٤٥٦", "12345\n", ["123456"]])
def test_server_rejects_malformed_otp_without_authenticating(app, client, otp):
    secret, _ = enable(app, client)
    challenge(app, client, secret)
    response = post(client, "verify", {"otp": otp})
    assert response.status_code == 400
    assert client.get("/api/auth/me").status_code == 401


def test_wrong_and_expired_otp_cannot_create_session(app, client):
    secret, _ = enable(app, client)
    challenge(app, client, secret)
    # A genuine old code outside the accepted window must fail.
    assert post(client, "verify", {"otp": otp_for(app, secret, -90)}).status_code == 401
    app.extensions["test_clock"]["now"] += 301
    assert post(client, "verify", {"otp": otp_for(app, secret)}).status_code == 410
    assert client.get("/api/auth/me").status_code == 401


def test_enrollment_code_and_login_code_cannot_be_replayed(app, client):
    secret, _ = enable(app, client)
    old_code = otp_for(app, secret)
    challenge(app, client, secret)
    assert post(client, "verify", {"otp": old_code}).status_code == 401
    current_code = otp_for(app, secret)
    assert post(client, "verify", {"otp": current_code}).status_code == 200
    # Disable is also sensitive to the global time-step replay guard.
    assert post(client, "disable", {"password": PASSWORD, "otp": current_code}).status_code == 401
    assert client.get("/api/auth/mfa/status").json["enabled"] is True


def test_adjacent_clock_window_accepts_one_step_and_rejects_two(app, client):
    secret, _ = enable(app, client)
    challenge(app, client, secret)
    assert post(client, "verify", {"otp": otp_for(app, secret, 60)}).status_code == 401
    assert post(client, "verify", {"otp": otp_for(app, secret, 30)}).status_code == 200


def test_otp_rate_limit_cannot_be_reset_with_new_challenge(app, client):
    secret, _ = enable(app, client)
    challenge(app, client, secret)
    for _ in range(app.config["MFA_CHALLENGE_LIMIT"]):
        result = post(client, "verify", {"otp": "bad"})
        assert result.status_code in {400, 429}
    limited = post(client, "verify", {"otp": otp_for(app, secret)})
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) > 0
    assert login(client).status_code == 202
    assert post(client, "verify", {"otp": otp_for(app, secret)}).status_code == 429
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("action", ["setup", "confirm", "verify", "disable", "cancel"])
def test_mfa_mutations_require_bound_csrf_and_same_origin(app, client, action):
    assert register(client).status_code == 201
    assert login(client).status_code == 200
    assert client.post("/api/auth/mfa/" + action, json={}).status_code == 403
    headers = csrf_headers(client)
    headers["Origin"] = "https://attacker.test"
    assert client.post("/api/auth/mfa/" + action, json={}, headers=headers).status_code == 403


def test_disable_requires_password_and_fresh_otp_and_restores_password_login(app, client):
    secret, _ = enable(app, client)
    app.extensions["test_clock"]["now"] += 30
    assert post(client, "disable", {"password": "Wrong-password-1!", "otp": otp_for(app, secret)}).status_code == 401
    old_cookie = client.get_cookie("mpay_session").value
    result = post(client, "disable", {"password": PASSWORD, "otp": otp_for(app, secret)})
    assert result.status_code == 200 and result.json["enabled"] is False
    assert client.get_cookie("mpay_session").value != old_cookie
    assert client.get("/api/auth/mfa/status").json["enabled"] is False
    other = app.test_client()
    other.set_cookie("mpay_session", old_cookie)
    assert other.get("/api/auth/me").status_code == 401
    assert login(other).status_code == 200
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM user_totp").fetchone()[0] == 0


def test_enable_revokes_other_password_sessions(app, client):
    secret, _ = setup(app, client)
    other = app.test_client()
    assert login(other).status_code == 200
    assert post(client, "confirm", {"otp": otp_for(app, secret)}).status_code == 200
    assert other.get("/api/auth/me").status_code == 401


def test_disable_revokes_other_mfa_sessions_and_pending_challenges(app, client):
    secret, _ = enable(app, client)
    other = app.test_client()
    waiting = app.test_client()
    app.extensions["test_clock"]["now"] += 30
    assert login(other).status_code == 202
    assert post(other, "verify", {"otp": otp_for(app, secret)}).status_code == 200
    assert login(waiting).status_code == 202
    app.extensions["test_clock"]["now"] += 30
    assert post(client, "disable", {"password": PASSWORD, "otp": otp_for(app, secret)}).status_code == 200
    assert other.get("/api/auth/me").status_code == 401
    assert post(waiting, "verify", {"otp": otp_for(app, secret)}).status_code != 200


def test_cancel_or_logout_pending_challenge_never_authenticates(app, client):
    secret, _ = enable(app, client)
    challenge(app, client, secret)
    assert post(client, "cancel").status_code == 200
    assert client.get("/api/auth/mfa/challenge").json["mfa_required"] is False
    assert post(client, "verify", {"otp": otp_for(app, secret)}).status_code != 200
    assert login(client).status_code == 202
    assert client.post("/api/auth/logout", json={}, headers=csrf_headers(client)).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert post(client, "verify", {"otp": otp_for(app, secret)}).status_code != 200


def test_inactive_account_cannot_finish_existing_challenge(app, client):
    secret, _ = enable(app, client)
    challenge(app, client, secret)
    with app.app_context():
        get_db().execute("UPDATE users SET is_active=0")
    assert post(client, "verify", {"otp": otp_for(app, secret)}).status_code != 200
    assert client.get("/api/auth/me").status_code == 401


def test_ciphertext_tampering_does_not_downgrade_to_password_login(app, client):
    secret, _ = enable(app, client)
    with app.app_context():
        get_db().execute("UPDATE user_totp SET ciphertext=?", (b"corrupt-not-a-secret",))
    challenge(app, client, secret)
    result = post(client, "verify", {"otp": otp_for(app, secret)})
    assert result.status_code in {401, 503}
    assert client.get("/api/auth/me").status_code == 401


def test_mfa_secret_otp_and_password_not_in_response_or_logs(app, client, caplog):
    secret, _ = enable(app, client)
    response = challenge(app, client, secret)
    code = otp_for(app, secret)
    result = post(client, "verify", {"otp": code})
    assert result.status_code == 200
    for sensitive in [secret, PASSWORD]:
        assert sensitive not in caplog.text
        assert sensitive not in response.get_data(as_text=True)
        assert sensitive not in result.get_data(as_text=True)
    assert code not in caplog.text
    assert not {"otp", "secret", "password", "token"}.intersection(result.json)
