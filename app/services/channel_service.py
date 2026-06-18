from __future__ import annotations

from ..domain.errors import NotFoundError, PermissionDenied, ValidationError
from ..domain.models import Channel, User
from ..repositories.channel_repository import ChannelRepository
from ..repositories.workspace_repository import WorkspaceRepository
from . import require_text


class ChannelService:
    def __init__(self, channels: ChannelRepository, workspaces: WorkspaceRepository) -> None:
        self.channels = channels
        self.workspaces = workspaces

    def _get_or_404(self, channel_id: int) -> Channel:
        channel = self.channels.get_by_id(channel_id)
        if channel is None:
            raise NotFoundError("Channel not found.")
        return channel

    def _require_member(self, actor: User, workspace_id: int) -> None:
        if not self.workspaces.is_member(workspace_id, actor.id):
            raise PermissionDenied("You are not a member of this workspace.")

    def _require_manage(self, actor: User, channel: Channel) -> None:
        if actor.is_admin or channel.created_by_id == actor.id:
            return
        workspace = self.workspaces.get_by_id(channel.workspace_id)
        if workspace is not None and workspace.created_by_id == actor.id:
            return
        raise PermissionDenied("Only the channel/workspace owner or an Administrator can do this.")

    def list_channels(self, actor: User, workspace_id: int) -> list[Channel]:
        self._require_member(actor, workspace_id)
        return self.channels.list_for_workspace(workspace_id)

    def create_channel(self, actor: User, workspace_id: int, name: str) -> Channel:
        self._require_member(actor, workspace_id)
        name = require_text(name, "Channel name", 120).lstrip("#")
        name = require_text(name, "Channel name", 120)
        if self.channels.name_exists(workspace_id, name):
            raise ValidationError(f"A channel named '{name}' already exists here.")
        return self.channels.create(workspace_id, name, actor.id)

    def rename_channel(self, actor: User, channel_id: int, name: str) -> None:
        channel = self._get_or_404(channel_id)
        self._require_manage(actor, channel)
        name = require_text(name, "Channel name", 120).lstrip("#")
        name = require_text(name, "Channel name", 120)
        if name.lower() != channel.name.lower() and self.channels.name_exists(
            channel.workspace_id, name
        ):
            raise ValidationError(f"A channel named '{name}' already exists here.")
        self.channels.rename(channel_id, name)

    def delete_channel(self, actor: User, channel_id: int) -> None:
        channel = self._get_or_404(channel_id)
        self._require_manage(actor, channel)
        self.channels.delete(channel_id)
