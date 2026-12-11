-- =====================================================
-- AI Party Line - database schema (SQLite)
-- Part 1: who's on the line, and which conversation
-- Part 2: the court reporter (messages transcript)
-- All timestamps are stored in UTC (ISO 8601 text).
-- =====================================================

-- Who can speak on the Party Line
CREATE TABLE IF NOT EXISTS participants (
    participant_id  INTEGER PRIMARY KEY,
    name            TEXT    NOT NULL UNIQUE,
    kind            TEXT    NOT NULL CHECK (kind IN ('human', 'ai', 'system')),
    emoji           TEXT    NOT NULL,
    provider        TEXT    CHECK (provider IN ('openai', 'anthropic', 'mock')),
    model           TEXT,
    persona_prompt  TEXT,
    active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
);

-- One row per conversation ("phone call")
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id INTEGER PRIMARY KEY,
    title           TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'archived')),
    created_at_utc  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- =====================================================
-- THE COURT REPORTER: every word ever said on the line.
-- Append-only: rows can be added, never changed or deleted.
-- =====================================================
CREATE TABLE IF NOT EXISTS messages (
    message_id            INTEGER PRIMARY KEY,
    conversation_id       INTEGER NOT NULL REFERENCES conversations(conversation_id),
    participant_id        INTEGER NOT NULL REFERENCES participants(participant_id),
    round_id              INTEGER,  -- groups one Tabitha message + the AI replies it started
    message_type          TEXT    NOT NULL DEFAULT 'chat'
                          CHECK (message_type IN ('chat', 'system_event', 'correction', 'error')),
    content               TEXT    NOT NULL CHECK (length(content) > 0),
    reply_to_message_id   INTEGER REFERENCES messages(message_id),
    supersedes_message_id INTEGER REFERENCES messages(message_id),  -- for corrections
    created_at_utc        TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

-- Fast lookup: "show me this conversation in order"
CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages (conversation_id, message_id);

-- The court reporter never erases: block UPDATE and DELETE
CREATE TRIGGER IF NOT EXISTS trg_messages_no_update
BEFORE UPDATE ON messages
BEGIN
    SELECT RAISE(ABORT, 'The transcript is append-only. Add a correction message instead.');
END;

CREATE TRIGGER IF NOT EXISTS trg_messages_no_delete
BEFORE DELETE ON messages
BEGIN
    SELECT RAISE(ABORT, 'The transcript is append-only. Messages cannot be deleted.');
END;

-- The four voices on the line
INSERT OR IGNORE INTO participants (name, kind, emoji, provider, model) VALUES
    ('Tabitha',         'human',  '👩🏻‍💻', NULL,   NULL),
    ('JGV2',            'ai',     '🦊',      'mock', NULL),
    ('Claude',          'ai',     '🤖',      'mock', NULL),
    ('AI Party Line',   'system', '📞💚',    NULL,   NULL);