from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.realtime.events import EventBus, Events
from app.realtime.poller import MessagePoller
from tests.factories import make_channel, make_message, make_workspace


def test_tick_publishes_new_messages_and_advances_cursor():
    bus = EventBus()
    received: list = []
    bus.subscribe(Events.MESSAGES, received.append)

    services = MagicMock()
    services.messaging.new_channel_messages.return_value = [make_message(id=7)]
    services.read_states.channel_unreads.return_value = {}
    services.read_states.dm_unreads.return_value = {}

    poller = MessagePoller(services, bus, interval=0.5)
    poller.configure(user_id=1, workspace_id=3)
    poller.set_active_channel(1, 0)

    poller._tick()
    assert received and received[0]["messages"][0].id == 7

    # The cursor advanced past id 7, so an empty fetch yields no new publication.
    received.clear()
    services.messaging.new_channel_messages.return_value = []
    poller._tick()
    assert received == []


def test_tick_publishes_message_updates_for_edits_and_deletes():
    bus = EventBus()
    received: list = []
    bus.subscribe(Events.MESSAGE_UPDATES, received.append)

    services = MagicMock()
    services.messaging.new_channel_messages.return_value = []
    services.read_states.channel_unreads.return_value = {}
    services.read_states.dm_unreads.return_value = {}
    services.workspace_repo.list_for_user.return_value = []
    services.channel_repo.list_for_workspace.return_value = []

    edited = make_message(id=5)
    edited.is_edited = True
    edited.edited_at = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    services.messaging.modified_channel_messages.return_value = [edited]

    poller = MessagePoller(services, bus, interval=0.5)
    poller.configure(user_id=1, workspace_id=3)
    poller.set_active_channel(5, last_id=10, edit_cursor=None)

    poller._tick()
    assert received and received[0]["messages"][0].id == 5
    services.messaging.modified_channel_messages.assert_called_with(5, None)  # first query

    # nothing modified since → no re-publish, and the cursor advanced to the edit
    received.clear()
    services.messaging.modified_channel_messages.return_value = []
    poller._tick()
    assert received == []
    services.messaging.modified_channel_messages.assert_called_with(5, edited.edited_at)


def test_tick_publishes_unread_summary():
    bus = EventBus()
    received: list = []
    bus.subscribe(Events.UNREAD, received.append)

    services = MagicMock()
    services.read_states.channel_unreads.return_value = {1: 2}
    services.read_states.dm_unreads.return_value = {5: 1}

    poller = MessagePoller(services, bus)
    poller.configure(user_id=1, workspace_id=3)
    poller._tick()

    assert received and received[0]["channels"] == {1: 2} and received[0]["dms"] == {5: 1}


def test_tick_publishes_workspaces_only_when_changed():
    bus = EventBus()
    received: list = []
    bus.subscribe(Events.WORKSPACES, received.append)

    services = MagicMock()
    services.read_states.channel_unreads.return_value = {}
    services.read_states.dm_unreads.return_value = {}
    services.channel_repo.list_for_workspace.return_value = []
    services.workspace_repo.list_for_user.return_value = [make_workspace(id=1, name="Acme")]

    poller = MessagePoller(services, bus)
    poller.configure(user_id=1, workspace_id=3)

    poller._tick()
    assert len(received) == 1 and received[0][0].id == 1

    # Unchanged list → no re-publish.
    poller._tick()
    assert len(received) == 1

    # A new workspace appears (added from another instance) → one more publish.
    services.workspace_repo.list_for_user.return_value = [
        make_workspace(id=1, name="Acme"),
        make_workspace(id=2, name="Beta"),
    ]
    poller._tick()
    assert len(received) == 2 and [w.id for w in received[1]] == [1, 2]


def test_tick_publishes_channels_for_active_workspace_on_change():
    bus = EventBus()
    received: list = []
    bus.subscribe(Events.CHANNELS, received.append)

    services = MagicMock()
    services.read_states.channel_unreads.return_value = {}
    services.read_states.dm_unreads.return_value = {}
    services.workspace_repo.list_for_user.return_value = []
    services.channel_repo.list_for_workspace.return_value = [make_channel(id=1, name="general")]

    poller = MessagePoller(services, bus)
    poller.configure(user_id=1, workspace_id=3)

    poller._tick()
    assert len(received) == 1
    assert received[0]["workspace_id"] == 3
    assert [c.id for c in received[0]["channels"]] == [1]

    # Same channels → no re-publish.
    poller._tick()
    assert len(received) == 1

    # Switching workspace re-publishes channels for the new one.
    services.channel_repo.list_for_workspace.return_value = [make_channel(id=9, name="random")]
    poller.set_workspace(4)
    poller._tick()
    assert len(received) == 2 and received[1]["workspace_id"] == 4


def test_tick_publishes_direct_chats_for_active_workspace_on_change():
    bus = EventBus()
    received: list = []
    bus.subscribe(Events.DIRECT_CHATS, received.append)

    services = MagicMock()
    services.read_states.channel_unreads.return_value = {}
    services.read_states.dm_unreads.return_value = {}
    services.workspace_repo.list_for_user.return_value = []
    services.channel_repo.list_for_workspace.return_value = []
    dm = MagicMock(id=1)
    dm.other_user.full_name = "Bob Smith"
    services.direct_chat_repo.list_for_user.return_value = [dm]

    poller = MessagePoller(services, bus)
    poller.configure(user_id=1, workspace_id=3)

    poller._tick()
    assert len(received) == 1
    assert received[0]["workspace_id"] == 3
    assert [d.id for d in received[0]["direct_chats"]] == [1]

    # Same DMs → no re-publish.
    poller._tick()
    assert len(received) == 1

    # The conversation is deleted elsewhere → one more publish (now empty).
    services.direct_chat_repo.list_for_user.return_value = []
    poller._tick()
    assert len(received) == 2 and received[1]["direct_chats"] == []


def test_eventbus_unsubscribe_stops_delivery():
    bus = EventBus()
    hits: list = []
    off = bus.subscribe("evt", hits.append)
    bus.publish("evt", 1)
    off()
    bus.publish("evt", 2)
    assert hits == [1]
