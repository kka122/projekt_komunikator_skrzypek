"""Komunikator — Slack-like business team communicator (desktop edition).

Layered architecture:

    ui          -> PySide6 views (presentation)
    services    -> use-case / business logic (facade over repositories)
    repositories-> data access (parameterized SQL, Repository pattern)
    db          -> connection pool (Singleton) + schema bootstrap
    domain      -> entities, enums, errors (no I/O)
    realtime    -> background polling thread + event bus (Observer pattern)
    security    -> password hashing
"""

__version__ = "1.0.0"
