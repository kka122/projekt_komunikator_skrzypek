"""Domain exceptions.

Services raise these; the UI maps them to friendly message boxes. Keeping a small
hierarchy lets the UI distinguish "your input was wrong" from "you are not allowed".
"""
from __future__ import annotations


class AppError(Exception):
    """Base class for all expected, user-facing errors."""


class ValidationError(AppError):
    """Input failed a business rule (empty field, bad email, too large, ...)."""


class AuthError(AppError):
    """Authentication failed (bad credentials)."""


class NotFoundError(AppError):
    """A requested entity does not exist."""


class PermissionDenied(AppError):
    """The current user is not allowed to perform the action."""


class ConflictError(AppError):
    """The action conflicts with existing state (e.g. duplicate email)."""
