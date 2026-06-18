from __future__ import annotations

from ..db.connection import Database
from ..domain.models import Attachment, Message

# Author fields are joined in so the UI can render a name/avatar without an extra
# round-trip per message.
_SELECT = """
    SELECT m.id, m.channel_id, m.direct_chat_id, m.author_id, m.body,
           m.is_edited, m.is_deleted, m.created_at, m.edited_at,
           u.name AS author_name, u.surname AS author_surname, u.status AS author_status
    FROM messages m
    JOIN users u ON u.id = m.author_id
"""


class MessageRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ---- writes -------------------------------------------------------------
    def create(
        self,
        author_id: int,
        body: str,
        channel_id: int | None = None,
        direct_chat_id: int | None = None,
    ) -> Message:
        row = self.db.execute_returning(
            """
            INSERT INTO messages (channel_id, direct_chat_id, author_id, body)
            VALUES (%s, %s, %s, %s) RETURNING id;
            """,
            (channel_id, direct_chat_id, author_id, body),
        )
        return self.get_by_id(row["id"])

    def edit(self, message_id: int, body: str) -> Message | None:
        self.db.execute(
            "UPDATE messages SET body = %s, is_edited = TRUE, edited_at = now() WHERE id = %s;",
            (body, message_id),
        )
        return self.get_by_id(message_id)

    def soft_delete(self, message_id: int) -> None:
        # Blank the body so deleted content cannot be read back from the DB.
        # Stamp edited_at so other instances detect the change (same cursor as edits).
        self.db.execute(
            "UPDATE messages SET is_deleted = TRUE, body = '', edited_at = now() WHERE id = %s;",
            (message_id,),
        )

    # ---- reads --------------------------------------------------------------
    def get_by_id(self, message_id: int) -> Message | None:
        row = self.db.fetchone(_SELECT + " WHERE m.id = %s;", (message_id,))
        message = Message.from_row(row)
        if message is not None:
            self._load_attachments([message])
        return message

    def list_for_channel(self, channel_id: int, limit: int = 200) -> list[Message]:
        rows = self.db.fetchall(
            _SELECT + " WHERE m.channel_id = %s ORDER BY m.id DESC LIMIT %s;",
            (channel_id, limit),
        )
        return self._finish(rows, reverse=True)

    def list_for_dm(self, dm_id: int, limit: int = 200) -> list[Message]:
        rows = self.db.fetchall(
            _SELECT + " WHERE m.direct_chat_id = %s ORDER BY m.id DESC LIMIT %s;",
            (dm_id, limit),
        )
        return self._finish(rows, reverse=True)

    def list_new_for_channel(self, channel_id: int, after_id: int) -> list[Message]:
        rows = self.db.fetchall(
            _SELECT + " WHERE m.channel_id = %s AND m.id > %s ORDER BY m.id ASC;",
            (channel_id, after_id),
        )
        return self._finish(rows, reverse=False)

    def list_new_for_dm(self, dm_id: int, after_id: int) -> list[Message]:
        rows = self.db.fetchall(
            _SELECT + " WHERE m.direct_chat_id = %s AND m.id > %s ORDER BY m.id ASC;",
            (dm_id, after_id),
        )
        return self._finish(rows, reverse=False)

    def list_modified_for_channel(self, channel_id: int, after) -> list[Message]:
        """Messages whose ``edited_at`` is newer than ``after`` (edited or deleted
        since the conversation was opened). ``after=None`` means 'any edit so far'."""
        if after is None:
            rows = self.db.fetchall(
                _SELECT + " WHERE m.channel_id = %s AND m.edited_at IS NOT NULL ORDER BY m.edited_at ASC;",
                (channel_id,),
            )
        else:
            rows = self.db.fetchall(
                _SELECT + " WHERE m.channel_id = %s AND m.edited_at > %s ORDER BY m.edited_at ASC;",
                (channel_id, after),
            )
        return self._finish(rows, reverse=False)

    def list_modified_for_dm(self, dm_id: int, after) -> list[Message]:
        if after is None:
            rows = self.db.fetchall(
                _SELECT + " WHERE m.direct_chat_id = %s AND m.edited_at IS NOT NULL ORDER BY m.edited_at ASC;",
                (dm_id,),
            )
        else:
            rows = self.db.fetchall(
                _SELECT + " WHERE m.direct_chat_id = %s AND m.edited_at > %s ORDER BY m.edited_at ASC;",
                (dm_id, after),
            )
        return self._finish(rows, reverse=False)

    def max_id_for_channel(self, channel_id: int) -> int:
        row = self.db.fetchone(
            "SELECT COALESCE(MAX(id), 0) AS m FROM messages WHERE channel_id = %s;", (channel_id,)
        )
        return int(row["m"]) if row else 0

    def max_id_for_dm(self, dm_id: int) -> int:
        row = self.db.fetchone(
            "SELECT COALESCE(MAX(id), 0) AS m FROM messages WHERE direct_chat_id = %s;", (dm_id,)
        )
        return int(row["m"]) if row else 0

    # ---- helpers ------------------------------------------------------------
    def _finish(self, rows: list[dict], reverse: bool) -> list[Message]:
        messages = [Message.from_row(r) for r in rows]
        if reverse:
            messages.reverse()  # DESC fetch -> chronological order for display
        self._load_attachments(messages)
        return messages

    def _load_attachments(self, messages: list[Message]) -> None:
        ids = [m.id for m in messages]
        if not ids:
            return
        rows = self.db.fetchall(
            """
            SELECT id, message_id, file_name, mime_type, file_size, created_at
            FROM attachments WHERE message_id = ANY(%s) ORDER BY id;
            """,
            (ids,),
        )
        by_message: dict[int, list[Attachment]] = {}
        for row in rows:
            by_message.setdefault(row["message_id"], []).append(Attachment.from_row(row))
        for message in messages:
            message.attachments = by_message.get(message.id, [])
