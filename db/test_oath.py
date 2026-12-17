"""
AI Party Line - try to break the Party Line's rules on purpose.
Runs on a throwaway in-memory database, so the real data stays clean.
Run:  python db/test_oath.py
"""
import sqlite3
from pathlib import Path

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"

conn = sqlite3.connect(":memory:")
conn.execute("PRAGMA foreign_keys = ON")
conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))

passed, failed = 0, 0


def expect_blocked(label, sql):
    """Run SQL that SHOULD fail. Count a pass if the database refuses it."""
    global passed, failed
    try:
        conn.execute(sql)
        print(f"  ❌ {label}: it was ALLOWED")
        failed += 1
    except sqlite3.DatabaseError as e:
        print(f"  🛡️ {label}: blocked ({e})")
        passed += 1


# ---------- Set the scene ----------
conn.execute("INSERT INTO conversations (title) VALUES ('Oath test')")
conn.execute("""INSERT INTO messages (conversation_id, participant_id, round_id, content)
                VALUES (1, 1, 1, '@both what should we name the messages table?')""")

# ---------- 🖋️📜 Court Reporter ----------
print("🖋️📜 Court Reporter:")
expect_blocked("Rewrite a message", "UPDATE messages SET content = 'nothing' WHERE message_id = 1")
expect_blocked("Delete a message", "DELETE FROM messages WHERE message_id = 1")
expect_blocked("Stranger on the line", "INSERT INTO messages (conversation_id, participant_id, content) VALUES (1, 99, 'Hi!')")

# ---------- 📞 Turn limit ----------
print("\n📞 Turn limit (3 AI turns per round):")
for hop, who in [(1, 3), (2, 2), (3, 3)]:   # Claude, JGV2, Claude
    conn.execute("""INSERT INTO routing_events (conversation_id, round_id, trigger_message_id,
                        target_participant_id, decided_by, reason, hop_number)
                    VALUES (1, 1, 1, ?, 'explicit_mention', 'test', ?)""", (who, hop))
print("  ✅ Turns 1, 2 and 3 allowed")
expect_blocked("A 4th AI turn", """INSERT INTO routing_events (conversation_id, round_id, trigger_message_id,
                        target_participant_id, decided_by, reason, hop_number)
                    VALUES (1, 1, 1, 2, 'ai_request', 'one more!', 4)""")

# ---------- 💰 Cost meter ----------
print("\n💰 Cost meter:")
conn.execute("""INSERT INTO api_calls (conversation_id, participant_id, provider, model, price_id,
                    status, input_tokens, output_tokens, cost_usd)
                VALUES (1, 3, 'mock', 'mock-1', 1, 'ok', 120, 45, 0)""")
expect_blocked("Edit what a call cost", "UPDATE api_calls SET cost_usd = 0 WHERE api_call_id = 1")
expect_blocked("Delete a call from the log", "DELETE FROM api_calls WHERE api_call_id = 1")
expect_blocked("Negative cost", """INSERT INTO api_calls (conversation_id, participant_id, provider, model, status, cost_usd)
                                   VALUES (1, 3, 'mock', 'mock-1', 'ok', -1)""")
calls, spent = conn.execute("SELECT api_calls, total_spent_usd FROM v_spend_total").fetchone()
print(f"  ✅ v_spend_total adds it up: {calls} call, ${spent:.2f} spent")

# ---------- Results ----------
print(f"\n{'🎉' if failed == 0 else '🚨'} {passed} blocked as expected, {failed} slipped through")
conn.close()