"""
AI Party Line - the line itself: router + providers + the Court Reporter.

handle_human_message() is the whole phone call in one function:
  1. 🖋️📜 record Tabitha's message
  2. 📞 ask the router who to call
  3. for each AI, in turn (max 3 turns per round):
       - post a visible "📞💚 calling..." line + a routing_events row
       - 💰 check the budget BEFORE calling
       - send the recent conversation, record the reply, the cost and
         exactly which messages that AI was sent
       - if the AI asked the other AI for a review, queue it (turns allowing)
"""
import os
import sqlite3
from pathlib import Path

from partyline.providers import MockProvider
from partyline.router import MAX_AI_TURNS, route_ai_request, route_human_message

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_FILE = PROJECT_ROOT / "instance" / "partyline.db"
CONTEXT_LIMIT = 20   # version 1 of "send only what's relevant": the last 20 messages
PROVIDERS = {"mock": MockProvider()}   # Phase 2 adds "openai" and "anthropic"


def connect(db_file=DB_FILE) -> sqlite3.Connection:
    conn = sqlite3.connect(db_file)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row   # rows act like dictionaries: row["name"]
    return conn


def participant(conn, name: str) -> sqlite3.Row:
    return conn.execute("SELECT * FROM participants WHERE name = ?", (name,)).fetchone()


def add_message(conn, conversation_id, speaker, content, round_id,
                message_type="chat", reply_to=None) -> int:
    """🖋️📜 The only way anything gets onto the line: the Court Reporter writes it down."""
    cur = conn.execute(
        """INSERT INTO messages (conversation_id, participant_id, round_id,
                                 message_type, content, reply_to_message_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (conversation_id, participant(conn, speaker)["participant_id"], round_id,
         message_type, content, reply_to),
    )
    return cur.lastrowid


def recent_context(conn, conversation_id) -> list[sqlite3.Row]:
    """The last CONTEXT_LIMIT real messages (chat + corrections), oldest first."""
    rows = conn.execute(
        """SELECT m.message_id, p.name AS speaker, m.content
           FROM messages m JOIN participants p ON p.participant_id = m.participant_id
           WHERE m.conversation_id = ? AND m.message_type IN ('chat', 'correction')
           ORDER BY m.message_id DESC LIMIT ?""",
        (conversation_id, CONTEXT_LIMIT),
    ).fetchall()
    return list(reversed(rows))


def budget_left(conn) -> float:
    limit = float(os.getenv("BUDGET_LIMIT_USD", "5.00"))
    spent = conn.execute("SELECT total_spent_usd FROM v_spend_total").fetchone()[0]
    return limit - spent


def call_ai(conn, conversation_id, round_id, target, reason, decided_by,
            hop_number, trigger_message_id) -> int | None:
    """One AI turn. Returns the AI's reply message_id, or None if it was blocked."""
    who = participant(conn, target)

    # 📞💚 Make the routing decision visible on the line, and log it
    system_msg = add_message(conn, conversation_id, "AI Party Line",
                             f"📞💚 Calling {target}: {reason}", round_id, "system_event")
    routing_event_id = conn.execute(
        """INSERT INTO routing_events (conversation_id, round_id, trigger_message_id,
               target_participant_id, decided_by, reason, hop_number, system_message_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (conversation_id, round_id, trigger_message_id, who["participant_id"],
         decided_by, reason, hop_number, system_msg),
    ).lastrowid

    provider = PROVIDERS.get(who["provider"])
    if provider is None:   # fail closed: unknown provider = no call
        add_message(conn, conversation_id, "AI Party Line",
                    f"⛔ {target} uses provider '{who['provider']}', which isn't connected yet.",
                    round_id, "error")
        return None

    # 💰 Budget check BEFORE spending anything
    if budget_left(conn) <= 0:
        conn.execute(
            """INSERT INTO api_calls (conversation_id, routing_event_id, participant_id,
                   provider, model, status) VALUES (?, ?, ?, ?, ?, 'blocked_budget')""",
            (conversation_id, routing_event_id, who["participant_id"],
             provider.provider, provider.model),
        )
        add_message(conn, conversation_id, "AI Party Line",
                    "🔴 The $5 budget is used up. Call blocked. Tabitha decides what's next.",
                    round_id, "system_event")
        return None

    context = recent_context(conn, conversation_id)
    reply = provider.send(target, who["persona_prompt"] or "",
                          [{"speaker": r["speaker"], "content": r["content"]} for r in context])
    reply_id = add_message(conn, conversation_id, target, reply.text, round_id,
                           reply_to=trigger_message_id)

    # 💰 The money trail: price looked up now, cost frozen at call time
    price = conn.execute(
        """SELECT price_id, input_per_mtok, output_per_mtok FROM model_prices
           WHERE provider = ? AND model = ? AND effective_to IS NULL""",
        (reply.provider, reply.model),
    ).fetchone()
    cost = (reply.input_tokens * price["input_per_mtok"] +
            reply.output_tokens * price["output_per_mtok"]) / 1_000_000 if price else 0
    api_call_id = conn.execute(
        """INSERT INTO api_calls (conversation_id, routing_event_id, participant_id, provider,
               model, price_id, status, input_tokens, output_tokens, cost_usd,
               latency_ms, response_message_id)
           VALUES (?, ?, ?, ?, ?, ?, 'ok', ?, ?, ?, ?, ?)""",
        (conversation_id, routing_event_id, who["participant_id"], reply.provider,
         reply.model, price["price_id"] if price else None, reply.input_tokens,
         reply.output_tokens, cost, reply.latency_ms, reply_id),
    ).lastrowid
    conn.executemany(
        "INSERT INTO api_call_context (api_call_id, message_id) VALUES (?, ?)",
        [(api_call_id, r["message_id"]) for r in context],
    )
    return reply_id


def handle_human_message(conn, conversation_id, text) -> None:
    """The whole round: Tabitha speaks, the right AIs answer, everything is recorded."""
    round_id = conn.execute(
        "SELECT COALESCE(MAX(round_id), 0) + 1 FROM messages WHERE conversation_id = ?",
        (conversation_id,),
    ).fetchone()[0]
    tabitha_msg = add_message(conn, conversation_id, "Tabitha", text, round_id)

    route = route_human_message(text)
    if not route.targets:
        add_message(conn, conversation_id, "AI Party Line", f"☎️ {route.reason}",
                    round_id, "system_event")
        conn.commit()
        return

    queue = [(name, route.reason, route.decided_by) for name in route.targets]
    turns_used = 0
    while queue and turns_used < MAX_AI_TURNS:
        target, reason, decided_by = queue.pop(0)
        turns_used += 1
        reply_id = call_ai(conn, conversation_id, round_id, target, reason, decided_by,
                           turns_used, tabitha_msg)
        if reply_id is None:
            break
        reply_text = conn.execute("SELECT content FROM messages WHERE message_id = ?",
                                  (reply_id,)).fetchone()[0]
        ask = route_ai_request(target, reply_text, turns_used)
        if ask.targets and not any(q[0] == ask.targets[0] for q in queue):
            queue.append((ask.targets[0], ask.reason, ask.decided_by))
        elif ask.reason and not ask.targets:
            add_message(conn, conversation_id, "AI Party Line", f"☎️ {ask.reason}",
                        round_id, "system_event")
    conn.commit()


def print_transcript(conn, conversation_id) -> None:
    for row in conn.execute(
        """SELECT m.message_id, p.emoji, p.name, m.message_type, m.content
           FROM messages m JOIN participants p ON p.participant_id = m.participant_id
           WHERE m.conversation_id = ? ORDER BY m.message_id""",
        (conversation_id,),
    ):
        print(f"  #{row['message_id']} {row['name']}: {row['content']}")


# Dress rehearsal on a throwaway database:  python -m partyline.line
if __name__ == "__main__":
    conn = connect(":memory:")
    conn.executescript((PROJECT_ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
    conv = conn.execute("INSERT INTO conversations (title) VALUES ('Dress rehearsal')").lastrowid

    handle_human_message(conn, conv, "@both what should we name the messages table?")
    handle_human_message(conn, conv, "Thanks! No question this time.")
    handle_human_message(conn, conv, "@JGV2 quick gut check?")

    print("🖋️📜 Transcript:")
    print_transcript(conn, conv)

    calls, spent = conn.execute("SELECT api_calls, total_spent_usd FROM v_spend_total").fetchone()
    sent_to_jgv2 = conn.execute(
        """SELECT COUNT(*) FROM api_call_context c JOIN api_calls a USING (api_call_id)
           WHERE a.api_call_id = 2""").fetchone()[0]
    print(f"\n📞 Routing events: {conn.execute('SELECT COUNT(*) FROM routing_events').fetchone()[0]}")
    print(f"🦊 JGV2's first call was sent {sent_to_jgv2} messages (Tabitha's + Claude's)")
    print(f"💰 Cost meter: {calls} API calls, ${spent:.2f} spent")