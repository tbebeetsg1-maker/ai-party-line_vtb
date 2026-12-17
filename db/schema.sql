-- =====================================================
-- AI Party Line - database schema (SQLite)
-- Part 1: who's on the line, and which conversation
-- Part 2: the court reporter (messages transcript)
-- Part 3: routing events (who was called, and why)
-- Part 4: the cost meter (every API call, every penny)
-- All timestamps are stored in UTC (ISO 8601 text).
-- =====================================================

-- ---------- Part 1 ----------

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

-- ---------- Part 2: THE COURT REPORTER 🖋️📜 ----------
-- Every word ever said on the line.
-- Append-only: rows can be added, never changed or deleted.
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

CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages (conversation_id, message_id);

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

-- ---------- Part 3: ROUTING EVENTS 📞 ----------
-- Every time the Party Line calls an AI: who, why, and which turn it was.
CREATE TABLE IF NOT EXISTS routing_events (
    routing_event_id      INTEGER PRIMARY KEY,
    conversation_id       INTEGER NOT NULL REFERENCES conversations(conversation_id),
    round_id              INTEGER NOT NULL,
    trigger_message_id    INTEGER NOT NULL REFERENCES messages(message_id),
    target_participant_id INTEGER NOT NULL REFERENCES participants(participant_id),
    decided_by            TEXT    NOT NULL
                          CHECK (decided_by IN ('explicit_mention', 'ai_request', 'rule')),
    reason                TEXT    NOT NULL,
    hop_number            INTEGER NOT NULL CHECK (hop_number BETWEEN 1 AND 3),  -- turn limit backstop
    system_message_id     INTEGER REFERENCES messages(message_id),  -- the visible "📞💚 calling..." line
    created_at_utc        TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

-- ---------- Part 4: THE COST METER 💰 ----------

-- Price list, with dates, so a price change never rewrites history
CREATE TABLE IF NOT EXISTS model_prices (
    price_id         INTEGER PRIMARY KEY,
    provider         TEXT NOT NULL CHECK (provider IN ('openai', 'anthropic', 'mock')),
    model            TEXT NOT NULL,
    input_per_mtok   REAL NOT NULL CHECK (input_per_mtok  >= 0),  -- $ per 1 million input tokens
    output_per_mtok  REAL NOT NULL CHECK (output_per_mtok >= 0),  -- $ per 1 million output tokens
    effective_from   TEXT NOT NULL,
    effective_to     TEXT,                                        -- NULL = current price
    UNIQUE (provider, model, effective_from)
);

-- One row per API call (or blocked call). Also append-only: it's the money trail.
CREATE TABLE IF NOT EXISTS api_calls (
    api_call_id          INTEGER PRIMARY KEY,
    conversation_id      INTEGER NOT NULL REFERENCES conversations(conversation_id),
    routing_event_id     INTEGER REFERENCES routing_events(routing_event_id),
    participant_id       INTEGER NOT NULL REFERENCES participants(participant_id),
    provider             TEXT    NOT NULL CHECK (provider IN ('openai', 'anthropic', 'mock')),
    model                TEXT    NOT NULL,
    price_id             INTEGER REFERENCES model_prices(price_id),
    status               TEXT    NOT NULL CHECK (status IN ('ok', 'error', 'blocked_budget')),
    input_tokens         INTEGER NOT NULL DEFAULT 0 CHECK (input_tokens  >= 0),
    output_tokens        INTEGER NOT NULL DEFAULT 0 CHECK (output_tokens >= 0),
    cached_input_tokens  INTEGER NOT NULL DEFAULT 0 CHECK (cached_input_tokens >= 0),
    cost_usd             REAL    NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),  -- frozen at call time
    latency_ms           INTEGER,
    error_detail         TEXT,
    response_message_id  INTEGER REFERENCES messages(message_id),
    created_at_utc       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TRIGGER IF NOT EXISTS trg_api_calls_no_update
BEFORE UPDATE ON api_calls
BEGIN
    SELECT RAISE(ABORT, 'The cost log is append-only.');
END;

CREATE TRIGGER IF NOT EXISTS trg_api_calls_no_delete
BEFORE DELETE ON api_calls
BEGIN
    SELECT RAISE(ABORT, 'The cost log is append-only.');
END;

-- Exactly which messages each model was sent (proves the context boundaries)
CREATE TABLE IF NOT EXISTS api_call_context (
    api_call_id INTEGER NOT NULL REFERENCES api_calls(api_call_id),
    message_id  INTEGER NOT NULL REFERENCES messages(message_id),
    PRIMARY KEY (api_call_id, message_id)
);

-- ---------- Views: calculated, never stored ----------

-- The budget meter: total spend is ALWAYS added up, never typed in
CREATE VIEW IF NOT EXISTS v_spend_total AS
SELECT COUNT(*)                         AS api_calls,
       ROUND(COALESCE(SUM(cost_usd), 0), 4) AS total_spent_usd
FROM api_calls;

-- Cost by provider and model (Power BI-ready)
CREATE VIEW IF NOT EXISTS v_cost_by_model AS
SELECT provider,
       model,
       COUNT(*)                AS api_calls,
       SUM(input_tokens)       AS input_tokens,
       SUM(output_tokens)      AS output_tokens,
       ROUND(SUM(cost_usd), 4) AS total_cost_usd
FROM api_calls
GROUP BY provider, model;

-- ---------- Seed data ----------

-- The four voices on the line
INSERT OR IGNORE INTO participants (name, kind, emoji, provider, model) VALUES
    ('Tabitha',         'human',  '👩🏻‍💻', NULL,   NULL),
    ('JGV2',            'ai',     '🦊',      'mock', NULL),
    ('Claude',          'ai',     '🤖',      'mock', NULL),
    ('AI Party Line',   'system', '📞💚',    NULL,   NULL);

-- The free fake AI costs $0. Real prices get added in Phase 2, after we check them.
INSERT OR IGNORE INTO model_prices (provider, model, input_per_mtok, output_per_mtok, effective_from)
VALUES ('mock', 'mock-1', 0, 0, '2026-12-01');