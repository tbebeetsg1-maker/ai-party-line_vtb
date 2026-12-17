"""
AI Party Line - create/upgrade the database from db/schema.sql
Run from the project folder:  python db/init_db.py
Safe to run again: everything uses IF NOT EXISTS / INSERT OR IGNORE.
"""
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILE = PROJECT_ROOT / "db" / "schema.sql"
DB_FILE = PROJECT_ROOT / "instance" / "partyline.db"


def init_db():
    DB_FILE.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.commit()

    print("🖋️📜 Court Reporter ready. Database:", DB_FILE.name)

    print("\n📞 Participants on the line:")
    for name, kind, emoji, provider in conn.execute(
        "SELECT name, kind, emoji, provider FROM participants ORDER BY participant_id"
    ):
        print(f"  {emoji}  {name:<14} {kind:<7} provider={provider}")

    print("\n🗄️ Tables and views:")
    for obj_type, name in conn.execute(
        "SELECT type, name FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY type, name"
    ):
        print(f"  {obj_type:<5} {name}")

    calls, spent = conn.execute("SELECT api_calls, total_spent_usd FROM v_spend_total").fetchone()
    print(f"\n💰 Cost meter: {calls} API calls, ${spent:.2f} spent of $5.00")
    conn.close()


if __name__ == "__main__":
    init_db()