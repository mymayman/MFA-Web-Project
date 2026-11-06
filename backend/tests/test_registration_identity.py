from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest

from app import create_app
from app.db import get_db
from conftest import login, register


def test_registration_without_phone_succeeds(app, client):
    assert register(client).status_code == 201
    with app.app_context():
        assert get_db().execute("SELECT phone FROM users").fetchone()[0] is None
    response = login(client)
    assert response.status_code == 200
    assert "phone" not in response.json["user"]


@pytest.mark.parametrize("unused_phone", ["0900000001", "invalid-old-client-value", None])
def test_removed_phone_field_is_not_collected(app, client, unused_phone):
    assert register(client, phone=unused_phone).status_code == 201
    with app.app_context():
        assert get_db().execute("SELECT phone FROM users").fetchone()[0] is None


def test_different_emails_can_register_even_with_same_unused_phone(app, client):
    assert register(client, phone="0900000001").status_code == 201
    assert register(client, email="second@example.test", phone="0900000001").status_code == 201
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 2


def test_concurrent_duplicate_email_is_enforced_by_database(app):
    clients = [app.test_client(), app.test_client()]
    def attempt(index):
        return register(clients[index]).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == [201, 409]
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 1


def test_legacy_phone_data_is_preserved_but_not_exposed(app, client):
    register(client)
    with app.app_context():
        get_db().execute("UPDATE users SET phone = '+84900000001'")
    response = login(client)
    assert response.status_code == 200
    assert "phone" not in response.json["user"]
    with app.app_context():
        assert get_db().execute("SELECT phone FROM users").fetchone()[0] == "+84900000001"


def test_v1_migration_preserves_legacy_users_sessions_and_login(tmp_path):
    database = str(tmp_path / "legacy-v1.sqlite3")
    from argon2 import PasswordHasher
    legacy_password = "old-simple-password"
    encoded = PasswordHasher().hash(legacy_password)
    with sqlite3.connect(database) as connection:
        connection.executescript("""
        CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
          display_name TEXT NOT NULL, password_hash TEXT NOT NULL, is_active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
        CREATE TABLE auth_sessions (token_hash TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id),
          csrf_token TEXT NOT NULL, created_at INTEGER NOT NULL,last_seen_at INTEGER NOT NULL,expires_at INTEGER NOT NULL);
        CREATE TABLE rate_limits (bucket TEXT NOT NULL,key_hash TEXT NOT NULL,window_start INTEGER NOT NULL,
          attempts INTEGER NOT NULL,PRIMARY KEY(bucket,key_hash));
        PRAGMA user_version=1;
        """)
        connection.execute("INSERT INTO users (id,email,display_name,password_hash) VALUES (?,?,?,?)",
                           ("legacy-id", "legacy@example.test", "Legacy Research", encoded))
        connection.execute("INSERT INTO auth_sessions VALUES ('old-session','legacy-id','old-csrf',1,1,9999999999)")
        connection.execute("INSERT INTO rate_limits VALUES ('old-limit','old-key',1,4)")
        original = connection.execute("SELECT * FROM users").fetchone()
    migrated = create_app({"TESTING": True, "DATABASE": database})
    with migrated.app_context():
        db = get_db()
        assert db.execute("PRAGMA user_version").fetchone()[0] == 2
        user = db.execute("SELECT * FROM users").fetchone()
        assert tuple(user)[:6] == original
        assert user["phone"] is None
        assert db.execute("SELECT count(*) FROM auth_sessions").fetchone()[0] == 1
        assert db.execute("SELECT attempts FROM rate_limits WHERE bucket='old-limit'").fetchone()[0] == 4
    client = migrated.test_client()
    response = login(client, email="legacy@example.test", password=legacy_password)
    assert response.status_code == 200
    assert "phone" not in response.json["user"]
    assert migrated.test_cli_runner().invoke(args=["init-db"]).exit_code == 0
