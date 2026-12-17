"""
AI Party Line - the web app.
Run from the project folder:  python app.py   then open  http://127.0.0.1:5000
"""
from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, url_for

from partyline.line import DB_FILE, connect, handle_human_message

load_dotenv()   # reads .env (if it exists) into environment variables
app = Flask(__name__)


def main_conversation(conn) -> int:
    """For the MVP there is one conversation: the Main Line. Create it the first time."""
    row = conn.execute("SELECT conversation_id FROM conversations ORDER BY conversation_id LIMIT 1").fetchone()
    if row:
        return row[0]
    cur = conn.execute("INSERT INTO conversations (title) VALUES ('Main Line')")
    conn.commit()
    return cur.lastrowid


@app.get("/")
def home():
    conn = connect()
    conversation_id = main_conversation(conn)
    messages = conn.execute(
        """SELECT m.message_id, m.message_type, m.content, m.created_at_utc,
                  p.name, p.kind, p.emoji
           FROM messages m JOIN participants p ON p.participant_id = m.participant_id
           WHERE m.conversation_id = ? ORDER BY m.message_id""",
        (conversation_id,),
    ).fetchall()
    calls, spent = conn.execute("SELECT api_calls, total_spent_usd FROM v_spend_total").fetchone()
    conn.close()
    return render_template("index.html", messages=messages, calls=calls, spent=spent)


@app.post("/send")
def send():
    text = request.form.get("text", "").strip()
    if text:
        conn = connect()
        handle_human_message(conn, main_conversation(conn), text)
        conn.close()
    return redirect(url_for("home"))   # Post/Redirect/Get: refreshing never re-sends


if __name__ == "__main__":
    if not DB_FILE.exists():
        raise SystemExit("No database yet. Run:  python db/init_db.py")
    app.run(host="127.0.0.1", port=5000, debug=True)   # 127.0.0.1 = this computer only