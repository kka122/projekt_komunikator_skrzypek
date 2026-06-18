from unittest.mock import MagicMock

import pytest

from app.domain.errors import PermissionDenied
from app.services.workspace_service import WorkspaceService
from tests.factories import make_workspace


def test_create_workspace_adds_creator_as_member(user):
    repo = MagicMock()
    repo.create.return_value = make_workspace(id=3, created_by_id=user.id)
    WorkspaceService(repo, MagicMock()).create_workspace(user, "Acme")
    repo.add_member.assert_called_once_with(3, user.id)


def test_non_owner_cannot_rename(user):
    repo = MagicMock()
    repo.get_by_id.return_value = make_workspace(id=3, created_by_id=999)
    with pytest.raises(PermissionDenied):
        WorkspaceService(repo, MagicMock()).rename_workspace(user, 3, "New")


def test_owner_can_rename(user):
    repo = MagicMock()
    repo.get_by_id.return_value = make_workspace(id=3, created_by_id=user.id)
    WorkspaceService(repo, MagicMock()).rename_workspace(user, 3, "New")
    repo.rename.assert_called_once()


def test_admin_can_manage_any_workspace(admin):
    repo = MagicMock()
    repo.get_by_id.return_value = make_workspace(id=3, created_by_id=999)
    WorkspaceService(repo, MagicMock()).rename_workspace(admin, 3, "New")
    repo.rename.assert_called_once()
