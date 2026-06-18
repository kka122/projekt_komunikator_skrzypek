from __future__ import annotations

from ..db.connection import Database


class ReadStateRepository:
    """Tracks, per user, the last time a channel / direct chat was read, and
    derives unread counts for the sidebar badges."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def mark_channel_read(self, user_id: int, channel_id: int) -> None:
        self.db.execute(
            """
            INSERT INTO read_states (user_id, channel_id, last_read_at)
            VALUES (%s, %s, now())
            ON CONFLICT (user_id, channel_id) WHERE channel_id IS NOT NULL
            DO UPDATE SET last_read_at = now();
            """,
            (user_id, channel_id),
        )

    def mark_dm_read(self, user_id: int, dm_id: int) -> None:
        self.db.execute(
            """
            INSERT INTO read_states (user_id, direct_chat_id, last_read_at)
            VALUES (%s, %s, now())
            ON CONFLICT (user_id, direct_chat_id) WHERE direct_chat_id IS NOT NULL
            DO UPDATE SET last_read_at = now();
            """,
            (user_id, dm_id),
        )

    def channel_unreads(self, user_id: int, workspace_id: int) -> dict[int, int]:
        rows = self.db.fetchall(
            """
            SELECT c.id AS channel_id, COUNT(m.id) AS unread
            FROM channels c
            LEFT JOIN read_states r ON r.channel_id = c.id AND r.user_id = %s
            LEFT JOIN messages m ON m.channel_id = c.id
                 AND m.is_deleted = FALSE
                 AND m.author_id <> %s
                 AND (r.last_read_at IS NULL OR m.created_at > r.last_read_at)
            WHERE c.workspace_id = %s
            GROUP BY c.id;
            """,
            (user_id, user_id, workspace_id),
        )
        return {r["channel_id"]: int(r["unread"]) for r in rows}

    def dm_unreads(self, user_id: int, workspace_id: int) -> dict[int, int]:
        rows = self.db.fetchall(
            """
            SELECT d.id AS dm_id, COUNT(m.id) AS unread
            FROM direct_chats d
            LEFT JOIN read_states r ON r.direct_chat_id = d.id AND r.user_id = %s
            LEFT JOIN messages m ON m.direct_chat_id = d.id
                 AND m.is_deleted = FALSE
                 AND m.author_id <> %s
                 AND (r.last_read_at IS NULL OR m.created_at > r.last_read_at)
            WHERE d.workspace_id = %s AND (d.user_a_id = %s OR d.user_b_id = %s)
            GROUP BY d.id;
            """,
            (user_id, user_id, workspace_id, user_id, user_id),
        )
        return {r["dm_id"]: int(r["unread"]) for r in rows}
