"""Service layer — use-case logic, a Facade over the repositories.

Shared input-validation helpers live here so every service enforces the same
rules (non-empty text, sane lengths, valid email, minimum password strength).
"""
from __future__ import annotations

import re

from ..domain.errors import ValidationError

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LEN = 6


def clean(value: str | None) -> str:
    return (value or "").strip()


def require_text(value: str | None, field: str, max_len: int = 255) -> str:
    text = clean(value)
    if not text:
        raise ValidationError(f"{field} must not be empty.")
    if len(text) > max_len:
        raise ValidationError(f"{field} is too long (max {max_len} characters).")
    return text


def validate_email(email: str | None) -> str:
    text = clean(email)
    if not _EMAIL_RE.match(text):
        raise ValidationError("Please enter a valid e-mail address.")
    return text.lower()


def validate_password(password: str | None) -> str:
    text = password or ""
    if len(text) < MIN_PASSWORD_LEN:
        raise ValidationError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    if len(text.encode("utf-8")) > 72:
        raise ValidationError("Password is too long (max 72 bytes).")
    return text
