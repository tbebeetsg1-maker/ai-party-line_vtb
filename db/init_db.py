"""
AI Party Line - create the database from db/schema.sql
Run from the project folder:  python db/init_db.py
"""
import sqlite3
from pathlib import Path

# Paths are worked out from this file's location, so it works from anywhere
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILE = PROJECT_ROOT / "db" / "schema.sql"
DB_FILE = PROJECT_ROOT / "instance" / "partyline.db"


def init_db():
    DB_FILE.parent.mkdir(exist_ok=True)          # make the instance/ folder if needed
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON")     # SQLite needs this ON every connection
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.commit()

    print("🖋️📜 Court Reporter ready. Database:", DB_FILE.name)
    print("Participants on the line:")
    for name, kind, emoji, provider in conn.execute(
        "SELECT name, kind, emoji, provider FROM participants ORDER BY participant_id"
    ):
        print(f"  {emoji}  {name:<14} {kind:<7} provider={provider}")
    conn.close()


if __name__ == "__main__":
    init_db()