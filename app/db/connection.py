from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Any, Iterator, Sequence

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

Params = Sequence[Any]


class Database:
    _instance: "Database | None" = None
    _lock = threading.Lock()

    def __init__(self, dsn: str, minconn: int = 1, maxconn: int = 8) -> None:
        self._dsn = dsn
        self._pool = ThreadedConnectionPool(
            minconn,
            maxconn,
            dsn=dsn,
            cursor_factory=RealDictCursor,
            # Keepalives stop idle connections from being dropped while a Neon
            # endpoint is awake; a fresh getconn will transparently reconnect
            # after a cold-start suspend.
            keepalives=1,
            keepalives_idle=30,
            connect_timeout=15,
        )

    @classmethod
    def initialize(cls, dsn: str, minconn: int = 1, maxconn: int = 8) -> "Database":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(dsn, minconn, maxconn)
        return cls._instance

    @classmethod
    def instance(cls) -> "Database":
        if cls._instance is None:
            raise RuntimeError("Database.initialize(dsn) must be called first.")
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            if cls._instance is not None:
                cls._instance.close()
                cls._instance = None

    @contextmanager
    def connection(self) -> Iterator[Any]:
        conn = self._pool.getconn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._pool.putconn(conn)

    @contextmanager
    def cursor(self) -> Iterator[Any]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                yield cur

    def fetchone(self, sql: str, params: Params = ()) -> dict | None:
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def fetchall(self, sql: str, params: Params = ()) -> list[dict]:
        with self.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    def execute(self, sql: str, params: Params = ()) -> None:
        with self.cursor() as cur:
            cur.execute(sql, params)

    def execute_returning(self, sql: str, params: Params = ()) -> dict:
        with self.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone()
            assert row is not None, "RETURNING query produced no row"
            return row

    def execute_script(self, sql: str) -> None:
        with self.cursor() as cur:
            cur.execute(sql)

    def ping(self) -> None:
        with self.cursor() as cur:
            cur.execute("SELECT 1;")
            cur.fetchone()

    def close(self) -> None:
        if self._pool is not None:
            self._pool.closeall()


def try_connect(dsn: str) -> tuple[bool, str]:
    try:
        conn = psycopg2.connect(dsn, connect_timeout=15)
        conn.close()
        return True, ""
    except Exception as exc:
        return False, str(exc)
