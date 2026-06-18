DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('admin', 'user');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE user_status AS ENUM ('online', 'away', 'meeting', 'do_not_disturb', 'offline');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

CREATE TABLE IF NOT EXISTS users (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(80)  NOT NULL,
    surname       VARCHAR(80)  NOT NULL,
    email         VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          user_role    NOT NULL DEFAULT 'user',
    status        user_status  NOT NULL DEFAULT 'offline',
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workspaces (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(120) NOT NULL,
    created_by_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workspace_members (
    workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    joined_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE IF NOT EXISTS channels (
    id            SERIAL PRIMARY KEY,
    workspace_id  INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name          VARCHAR(120) NOT NULL,
    created_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, name)
);

CREATE TABLE IF NOT EXISTS direct_chats (
    id           SERIAL PRIMARY KEY,
    workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    user_a_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    user_b_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (workspace_id, user_a_id, user_b_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id             SERIAL PRIMARY KEY,
    channel_id     INTEGER REFERENCES channels(id) ON DELETE CASCADE,
    direct_chat_id INTEGER REFERENCES direct_chats(id) ON DELETE CASCADE,
    author_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body           TEXT    NOT NULL,
    is_edited      BOOLEAN NOT NULL DEFAULT FALSE,
    is_deleted     BOOLEAN NOT NULL DEFAULT FALSE,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    edited_at      TIMESTAMPTZ,
    CONSTRAINT message_target_chk CHECK ((channel_id IS NOT NULL) <> (direct_chat_id IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS attachments (
    id         SERIAL PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    file_name  VARCHAR(255) NOT NULL,
    mime_type  VARCHAR(150) NOT NULL,
    file_size  BIGINT NOT NULL,
    content    BYTEA  NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS read_states (
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    channel_id     INTEGER REFERENCES channels(id) ON DELETE CASCADE,
    direct_chat_id INTEGER REFERENCES direct_chats(id) ON DELETE CASCADE,
    last_read_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS read_states_channel_uq
    ON read_states (user_id, channel_id) WHERE channel_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS read_states_dm_uq
    ON read_states (user_id, direct_chat_id) WHERE direct_chat_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS messages_channel_idx ON messages (channel_id, id);
CREATE INDEX IF NOT EXISTS messages_dm_idx      ON messages (direct_chat_id, id);
