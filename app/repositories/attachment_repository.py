from __future__ import annotations

import psycopg2

from ..db.connection import Database
from ..domain.models import Attachment


class AttachmentRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(
        self, message_id: int, file_name: str, mime_type: str, content: bytes
    ) -> Attachment:
        row = self.db.execute_returning(
            """
            INSERT INTO attachments (message_id, file_name, mime_type, file_size, content)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id, message_id, file_name, mime_type, file_size, created_at;
            """,
            (message_id, file_name, mime_type, len(content), psycopg2.Binary(content)),
        )
        return Attachment.from_row(row)

    def get_content(self, attachment_id: int) -> tuple[str, bytes] | None:
        """Return (file_name, raw_bytes) for saving the file to disk."""
        row = self.db.fetchone(
            "SELECT file_name, content FROM attachments WHERE id = %s;", (attachment_id,)
        )
        if row is None:
            return None
        return row["file_name"], bytes(row["content"])
