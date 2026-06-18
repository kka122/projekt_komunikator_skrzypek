"""Application settings.

`get_settings()` implements the **Singleton** pattern: the first call builds the
`Settings` object (reading, in order: real environment variables, a local `.env`
file, and finally the per-user config file) and every later call returns that same
instance.

The per-user config file lets a distributed single-file executable persist the
database connection string the user types into the first-run dialog, without
needing a `.env` next to the binary.
"""
from __future__ import annotations

import os
import sys
from configparser import ConfigParser
from dataclasses import dataclass
from pathlib import Path

try:  # python-dotenv is optional at runtime (always present via requirements).
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None


def app_base_dir() -> Path:
    """Directory to look next to for a `.env` file.

    For a PyInstaller one-file build this is the folder holding the executable;
    in development it is the project root.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def user_config_path() -> Path:
    """Per-user config file (e.g. ~/.config/komunikator/config.ini)."""
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "komunikator" / "config.ini"


def _read_user_config() -> dict[str, str]:
    path = user_config_path()
    if not path.exists():
        return {}
    parser = ConfigParser()
    parser.read(path, encoding="utf-8")
    if parser.has_section("database"):
        return dict(parser.items("database"))
    return {}


@dataclass
class Settings:
    database_url: str = ""
    poll_interval: float = 2.5
    max_attachment_mb: int = 5
    default_admin_email: str = "admin@komunikator.local"
    default_admin_password: str = "ChangeMe123!"

    @property
    def max_attachment_bytes(self) -> int:
        return self.max_attachment_mb * 1024 * 1024

    @property
    def has_database_url(self) -> bool:
        return bool(self.database_url and self.database_url.strip())

    @classmethod
    def from_environment(cls) -> "Settings":
        if load_dotenv is not None:
            # Load `.env` from the project root / next to the executable, then CWD.
            load_dotenv(app_base_dir() / ".env")
            load_dotenv(Path.cwd() / ".env")

        user_cfg = _read_user_config()

        def pick(env_key: str, cfg_key: str, default: str) -> str:
            return os.environ.get(env_key) or user_cfg.get(cfg_key) or default

        def pick_float(env_key: str, default: float) -> float:
            try:
                return float(os.environ.get(env_key, default))
            except (TypeError, ValueError):
                return default

        def pick_int(env_key: str, default: int) -> int:
            try:
                return int(os.environ.get(env_key, default))
            except (TypeError, ValueError):
                return default

        return cls(
            database_url=pick("DATABASE_URL", "url", ""),
            poll_interval=pick_float("APP_POLL_INTERVAL", 2.5),
            max_attachment_mb=pick_int("MAX_ATTACHMENT_MB", 5),
            default_admin_email=os.environ.get("DEFAULT_ADMIN_EMAIL", "admin@komunikator.local"),
            default_admin_password=os.environ.get("DEFAULT_ADMIN_PASSWORD", "ChangeMe123!"),
        )


def save_database_url(url: str) -> None:
    """Persist the connection string to the per-user config file."""
    path = user_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    parser = ConfigParser()
    if path.exists():
        parser.read(path, encoding="utf-8")
    if not parser.has_section("database"):
        parser.add_section("database")
    parser.set("database", "url", url)
    with path.open("w", encoding="utf-8") as fh:
        parser.write(fh)
    if _SETTINGS is not None:
        _SETTINGS.database_url = url


_SETTINGS: Settings | None = None


def get_settings(reload: bool = False) -> Settings:
    """Return the process-wide Settings singleton."""
    global _SETTINGS
    if _SETTINGS is None or reload:
        _SETTINGS = Settings.from_environment()
    return _SETTINGS
