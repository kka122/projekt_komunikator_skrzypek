from __future__ import annotations

from ..db.connection import Database
from ..domain.models import Channel

_COLS = "id, workspace_id, name, created_by_id, created_at"


class ChannelRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, workspace_id: int, name: str, created_by_id: int) -> Channel:
        return Channel.from_row(
            self.db.execute_returning(
                f"""
                INSERT INTO channels (workspace_id, name, created_by_id)
                VALUES (%s, %s, %s) RETURNING {_COLS};
                """,
                (workspace_id, name, created_by_id),
            )
        )

    def get_by_id(self, channel_id: int) -> Channel | None:
        return Channel.from_row(
            self.db.fetchone(f"SELECT {_COLS} FROM channels WHERE id = %s;", (channel_id,))
        )

    def list_for_workspace(self, workspace_id: int) -> list[Channel]:
        rows = self.db.fetchall(
            f"SELECT {_COLS} FROM channels WHERE workspace_id = %s ORDER BY name;",
            (workspace_id,),
        )
        return [Channel.from_row(r) for r in rows]

    def name_exists(self, workspace_id: int, name: str) -> bool:
        row = self.db.fetchone(
            "SELECT 1 FROM channels WHERE workspace_id = %s AND lower(name) = lower(%s);",
            (workspace_id, name),
        )
        return row is not None

    def rename(self, channel_id: int, name: str) -> None:
        self.db.execute("UPDATE channels SET name = %s WHERE id = %s;", (name, channel_id))

    def delete(self, channel_id: int) -> None:
        self.db.execute("DELETE FROM channels WHERE id = %s;", (channel_id,))
