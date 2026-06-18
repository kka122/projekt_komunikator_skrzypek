from __future__ import annotations

from ..domain.errors import NotFoundError, PermissionDenied, ValidationError
from ..domain.models import User, Workspace
from ..repositories.user_repository import UserRepository
from ..repositories.workspace_repository import WorkspaceRepository
from . import require_text


class WorkspaceService:
    """Workspaces are multi-tenant. There are no per-workspace roles: the
    *creator* manages their own workspace, and a global Administrator may manage
    any workspace."""

    def __init__(self, workspaces: WorkspaceRepository, users: UserRepository) -> None:
        self.workspaces = workspaces
        self.users = users

    def _get_or_404(self, workspace_id: int) -> Workspace:
        workspace = self.workspaces.get_by_id(workspace_id)
        if workspace is None:
            raise NotFoundError("Workspace not found.")
        return workspace

    def _require_member(self, actor: User, workspace_id: int) -> None:
        if not self.workspaces.is_member(workspace_id, actor.id):
            raise PermissionDenied("You are not a member of this workspace.")

    def _require_manage(self, actor: User, workspace: Workspace) -> None:
        if actor.is_admin or workspace.created_by_id == actor.id:
            return
        raise PermissionDenied("Only the workspace owner or an Administrator can do this.")

    # ---- queries ------------------------------------------------------------
    def list_my_workspaces(self, actor: User) -> list[Workspace]:
        return self.workspaces.list_for_user(actor.id)

    def list_members(self, actor: User, workspace_id: int) -> list[User]:
        self._require_member(actor, workspace_id)
        return self.workspaces.list_members(workspace_id)

    def can_manage(self, actor: User, workspace: Workspace) -> bool:
        return actor.is_admin or workspace.created_by_id == actor.id

    # ---- commands -----------------------------------------------------------
    def create_workspace(self, actor: User, name: str) -> Workspace:
        name = require_text(name, "Workspace name", 120)
        workspace = self.workspaces.create(name, actor.id)
        self.workspaces.add_member(workspace.id, actor.id)
        return workspace

    def rename_workspace(self, actor: User, workspace_id: int, name: str) -> None:
        workspace = self._get_or_404(workspace_id)
        self._require_manage(actor, workspace)
        self.workspaces.rename(workspace_id, require_text(name, "Workspace name", 120))

    def delete_workspace(self, actor: User, workspace_id: int) -> None:
        workspace = self._get_or_404(workspace_id)
        self._require_manage(actor, workspace)
        self.workspaces.delete(workspace_id)

    def add_member(self, actor: User, workspace_id: int, user_id: int) -> None:
        workspace = self._get_or_404(workspace_id)
        self._require_manage(actor, workspace)
        if self.users.get_by_id(user_id) is None:
            raise NotFoundError("User not found.")
        self.workspaces.add_member(workspace_id, user_id)

    def remove_member(self, actor: User, workspace_id: int, user_id: int) -> None:
        workspace = self._get_or_404(workspace_id)
        self._require_manage(actor, workspace)
        if user_id == workspace.created_by_id:
            raise ValidationError("The workspace owner cannot be removed.")
        self.workspaces.remove_member(workspace_id, user_id)

    def leave_workspace(self, actor: User, workspace_id: int) -> None:
        workspace = self._get_or_404(workspace_id)
        if workspace.created_by_id == actor.id:
            raise ValidationError("The owner cannot leave; delete the workspace instead.")
        self.workspaces.remove_member(workspace_id, actor.id)
