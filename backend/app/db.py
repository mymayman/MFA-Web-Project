"""Request-scoped SQLite connections and additive, versioned schema setup."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

import click
from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=10, isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@contextmanager
def transaction():
    db = get_db()
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise


def init_db():
    db = get_db()
    # Acquire the write lock before inspecting the version so concurrent starts
    # cannot partially apply a migration. Existing data is never reset.
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with transaction():
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > 3:
            raise RuntimeError("Database schema is newer than this application; no changes applied.")
        if version == 0:
            existing = db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall()
            if existing:
                raise RuntimeError("Unversioned database contains tables; review a migration before proceeding. No changes applied.")
            _execute_schema(db, schema)
            db.execute("PRAGMA user_version = 3")
            return
        if version == 1:
            db.execute("ALTER TABLE users ADD COLUMN phone TEXT")
            db.execute("CREATE UNIQUE INDEX users_phone_unique ON users(phone)")
            version = 2
        if version == 2:
            db.execute("ALTER TABLE users ADD COLUMN auth_version INTEGER NOT NULL DEFAULT 0 CHECK (auth_version >= 0)")
            db.execute("ALTER TABLE auth_sessions ADD COLUMN auth_version INTEGER NOT NULL DEFAULT 0 CHECK (auth_version >= 0)")
            db.execute("ALTER TABLE auth_sessions ADD COLUMN mfa_verified_at INTEGER")
            _execute_schema(db, schema)
            db.execute("PRAGMA user_version = 3")


def _execute_schema(db, schema):
    # Do not use executescript: it can implicitly commit a pending transaction.
    for statement in schema.split(";"):
        if statement.strip():
            db.execute(statement)


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)

    @app.cli.command("init-db")
    def init_db_command():
        """Apply pending schema setup; never drop existing records."""
        init_db()
        click.echo("Authentication schema is up to date (version 3).")

    @app.cli.command("prune-auth")
    def prune_auth_command():
        """Remove expired sessions and old rate-limit metadata."""
        from .auth import now
        timestamp = now()
        window = max(app.config["AUTH_RATE_WINDOW"], app.config["CSRF_RATE_WINDOW"],
                     app.config.get("MFA_RATE_WINDOW", app.config["AUTH_RATE_WINDOW"]))
        with transaction() as db:
            db.execute("DELETE FROM auth_sessions WHERE expires_at <= ? OR last_seen_at <= ?",
                       (timestamp, timestamp - app.config["SESSION_IDLE_SECONDS"]))
            db.execute("DELETE FROM rate_limits WHERE window_start <= ?", (timestamp - window,))
            db.execute("DELETE FROM totp_enrollments WHERE expires_at <= ?", (timestamp,))
            db.execute("DELETE FROM mfa_challenges WHERE expires_at <= ?", (timestamp,))
        click.echo("Expired authentication metadata removed.")
