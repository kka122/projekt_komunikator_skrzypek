"""Password hashing with bcrypt.

Plaintext passwords are never stored. We keep only the bcrypt hash (which embeds
its own random salt). `verify` is constant-time via bcrypt's own comparison.
"""
from __future__ import annotations

import bcrypt

# bcrypt truncates input at 72 bytes; reject anything longer so a user is never
# silently authenticated by only the first 72 bytes of a long password.
_MAX_BYTES = 72


def hash_password(plaintext: str) -> str:
    if not plaintext:
        raise ValueError("Password must not be empty.")
    raw = plaintext.encode("utf-8")
    if len(raw) > _MAX_BYTES:
        raise ValueError("Password is too long (max 72 bytes).")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("utf-8")


def verify_password(plaintext: str, hashed: str | None) -> bool:
    if not plaintext or not hashed:
        return False
    raw = plaintext.encode("utf-8")
    if len(raw) > _MAX_BYTES:
        return False
    try:
        return bcrypt.checkpw(raw, hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False
