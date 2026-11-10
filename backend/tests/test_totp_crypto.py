import os
from pathlib import Path
import secrets

from flask import Flask
import pytest

from app import create_app
from app.totp_crypto import SecretError, create_key_file, decrypt_secret, encrypt_secret, init_app


TEST_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"


def test_secret_encryption_has_random_nonce_and_is_bound_to_account(app, caplog):
    with app.app_context():
        first = encrypt_secret("account-a", TEST_SECRET)
        second = encrypt_secret("account-a", TEST_SECRET)
        assert first != second
        assert TEST_SECRET.encode() not in first
        assert len(first) == 61
        assert decrypt_secret("account-a", first) == TEST_SECRET
        with pytest.raises(SecretError):
            decrypt_secret("account-b", first)
    assert TEST_SECRET not in caplog.text


@pytest.mark.parametrize("mutation", ["version", "nonce", "ciphertext", "tag", "truncate", "not-bytes"])
def test_tampered_secret_is_rejected_without_exposing_values(app, mutation):
    with app.app_context():
        encrypted = encrypt_secret("user", TEST_SECRET)
        if mutation == "not-bytes":
            damaged = encrypted.hex()
        elif mutation == "truncate":
            damaged = encrypted[:-1]
        else:
            index = {"version": 0, "nonce": 3, "ciphertext": 15, "tag": -1}[mutation]
            damaged = bytearray(encrypted)
            damaged[index] ^= 1
            damaged = bytes(damaged)
        with pytest.raises(SecretError) as failure:
            decrypt_secret("user", damaged)
        assert TEST_SECRET not in str(failure.value)
        assert encrypted.hex() not in str(failure.value)


def test_wrong_key_cannot_decrypt_or_return_partial_cleartext(app):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    with app.app_context():
        encrypted = encrypt_secret("user", TEST_SECRET)
        app.extensions["totp_cipher"] = AESGCM(secrets.token_bytes(32))
        with pytest.raises(SecretError):
            decrypt_secret("user", encrypted)


def test_missing_key_fails_before_creating_database(tmp_path, monkeypatch):
    monkeypatch.delenv("MPAY_TOTP_KEY_FILE")
    path = tmp_path / "must-not-be-created" / "auth.sqlite3"
    with pytest.raises(RuntimeError, match="MPAY_TOTP_KEY_FILE"):
        create_app({"TESTING": True, "DATABASE": str(path)})
    assert not path.exists()
    assert not path.parent.exists()


@pytest.mark.parametrize("key", [b"", b"x" * 31, b"x" * 33])
def test_invalid_key_length_fails_before_creating_database(tmp_path, monkeypatch, key):
    path = tmp_path / "invalid.key"
    path.write_bytes(key)
    path.chmod(0o600)
    monkeypatch.setenv("MPAY_TOTP_KEY_FILE", str(path))
    database = tmp_path / "database" / "not-created.sqlite3"
    with pytest.raises(RuntimeError, match="exactly 32"):
        create_app({"TESTING": True, "DATABASE": str(database)})
    assert not database.exists()


def test_key_inside_repository_is_refused_without_reading_or_creating_file(tmp_path):
    app = Flask(__name__)
    app.config.update(DATABASE=str(tmp_path / "auth.sqlite3"),
                      TOTP_KEY_FILE=str(Path(__file__).resolve().parents[2] / "do-not-create.key"))
    with pytest.raises(RuntimeError, match="outside the repository"):
        init_app(app)


def test_key_under_database_directory_is_refused_before_reading(tmp_path):
    app = Flask(__name__)
    app.config.update(DATABASE=str(tmp_path / "db" / "auth.sqlite3"),
                      TOTP_KEY_FILE=str(tmp_path / "db" / "nested" / "key"))
    with pytest.raises(RuntimeError, match="outside the database directory"):
        init_app(app)


def test_restart_with_wrong_key_refuses_startup_and_preserves_data(app, client):
    import sqlite3
    from test_mfa import enable

    enable(app, client)
    database = app.config["DATABASE"]
    with sqlite3.connect(database) as db:
        old_user = db.execute("SELECT * FROM users").fetchone()
        old_credential = db.execute("SELECT * FROM user_totp").fetchone()
        old_session = db.execute("SELECT * FROM auth_sessions").fetchall()
    with pytest.raises(RuntimeError, match="TOTP"):
        create_app({"TESTING": True, "DATABASE": database, "TOTP_ENCRYPTION_KEY": secrets.token_bytes(32)})
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT * FROM users").fetchone() == old_user
        assert db.execute("SELECT * FROM user_totp").fetchone() == old_credential
        assert db.execute("SELECT * FROM auth_sessions").fetchall() == old_session


def test_inline_key_is_only_allowed_in_tests(tmp_path):
    app = Flask(__name__)
    app.config.update(DATABASE=str(tmp_path / "auth.sqlite3"), TOTP_ENCRYPTION_KEY=secrets.token_bytes(32))
    with pytest.raises(RuntimeError, match="isolated tests"):
        init_app(app)
    app.testing = True
    init_app(app)
    assert "totp_cipher" in app.extensions


def test_key_creation_is_exclusive_external_and_never_prints_material(tmp_path, capsys):
    path = tmp_path / "generated" / "totp.key"
    assert create_key_file(path) == path.resolve()
    material = path.read_bytes()
    assert len(material) == 32
    with pytest.raises(FileExistsError):
        create_key_file(path)
    assert path.read_bytes() == material
    captured = capsys.readouterr()
    assert not captured.out and not captured.err
    if os.name != "nt":
        assert path.stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(os.name == "nt", reason="POSIX mode check does not apply to Windows ACLs")
def test_world_readable_key_is_refused(tmp_path):
    path = tmp_path / "insecure.key"
    path.write_bytes(secrets.token_bytes(32))
    path.chmod(0o644)
    app = Flask(__name__)
    app.config.update(DATABASE=str(tmp_path / "database" / "auth.sqlite3"), TOTP_KEY_FILE=str(path))
    with pytest.raises(RuntimeError, match="mode 600"):
        init_app(app)
