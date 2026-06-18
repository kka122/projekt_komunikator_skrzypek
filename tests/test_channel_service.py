from unittest.mock import MagicMock

import pytest

from app.domain.errors import PermissionDenied, ValidationError
from app.services.channel_service import ChannelService
from tests.factories import make_channel


def test_create_requires_membership(user):
    channels = MagicMock()
    workspaces = MagicMock()
    workspaces.is_member.return_value = False
    with pytest.raises(PermissionDenied):
        ChannelService(channels, workspaces).create_channel(user, 1, "general")


def test_create_rejects_duplicate_name(user):
    channels = MagicMock()
    channels.name_exists.return_value = True
    workspaces = MagicMock()
    workspaces.is_member.return_value = True
    with pytest.raises(ValidationError):
        ChannelService(channels, workspaces).create_channel(user, 1, "general")


def test_create_channel_ok(user):
    channels = MagicMock()
    channels.name_exists.return_value = False
    channels.create.return_value = make_channel()
    workspaces = MagicMock()
    workspaces.is_member.return_value = True
    ChannelService(channels, workspaces).create_channel(user, 1, "general")
    channels.create.assert_called_once()


def test_create_strips_leading_hash(user):
    channels = MagicMock()
    channels.name_exists.return_value = False
    channels.create.return_value = make_channel()
    workspaces = MagicMock()
    workspaces.is_member.return_value = True
    ChannelService(channels, workspaces).create_channel(user, 1, "#general")
    # the '#' prefix should be stripped before persisting
    assert channels.create.call_args[0][1] == "general"
