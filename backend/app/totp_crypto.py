"""Authenticated encryption for TOTP credentials, with an external key file.

The module CLI creates a key once. It never starts Flask or prints key material.
"""
import argparse
import csv
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import current_app


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ENVELOPE_VERSION = b"\x01"
SECRET_PATTERN = re.compile(r"[A-Z2-7]{32}", re.ASCII)


class SecretError(RuntimeError):
    """A sanitized credential encryption error, safe to handle without details."""


def _external_path(value):
    if not value:
        raise RuntimeError("Configure MPAY_TOTP_KEY_FILE with an external 32-byte key file.")
    path = Path(value).expanduser().resolve()
    if path == REPOSITORY_ROOT or REPOSITORY_ROOT in path.parents:
        raise RuntimeError("The TOTP key must be outside the repository and database directory.")
    return path


def init_app(app):
    """Validate key configuration before database initialization or migration."""
    testing_key = app.config.get("TOTP_ENCRYPTION_KEY")
    if testing_key is not None:
        if not app.testing:
            raise RuntimeError("Inline TOTP keys are permitted only in isolated tests.")
        key = testing_key
    else:
        path = _external_path(app.config.get("TOTP_KEY_FILE"))
        database = Path(app.config["DATABASE"]).expanduser().resolve()
        if path == database.parent or database.parent in path.parents:
            raise RuntimeError("The TOTP key must be outside the database directory.")
        try:
            if not path.is_file():
                raise OSError
            if os.name != "nt" and stat.S_IMODE(path.stat().st_mode) & 0o077:
                raise RuntimeError("The TOTP key file must be accessible only to its owner (mode 600).")
            key = path.read_bytes()
        except OSError:
            raise RuntimeError("Cannot read the configured TOTP encryption key file.") from None
    if not isinstance(key, bytes) or len(key) != 32:
        raise RuntimeError("The TOTP encryption key must contain exactly 32 raw bytes.")
    app.extensions["totp_cipher"] = AESGCM(key)


def _aad(user_id):
    return b"MPAY:TOTP:1:" + user_id.encode("utf-8")


def encrypt_secret(user_id, secret):
    """Return a versioned nonce/ciphertext/tag envelope bound to the account."""
    if not isinstance(secret, str) or not SECRET_PATTERN.fullmatch(secret):
        raise SecretError("Không thể xử lý cấu hình xác thực.")
    nonce = secrets.token_bytes(12)
    ciphertext = current_app.extensions["totp_cipher"].encrypt(nonce, secret.encode("ascii"), _aad(user_id))
    return ENVELOPE_VERSION + nonce + ciphertext


def decrypt_secret(user_id, ciphertext):
    """Authenticate the envelope before returning a TOTP secret in memory only."""
    try:
        if not isinstance(ciphertext, bytes) or len(ciphertext) != 61 or ciphertext[:1] != ENVELOPE_VERSION:
            raise ValueError
        cleartext = current_app.extensions["totp_cipher"].decrypt(ciphertext[1:13], ciphertext[13:], _aad(user_id))
        secret = cleartext.decode("ascii")
        if not SECRET_PATTERN.fullmatch(secret):
            raise ValueError
        return secret
    except (InvalidTag, ValueError, UnicodeError, TypeError):
        raise SecretError("Không thể đọc cấu hình xác thực. Vui lòng liên hệ quản trị viên.") from None


def create_key_file(value):
    """Create an external key exclusively, granting access before writing bytes."""
    path = _external_path(value)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        if os.name == "nt":
            identity = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"],
                                      check=True, capture_output=True, text=True)
            sid = next(csv.reader([identity.stdout.strip()]))[1]
            if not re.fullmatch(r"S-[0-9-]+", sid):
                raise RuntimeError("Unable to determine the current Windows account SID.")
            # The file is still empty while inherited permissions are removed.
            subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"*{sid}:(F)"],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with os.fdopen(descriptor, "wb") as output:
            descriptor = None
            output.write(secrets.token_bytes(32))
            output.flush()
            os.fsync(output.fileno())
    except Exception:
        if descriptor is not None:
            os.close(descriptor)
        # Only this function's newly created file is removed after a failed create.
        path.unlink(missing_ok=True)
        raise RuntimeError("Unable to create the protected TOTP key file.") from None
    return path


def main():
    parser = argparse.ArgumentParser(description="Create an external M-PAY TOTP key without displaying it.")
    parser.add_argument("--create-key", required=True, metavar="PATH")
    args = parser.parse_args()
    try:
        path = create_key_file(args.create_key)
    except (OSError, RuntimeError):
        parser.exit(1, "Key creation failed. Use a new writable path outside the repository. Existing keys are never overwritten.\n")
    print(f"Protected TOTP key created: {path}")


if __name__ == "__main__":
    main()
