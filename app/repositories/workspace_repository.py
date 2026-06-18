from __future__ import annotations

from ..db.connection import Database
from ..domain.models import User, Workspace

_COLS = "id, name, created_by_id, created_at"


class WorkspaceRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, name: str, created_by_id: int) -> Workspace:
        return Workspace.from_row(
            self.db.execute_returning(
                f"INSERT INTO workspaces (name, created_by_id) VALUES (%s, %s) RETURNING {_COLS};",
                (name, created_by_id),
            )
        )

    def get_by_id(self, workspace_id: int) -> Workspace | None:
        return Workspace.from_row(
            self.db.fetchone(f"SELECT {_COLS} FROM workspaces WHERE id = %s;", (workspace_id,))
        )

    def list_for_user(self, user_id: int) -> list[Workspace]:
        rows = self.db.fetchall(
            f"""
            SELECT w.id, w.name, w.created_by_id, w.created_at
            FROM workspaces w
            JOIN workspace_members wm ON wm.workspace_id = w.id
            WHERE wm.user_id = %s
            ORDER BY w.name;
            """,
            (user_id,),
        )
        return [Workspace.from_row(r) for r in rows]

    def rename(self, workspace_id: int, name: str) -> None:
        self.db.execute("UPDATE workspaces SET name = %s WHERE id = %s;", (name, workspace_id))

    def delete(self, workspace_id: int) -> None:
        self.db.execute("DELETE FROM workspaces WHERE id = %s;", (workspace_id,))

    # ---- membership ---------------------------------------------------------
    def add_member(self, workspace_id: int, user_id: int) -> None:
        self.db.execute(
            """
            INSERT INTO workspace_members (workspace_id, user_id)
            VALUES (%s, %s) ON CONFLICT DO NOTHING;
            """,
            (workspace_id, user_id),
        )

    def remove_member(self, workspace_id: int, user_id: int) -> None:
        self.db.execute(
            "DELETE FROM workspace_members WHERE workspace_id = %s AND user_id = %s;",
            (workspace_id, user_id),
        )

    def is_member(self, workspace_id: int, user_id: int) -> bool:
        row = self.db.fetchone(
            "SELECT 1 FROM workspace_members WHERE workspace_id = %s AND user_id = %s;",
            (workspace_id, user_id),
        )
        return row is not None

    def list_members(self, workspace_id: int) -> list[User]:
        rows = self.db.fetchall(
            """
            SELECT u.id, u.name, u.surname, u.email, u.role, u.status, u.created_at
            FROM users u
            JOIN workspace_members wm ON wm.user_id = u.id
            WHERE wm.workspace_id = %s
            ORDER BY u.surname, u.name;
            """,
            (workspace_id,),
        )
        return [User.from_row(r) for r in rows]
