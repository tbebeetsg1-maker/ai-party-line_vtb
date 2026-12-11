"""
AI Party Line - try to break the Court Reporter's oath.
Runs on a throwaway in-memory database, so the real transcript stays clean.
Run:  python db/test_oath.py
"""
import sqlite3
from pathlib import Path

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"

conn = sqlite3.connect(":memory:")               # a database that lives only in RAM
conn.execute("PRAGMA foreign_keys = ON")
conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))

# Set the scene: one conversation, one message from Tabitha
conn.execute("INSERT INTO conversations (title) VALUES ('Oath test')")
conn.execute("""INSERT INTO messages (conversation_id, participant_id, content)
                VALUES (1, 1, 'Claude said the sky is green.')""")
print("📝 Message saved:", conn.execute("SELECT content FROM messages").fetchone()[0])

# Attempt 1: sneakily rewrite history
try:
    conn.execute("UPDATE messages SET content = 'Nobody said anything.' WHERE message_id = 1")
    print("❌ UPDATE worked - the oath is BROKEN!")
except sqlite3.DatabaseError as e:
    print("🛡️ UPDATE blocked:", e)

# Attempt 2: make the evidence disappear
try:
    conn.execute("DELETE FROM messages WHERE message_id = 1")
    print("❌ DELETE worked - the oath is BROKEN!")
except sqlite3.DatabaseError as e:
    print("🛡️ DELETE blocked:", e)

# Attempt 3: a message from someone who isn't on the line
try:
    conn.execute("INSERT INTO messages (conversation_id, participant_id, content) VALUES (1, 99, 'Hi!')")
    print("❌ A stranger got on the line!")
except sqlite3.DatabaseError as e:
    print("🛡️ Stranger blocked:", e)

# The RIGHT way to fix a mistake: add a correction that points at the original
conn.execute("""INSERT INTO messages (conversation_id, participant_id, message_type,
                                      content, supersedes_message_id)
                VALUES (1, 1, 'correction', 'Correction: the sky is blue.', 1)""")

print("\n🖋️📜 Final transcript (nothing lost):")
for mid, mtype, content, supersedes in conn.execute(
    "SELECT message_id, message_type, content, supersedes_message_id FROM messages ORDER BY message_id"
):
    note = f"  (corrects #{supersedes})" if supersedes else ""
    print(f"  #{mid} [{mtype}] {content}{note}")
conn.close()