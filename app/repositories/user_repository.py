from __future__ import annotations

from ..db.connection import Database
from ..domain.enums import Role, UserStatus
from ..domain.models import User
from . import as_value

_COLS = "id, name, surname, email, role, status, created_at"


class UserRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(
        self,
        name: str,
        surname: str,
        email: str,
        password_hash: str,
        role: Role = Role.USER,
        status: UserStatus = UserStatus.OFFLINE,
    ) -> User:
        row = self.db.execute_returning(
            f"""
            INSERT INTO users (name, surname, email, password_hash, role, status)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING {_COLS};
            """,
            (name, surname, email, password_hash, as_value(role), as_value(status)),
        )
        return User.from_row(row)

    def get_by_id(self, user_id: int) -> User | None:
        return User.from_row(
            self.db.fetchone(f"SELECT {_COLS} FROM users WHERE id = %s;", (user_id,))
        )

    def get_by_email(self, email: str) -> User | None:
        """Includes the password hash — used only for authentication."""
        return User.from_row(
            self.db.fetchone(
                f"SELECT {_COLS}, password_hash FROM users WHERE lower(email) = lower(%s);",
                (email,),
            )
        )

    def list_all(self) -> list[User]:
        rows = self.db.fetchall(f"SELECT {_COLS} FROM users ORDER BY surname, name;")
        return [User.from_row(r) for r in rows]

    def search(self, query: str, exclude_id: int | None = None, limit: int = 25) -> list[User]:
        like = f"%{query}%"
        rows = self.db.fetchall(
            f"""
            SELECT {_COLS} FROM users
            WHERE (name ILIKE %s OR surname ILIKE %s OR email ILIKE %s)
              AND (%s::int IS NULL OR id <> %s)
            ORDER BY surname, name
            LIMIT %s;
            """,
            (like, like, like, exclude_id, exclude_id, limit),
        )
        return [User.from_row(r) for r in rows]

    def list_statuses(self) -> dict[int, UserStatus]:
        """Cheap presence snapshot: every user's id mapped to their status."""
        rows = self.db.fetchall("SELECT id, status FROM users;")
        return {r["id"]: UserStatus(r["status"]) for r in rows}

    def email_exists(self, email: str, exclude_id: int | None = None) -> bool:
        row = self.db.fetchone(
            """
            SELECT 1 FROM users
            WHERE lower(email) = lower(%s) AND (%s::int IS NULL OR id <> %s)
            LIMIT 1;
            """,
            (email, exclude_id, exclude_id),
        )
        return row is not None

    def update_profile(self, user_id: int, name: str, surname: str) -> User:
        return User.from_row(
            self.db.execute_returning(
                f"UPDATE users SET name = %s, surname = %s WHERE id = %s RETURNING {_COLS};",
                (name, surname, user_id),
            )
        )

    def update_email(self, user_id: int, email: str) -> User:
        return User.from_row(
            self.db.execute_returning(
                f"UPDATE users SET email = %s WHERE id = %s RETURNING {_COLS};",
                (email, user_id),
            )
        )

    def update_status(self, user_id: int, status: UserStatus) -> None:
        self.db.execute(
            "UPDATE users SET status = %s WHERE id = %s;", (as_value(status), user_id)
        )

    def update_role(self, user_id: int, role: Role) -> None:
        self.db.execute(
            "UPDATE users SET role = %s WHERE id = %s;", (as_value(role), user_id)
        )

    def update_password(self, user_id: int, password_hash: str) -> None:
        self.db.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s;", (password_hash, user_id)
        )

    def delete(self, user_id: int) -> None:
        self.db.execute("DELETE FROM users WHERE id = %s;", (user_id,))

    def count_admins(self) -> int:
        row = self.db.fetchone("SELECT COUNT(*) AS n FROM users WHERE role = 'admin';")
        return int(row["n"]) if row else 0
