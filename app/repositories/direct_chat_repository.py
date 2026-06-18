from __future__ import annotations

from ..db.connection import Database
from ..domain.models import DirectChat

_COLS = "id, workspace_id, user_a_id, user_b_id, created_at"


class DirectChatRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def _ordered(user1_id: int, user2_id: int) -> tuple[int, int]:
        """Normalize the pair so (a, b) is unique regardless of who started it."""
        return (user1_id, user2_id) if user1_id < user2_id else (user2_id, user1_id)

    def get_or_create(self, workspace_id: int, user1_id: int, user2_id: int) -> DirectChat:
        a, b = self._ordered(user1_id, user2_id)
        existing = self.db.fetchone(
            f"SELECT {_COLS} FROM direct_chats WHERE workspace_id = %s AND user_a_id = %s AND user_b_id = %s;",
            (workspace_id, a, b),
        )
        if existing is not None:
            return DirectChat.from_row(existing)
        return DirectChat.from_row(
            self.db.execute_returning(
                f"""
                INSERT INTO direct_chats (workspace_id, user_a_id, user_b_id)
                VALUES (%s, %s, %s) RETURNING {_COLS};
                """,
                (workspace_id, a, b),
            )
        )

    def get_by_id(self, dm_id: int) -> DirectChat | None:
        return DirectChat.from_row(
            self.db.fetchone(f"SELECT {_COLS} FROM direct_chats WHERE id = %s;", (dm_id,))
        )

    def delete(self, dm_id: int) -> None:
        # messages and read_states cascade via ON DELETE CASCADE.
        self.db.execute("DELETE FROM direct_chats WHERE id = %s;", (dm_id,))

    def list_for_user(self, workspace_id: int, user_id: int) -> list[DirectChat]:
        rows = self.db.fetchall(
            """
            SELECT d.id, d.workspace_id, d.user_a_id, d.user_b_id, d.created_at,
                   o.id AS other_id, o.name AS other_name, o.surname AS other_surname,
                   o.email AS other_email, o.status AS other_status
            FROM direct_chats d
            JOIN users o
              ON o.id = CASE WHEN d.user_a_id = %s THEN d.user_b_id ELSE d.user_a_id END
            WHERE d.workspace_id = %s AND (d.user_a_id = %s OR d.user_b_id = %s)
            ORDER BY o.surname, o.name;
            """,
            (user_id, workspace_id, user_id, user_id),
        )
        return [DirectChat.from_row(r) for r in rows]
