from __future__ import annotations

from ..config import Settings
from ..domain.errors import NotFoundError, PermissionDenied, ValidationError
from ..domain.models import Attachment, DirectChat, Message, User
from ..repositories.attachment_repository import AttachmentRepository
from ..repositories.channel_repository import ChannelRepository
from ..repositories.direct_chat_repository import DirectChatRepository
from ..repositories.message_repository import MessageRepository
from ..repositories.read_state_repository import ReadStateRepository
from ..repositories.workspace_repository import WorkspaceRepository
from . import clean

MAX_BODY = 4000

# A pending upload: original file name, MIME type, raw bytes.
PendingAttachment = tuple[str, str, bytes]


class MessagingService:
    """Channel messages, direct messages, attachments and read markers."""

    def __init__(
        self,
        messages: MessageRepository,
        channels: ChannelRepository,
        direct_chats: DirectChatRepository,
        workspaces: WorkspaceRepository,
        read_states: ReadStateRepository,
        attachments: AttachmentRepository,
        settings: Settings,
    ) -> None:
        self.messages = messages
        self.channels = channels
        self.direct_chats = direct_chats
        self.workspaces = workspaces
        self.read_states = read_states
        self.attachments = attachments
        self.settings = settings

    # ---- access checks ------------------------------------------------------
    def _require_channel_access(self, actor: User, channel_id: int):
        channel = self.channels.get_by_id(channel_id)
        if channel is None:
            raise NotFoundError("Channel not found.")
        if not self.workspaces.is_member(channel.workspace_id, actor.id):
            raise PermissionDenied("You are not a member of this workspace.")
        return channel

    def _require_dm_access(self, actor: User, dm_id: int) -> DirectChat:
        dm = self.direct_chats.get_by_id(dm_id)
        if dm is None:
            raise NotFoundError("Conversation not found.")
        if actor.id not in (dm.user_a_id, dm.user_b_id):
            raise PermissionDenied("This conversation is not yours.")
        return dm

    # ---- body / attachment validation --------------------------------------
    def _validate_body(self, body: str, has_attachment: bool) -> str:
        text = clean(body)
        if not text and not has_attachment:
            raise ValidationError("Message must not be empty.")
        if len(text) > MAX_BODY:
            raise ValidationError(f"Message is too long (max {MAX_BODY} characters).")
        return text

    def _validate_attachments(self, pending: list[PendingAttachment]) -> None:
        limit = self.settings.max_attachment_bytes
        for file_name, _mime, content in pending:
            if len(content) == 0:
                raise ValidationError(f"'{file_name}' is empty.")
            if len(content) > limit:
                raise ValidationError(
                    f"'{file_name}' exceeds the {self.settings.max_attachment_mb} MB limit."
                )

    def _store_attachments(self, message_id: int, pending: list[PendingAttachment]) -> None:
        for file_name, mime_type, content in pending:
            self.attachments.create(
                message_id, file_name, mime_type or "application/octet-stream", content
            )

    # ---- send ---------------------------------------------------------------
    def send_channel_message(
        self, actor: User, channel_id: int, body: str, attachments: list[PendingAttachment] | None = None
    ) -> Message:
        self._require_channel_access(actor, channel_id)
        attachments = attachments or []
        text = self._validate_body(body, bool(attachments))
        self._validate_attachments(attachments)
        message = self.messages.create(actor.id, text, channel_id=channel_id)
        self._store_attachments(message.id, attachments)
        self.read_states.mark_channel_read(actor.id, channel_id)
        return self.messages.get_by_id(message.id)

    def send_dm_message(
        self, actor: User, dm_id: int, body: str, attachments: list[PendingAttachment] | None = None
    ) -> Message:
        self._require_dm_access(actor, dm_id)
        attachments = attachments or []
        text = self._validate_body(body, bool(attachments))
        self._validate_attachments(attachments)
        message = self.messages.create(actor.id, text, direct_chat_id=dm_id)
        self._store_attachments(message.id, attachments)
        self.read_states.mark_dm_read(actor.id, dm_id)
        return self.messages.get_by_id(message.id)

    # ---- edit / delete ------------------------------------------------------
    def edit_message(self, actor: User, message_id: int, body: str) -> Message:
        message = self.messages.get_by_id(message_id)
        if message is None:
            raise NotFoundError("Message not found.")
        if message.is_deleted:
            raise ValidationError("Cannot edit a deleted message.")
        # Author can edit their own; an Administrator can edit anyone's (moderation).
        if message.author_id != actor.id and not actor.is_admin:
            raise PermissionDenied("You can only edit your own messages.")
        text = self._validate_body(body, has_attachment=bool(message.attachments))
        return self.messages.edit(message_id, text)

    def delete_message(self, actor: User, message_id: int) -> None:
        message = self.messages.get_by_id(message_id)
        if message is None:
            raise NotFoundError("Message not found.")
        # Author can delete their own; an Administrator can delete anyone's (moderation).
        if message.author_id != actor.id and not actor.is_admin:
            raise PermissionDenied("You can only delete your own messages.")
        self.messages.soft_delete(message_id)

    # ---- reads --------------------------------------------------------------
    def list_channel_messages(self, actor: User, channel_id: int, limit: int = 200) -> list[Message]:
        self._require_channel_access(actor, channel_id)
        self.read_states.mark_channel_read(actor.id, channel_id)
        return self.messages.list_for_channel(channel_id, limit)

    def list_dm_messages(self, actor: User, dm_id: int, limit: int = 200) -> list[Message]:
        self._require_dm_access(actor, dm_id)
        self.read_states.mark_dm_read(actor.id, dm_id)
        return self.messages.list_for_dm(dm_id, limit)

    def new_channel_messages(self, channel_id: int, after_id: int) -> list[Message]:
        return self.messages.list_new_for_channel(channel_id, after_id)

    def new_dm_messages(self, dm_id: int, after_id: int) -> list[Message]:
        return self.messages.list_new_for_dm(dm_id, after_id)

    def modified_channel_messages(self, channel_id: int, after) -> list[Message]:
        return self.messages.list_modified_for_channel(channel_id, after)

    def modified_dm_messages(self, dm_id: int, after) -> list[Message]:
        return self.messages.list_modified_for_dm(dm_id, after)

    def mark_channel_read(self, actor: User, channel_id: int) -> None:
        self.read_states.mark_channel_read(actor.id, channel_id)

    def mark_dm_read(self, actor: User, dm_id: int) -> None:
        self.read_states.mark_dm_read(actor.id, dm_id)

    # ---- direct chats -------------------------------------------------------
    def start_direct_chat(self, actor: User, workspace_id: int, other_user_id: int) -> DirectChat:
        if other_user_id == actor.id:
            raise ValidationError("You cannot start a chat with yourself.")
        if not self.workspaces.is_member(workspace_id, actor.id):
            raise PermissionDenied("You are not a member of this workspace.")
        if not self.workspaces.is_member(workspace_id, other_user_id):
            raise ValidationError("That user is not a member of this workspace.")
        return self.direct_chats.get_or_create(workspace_id, actor.id, other_user_id)

    def list_direct_chats(self, actor: User, workspace_id: int) -> list[DirectChat]:
        return self.direct_chats.list_for_user(workspace_id, actor.id)

    def delete_direct_chat(self, actor: User, dm_id: int) -> None:
        """Remove a direct conversation and all of its messages. Restricted to
        Administrators (moderation)."""
        dm = self.direct_chats.get_by_id(dm_id)
        if dm is None:
            raise NotFoundError("Conversation not found.")
        if not actor.is_admin:
            raise PermissionDenied("Only an Administrator can delete a conversation.")
        self.direct_chats.delete(dm_id)

    # ---- attachments --------------------------------------------------------
    def download_attachment(self, attachment_id: int) -> tuple[str, bytes]:
        result = self.attachments.get_content(attachment_id)
        if result is None:
            raise NotFoundError("Attachment not found.")
        return result
