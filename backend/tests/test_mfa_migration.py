"""Schema upgrades use disposable databases, never the local running instance."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3

from argon2 import PasswordHasher
import pytest

from app import create_app
from app import db as database_module
from app.auth import digest
from app.db import get_db, init_db


TIMESTAMP = 1_800_000_000
LEGACY_COOKIE = "S" * 43


def legacy_database(path, version=2):
    phone_column = "phone TEXT," if version == 2 else ""
    with sqlite3.connect(path) as connection:
        connection.executescript(f"""
        CREATE TABLE users (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
          {phone_column} display_name TEXT NOT NULL,password_hash TEXT NOT NULL,
          is_active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
        CREATE TABLE auth_sessions (token_hash TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
          csrf_token TEXT NOT NULL,created_at INTEGER NOT NULL,last_seen_at INTEGER NOT NULL,expires_at INTEGER NOT NULL);
        CREATE INDEX auth_sessions_user ON auth_sessions(user_id);
        CREATE INDEX auth_sessions_expiry ON auth_sessions(expires_at);
        CREATE TABLE rate_limits (bucket TEXT NOT NULL,key_hash TEXT NOT NULL,window_start INTEGER NOT NULL,
          attempts INTEGER NOT NULL,PRIMARY KEY(bucket,key_hash));
        PRAGMA user_version={version};
        """)
        if version == 2:
            connection.execute("CREATE UNIQUE INDEX users_phone_unique ON users(phone)")
        encoded = PasswordHasher().hash("Legacy-test-password1!")
        connection.execute("INSERT INTO users (id,email,display_name,password_hash,is_active,created_at) VALUES (?,?,?,?,?,?)",
                           ("preserved-user", "preserved@example.test", "Legacy Research", encoded, 1, "2026-11-01T10:00:00Z"))
        if version == 2:
            connection.execute("UPDATE users SET phone='+84900000001'")
        connection.execute("INSERT INTO auth_sessions VALUES (?,?,?,?,?,?)",
                           (digest(LEGACY_COOKIE), "preserved-user", "preserved-csrf", TIMESTAMP, TIMESTAMP, TIMESTAMP + 20000))
        connection.execute("INSERT INTO rate_limits VALUES ('login-email','preserved-limit',?,3)", (TIMESTAMP,))
        connection.row_factory = sqlite3.Row
        return {
            "user": dict(connection.execute("SELECT * FROM users").fetchone()),
            "session": dict(connection.execute("SELECT * FROM auth_sessions").fetchone()),
            "limit": dict(connection.execute("SELECT * FROM rate_limits").fetchone()),
        }


@pytest.mark.parametrize("source_version", [1, 2])
def test_migration_to_v3_preserves_users_hashes_sessions_and_counters(tmp_path, source_version):
    path = tmp_path / "legacy.sqlite3"
    original = legacy_database(path, source_version)
    app = create_app({"TESTING": True, "DATABASE": str(path), "TIME_PROVIDER": lambda: TIMESTAMP})
    with app.app_context():
        db = get_db()
        assert db.execute("PRAGMA user_version").fetchone()[0] == 3
        user = dict(db.execute("SELECT * FROM users").fetchone())
        session = dict(db.execute("SELECT * FROM auth_sessions").fetchone())
        for key, value in original["user"].items():
            assert user[key] == value
        for key, value in original["session"].items():
            assert session[key] == value
        assert user["auth_version"] == session["auth_version"] == 0
        assert session["mfa_verified_at"] is None
        assert user["phone"] == ("+84900000001" if source_version == 2 else None)
        assert dict(db.execute("SELECT * FROM rate_limits").fetchone()) == original["limit"]
        for table in ("user_totp", "totp_enrollments", "mfa_challenges"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert app.extensions["password_hasher"].verify(user["password_hash"], "Legacy-test-password1!")
    client = app.test_client()
    client.set_cookie("mpay_session", LEGACY_COOKIE)
    assert client.get("/api/auth/me").status_code == 200


@pytest.mark.parametrize("source_version", [1, 2])
def test_failed_migration_rolls_back_ddl_version_and_data(tmp_path, monkeypatch, source_version):
    path = tmp_path / "rollback.sqlite3"
    original = legacy_database(path, source_version)
    execute_schema = database_module._execute_schema

    def fail_after_ddl(db, schema):
        execute_schema(db, schema)
        raise sqlite3.OperationalError("injected migration failure")

    monkeypatch.setattr(database_module, "_execute_schema", fail_after_ddl)
    with pytest.raises(sqlite3.OperationalError, match="injected"):
        create_app({"TESTING": True, "DATABASE": str(path)})
    with sqlite3.connect(path) as connection:
        connection.row_factory = sqlite3.Row
        assert connection.execute("PRAGMA user_version").fetchone()[0] == source_version
        assert dict(connection.execute("SELECT * FROM users").fetchone()) == original["user"]
        assert dict(connection.execute("SELECT * FROM auth_sessions").fetchone()) == original["session"]
        assert dict(connection.execute("SELECT * FROM rate_limits").fetchone()) == original["limit"]
        assert connection.execute("SELECT count(*) FROM sqlite_master WHERE name IN ('user_totp','totp_enrollments','mfa_challenges')").fetchone()[0] == 0


def test_concurrent_startup_migrates_v2_once_without_lost_records(tmp_path):
    path = tmp_path / "concurrent.sqlite3"
    original = legacy_database(path)

    def start(_index):
        app = create_app({"TESTING": True, "DATABASE": str(path)})
        with app.app_context():
            init_db()
            db = get_db()
            return db.execute("PRAGMA user_version").fetchone()[0], db.execute("SELECT password_hash FROM users").fetchone()[0]

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(start, range(3)))
    assert results == [(3, original["user"]["password_hash"])] * 3
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT count(*) FROM users").fetchone()[0] == 1
        assert connection.execute("SELECT count(*) FROM auth_sessions").fetchone()[0] == 1
        assert connection.execute("SELECT attempts FROM rate_limits").fetchone()[0] == 3


def test_v3_reinitialization_preserves_mfa_rows_and_session_links(app):
    from app.totp_crypto import encrypt_secret

    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO users (id,email,display_name,password_hash) VALUES ('u','mfa@example.test','MFA','test-hash')")
        db.execute("INSERT INTO auth_sessions (token_hash,user_id,csrf_token,created_at,last_seen_at,expires_at) VALUES ('s','u','csrf',1,1,9999999999)")
        ciphertext = encrypt_secret("u", "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP")
        db.execute("INSERT INTO user_totp VALUES ('u',?,1,100)", (ciphertext,))
        db.execute("INSERT INTO mfa_challenges (session_hash,user_id,auth_version,created_at,expires_at) VALUES ('s','u',0,1,9999999999)")
        before = {table: [tuple(row) for row in db.execute(f"SELECT * FROM {table}")]
                  for table in ("users", "auth_sessions", "user_totp", "mfa_challenges")}
        init_db()
        init_db()
        for table, rows in before.items():
            assert [tuple(row) for row in db.execute(f"SELECT * FROM {table}")] == rows
        db.execute("DELETE FROM auth_sessions WHERE token_hash='s'")
        assert db.execute("SELECT count(*) FROM mfa_challenges").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM user_totp").fetchone()[0] == 1
