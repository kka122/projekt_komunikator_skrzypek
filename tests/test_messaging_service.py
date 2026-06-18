from unittest.mock import MagicMock

import pytest

from app.config import Settings
from app.domain.errors import PermissionDenied, ValidationError
from app.services.messaging_service import MessagingService
from tests.factories import make_channel, make_message


def build(**overrides):
    repos = {
        "messages": MagicMock(),
        "channels": MagicMock(),
        "direct_chats": MagicMock(),
        "workspaces": MagicMock(),
        "read_states": MagicMock(),
        "attachments": MagicMock(),
    }
    repos.update(overrides)
    service = MessagingService(
        repos["messages"],
        repos["channels"],
        repos["direct_chats"],
        repos["workspaces"],
        repos["read_states"],
        repos["attachments"],
        Settings(),
    )
    return service, repos


def test_send_channel_message_ok(user):
    service, repos = build()
    repos["channels"].get_by_id.return_value = make_channel()
    repos["workspaces"].is_member.return_value = True
    message = make_message(id=10, author_id=user.id)
    repos["messages"].create.return_value = message
    repos["messages"].get_by_id.return_value = message

    result = service.send_channel_message(user, 1, "hello")

    assert result.id == 10
    repos["read_states"].mark_channel_read.assert_called_once_with(user.id, 1)


def test_send_empty_message_rejected(user):
    service, repos = build()
    repos["channels"].get_by_id.return_value = make_channel()
    repos["workspaces"].is_member.return_value = True
    with pytest.raises(ValidationError):
        service.send_channel_message(user, 1, "   ")


def test_send_requires_membership(user):
    service, repos = build()
    repos["channels"].get_by_id.return_value = make_channel()
    repos["workspaces"].is_member.return_value = False
    with pytest.raises(PermissionDenied):
        service.send_channel_message(user, 1, "hi")


def test_oversized_attachment_rejected_before_insert(user):
    service, repos = build()
    repos["channels"].get_by_id.return_value = make_channel()
    repos["workspaces"].is_member.return_value = True
    too_big = ("big.bin", "application/octet-stream", b"x" * (5 * 1024 * 1024 + 1))
    with pytest.raises(ValidationError):
        service.send_channel_message(user, 1, "", [too_big])
    repos["messages"].create.assert_not_called()


def test_edit_only_by_author(user):
    service, repos = build()
    repos["messages"].get_by_id.return_value = make_message(id=5, author_id=999)
    with pytest.raises(PermissionDenied):
        service.edit_message(user, 5, "new body")


def test_admin_can_edit_any_message(admin):
    service, repos = build()
    repos["messages"].get_by_id.return_value = make_message(id=5, author_id=999)
    repos["messages"].edit.return_value = make_message(id=5, author_id=999, body="new body")
    service.edit_message(admin, 5, "new body")
    repos["messages"].edit.assert_called_once_with(5, "new body")


def test_delete_forbidden_for_non_author_non_admin(user):
    service, repos = build()
    repos["messages"].get_by_id.return_value = make_message(id=5, author_id=999)
    with pytest.raises(PermissionDenied):
        service.delete_message(user, 5)


def test_admin_can_delete_any_message(admin):
    service, repos = build()
    repos["messages"].get_by_id.return_value = make_message(id=5, author_id=999)
    service.delete_message(admin, 5)
    repos["messages"].soft_delete.assert_called_once_with(5)


def test_cannot_dm_self(user):
    service, _ = build()
    with pytest.raises(ValidationError):
        service.start_direct_chat(user, 1, user.id)


def test_delete_direct_chat_admin_only(admin, user):
    service, repos = build()
    repos["direct_chats"].get_by_id.return_value = MagicMock(id=7)

    with pytest.raises(PermissionDenied):
        service.delete_direct_chat(user, 7)
    repos["direct_chats"].delete.assert_not_called()

    service.delete_direct_chat(admin, 7)
    repos["direct_chats"].delete.assert_called_once_with(7)
