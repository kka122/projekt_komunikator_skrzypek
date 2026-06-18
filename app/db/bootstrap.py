from __future__ import annotations

import sys
from pathlib import Path

from ..config import Settings
from ..security.passwords import hash_password
from .connection import Database


def _resource_path(relative: str) -> Path:
    frozen_base = getattr(sys, "_MEIPASS", None)
    if frozen_base:
        return Path(frozen_base) / relative
    return Path(__file__).resolve().parents[2] / relative


def load_schema_sql() -> str:
    return _resource_path("app/db/schema.sql").read_text(encoding="utf-8")


def init_schema(db: Database) -> None:
    db.execute_script(load_schema_sql())


def seed_admin(db: Database, settings: Settings) -> None:
    row = db.fetchone("SELECT COUNT(*) AS n FROM users WHERE role = 'admin';")
    if row and row["n"] > 0:
        return
    db.execute(
        """
        INSERT INTO users (name, surname, email, password_hash, role, status)
        VALUES (%s, %s, %s, %s, 'admin', 'offline')
        ON CONFLICT (email) DO NOTHING;
        """,
        (
            "System",
            "Administrator",
            settings.default_admin_email,
            hash_password(settings.default_admin_password),
        ),
    )


def bootstrap(db: Database, settings: Settings) -> None:
    init_schema(db)
    seed_admin(db, settings)
