"""Composition root: build repositories and services from a Database instance.

This is the single place that wires concrete dependencies together (a tiny
hand-rolled dependency-injection container), so the UI receives one ``Services``
object and never imports repositories directly.
"""
from __future__ import annotations

from ..config import Settings, get_settings
from ..db.connection import Database
from ..repositories.attachment_repository import AttachmentRepository
from ..repositories.channel_repository import ChannelRepository
from ..repositories.direct_chat_repository import DirectChatRepository
from ..repositories.message_repository import MessageRepository
from ..repositories.read_state_repository import ReadStateRepository
from ..repositories.user_repository import UserRepository
from ..repositories.workspace_repository import WorkspaceRepository
from .auth_service import AuthService
from .channel_service import ChannelService
from .messaging_service import MessagingService
from .session import Session
from .user_service import UserService
from .workspace_service import WorkspaceService


class Services:
    def __init__(self, db: Database, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.session = Session()

        # repositories
        users = UserRepository(db)
        workspaces = WorkspaceRepository(db)
        channels = ChannelRepository(db)
        direct_chats = DirectChatRepository(db)
        messages = MessageRepository(db)
        read_states = ReadStateRepository(db)
        attachments = AttachmentRepository(db)

        # repositories used directly by the realtime poller
        self.read_states = read_states
        self.messages = messages
        self.user_repo = users
        self.workspace_repo = workspaces
        self.channel_repo = channels
        self.direct_chat_repo = direct_chats

        # services
        self.auth = AuthService(users)
        self.users = UserService(users)
        self.workspaces = WorkspaceService(workspaces, users)
        self.channels = ChannelService(channels, workspaces)
        self.messaging = MessagingService(
            messages, channels, direct_chats, workspaces, read_states, attachments, self.settings
        )
