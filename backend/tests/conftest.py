import secrets

import pytest

from app import create_app


@pytest.fixture(autouse=True)
def totp_key_file(tmp_path_factory, monkeypatch):
    # Each test gets a disposable key outside the repository and live instance.
    key_file = tmp_path_factory.mktemp("totp-key") / "totp.key"
    key_file.write_bytes(secrets.token_bytes(32))
    key_file.chmod(0o600)
    monkeypatch.setenv("MPAY_TOTP_KEY_FILE", str(key_file))
    return key_file


@pytest.fixture
def app(tmp_path):
    clock = {"now": 1_800_000_000}
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "auth-test.sqlite3"),
                      "TIME_PROVIDER": lambda: clock["now"]})
    app.extensions["test_clock"] = clock
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def csrf_headers(client, **kwargs):
    response = client.get("/api/auth/csrf", **kwargs)
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json["csrf_token"]}


def register(client, **overrides):
    fields = {"display_name": "  Research   User  ", "email": "  Research@Example.test  ",
              "password": "Research-only-password-2026!"}
    fields.update(overrides)
    return client.post("/api/auth/register", json=fields, headers=csrf_headers(client))


def login(client, **overrides):
    fields = {"email": "research@example.test", "password": "Research-only-password-2026!"}
    fields.update(overrides)
    return client.post("/api/auth/login", json=fields, headers=csrf_headers(client))
