# Design patterns

The specification (Milestone 2 / Term I) asks for design patterns to be
implemented and tested. This document maps each pattern to where it lives in the
code and how it is verified.

| Pattern | Where | Tested by |
|---|---|---|
| Singleton | `app/db/connection.py`, `app/config.py` | construction smoke / `Database.instance()` |
| Repository | `app/repositories/*` | every service test (repos mocked) |
| Facade (Service layer) | `app/services/*` | `tests/test_*_service.py` |
| Observer (Pub/Sub) | `app/realtime/events.py` (+ `app/ui/qt_relay.py`) | `tests/test_poller.py` |
| Data Mapper | `Model.from_row` in `app/domain/models.py` | `tests/test_domain.py` |
| Dependency Injection / Composition Root | `app/services/container.py` | used throughout tests |
| Background Worker (Threading) | `app/realtime/poller.py` | `tests/test_poller.py` |

---

## Singleton

`Database` owns a single PostgreSQL connection pool shared by the GUI thread and
the polling thread; `Database.initialize()` / `Database.instance()` guarantee one
instance (guarded by a lock). `get_settings()` likewise returns one cached
`Settings` object.

**Why:** one pool, one place to configure connectivity; avoids reopening
connections per query.

## Repository

Each aggregate has a repository (`UserRepository`, `MessageRepository`, …) that is
the *only* code allowed to write SQL. All queries are parameterized (`%s`), so the
app is not vulnerable to SQL injection. Services depend on repositories, never on
the database directly — which is exactly why the tests can swap in mocks.

## Facade (Service layer)

`AuthService`, `UserService`, `WorkspaceService`, `ChannelService` and
`MessagingService` present a small, intention-revealing API to the UI
(`auth.login(...)`, `messaging.send_channel_message(...)`). They hide the
coordination of multiple repositories, validation and permission checks behind one
call.

## Observer (Pub/Sub)

`EventBus` (`subscribe` / `publish`) decouples the producer of real-time events
(the poller) from consumers. In the GUI, `QtBusRelay` subscribes to the bus and
re-emits Qt **signals**; Qt's signal/slot mechanism is itself the Observer pattern
and, across threads, delivers events safely onto the GUI thread.

## Data Mapper

`User.from_row`, `Message.from_row`, … translate a raw database row (a dict from
`RealDictCursor`) into a typed domain object, mapping enum columns to `Role` /
`UserStatus`. Domain objects therefore never carry database-specific types.

## Dependency Injection / Composition Root

`Services` (in `container.py`) is the single place that constructs repositories and
injects them into services. The UI receives one `Services` object. Tests construct
services with mock repositories directly — no global state to patch.

## Background Worker (Threading)

`MessagePoller` runs a daemon `threading.Thread`. Each tick it fetches messages
newer than the last seen id for the open conversation and recomputes unread
counts, then publishes onto the `EventBus`. Shared state (the active conversation)
is protected by a lock because it is written by the GUI thread and read by the
worker thread. This satisfies the specification's "Threading" requirement and
keeps the UI responsive (no blocking network calls on the GUI thread).
