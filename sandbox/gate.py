"""Approval gate. Agents post a question and block until someone answers.

Backed by one SQLite file so several consoles (several humans) and the
fleet process can share it. Every gate gets open, claim and close times.
"""
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS gates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  agent TEXT NOT NULL,
  operator TEXT,            -- which console may answer (NULL = any)
  question TEXT NOT NULL,
  opened_ms INTEGER NOT NULL,
  claimed_ms INTEGER,
  claimed_by TEXT,
  answer TEXT,
  answered_ms INTEGER,
  answered_by TEXT,
  broadcast INTEGER DEFAULT 0
);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=30, isolation_level=None,
                         check_same_thread=False)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    return db


def now_ms():
    return int(time.time() * 1000)


def open_gate(db, agent, question, operator=None):
    cur = db.execute(
        "INSERT INTO gates(agent, operator, question, opened_ms) VALUES (?,?,?,?)",
        (agent, operator, question, now_ms()))
    return cur.lastrowid


def wait_answer(db, gate_id, poll=0.05, timeout=None):
    t0 = time.time()
    while True:
        row = db.execute("SELECT answer, answered_ms, answered_by, broadcast "
                         "FROM gates WHERE id=?", (gate_id,)).fetchone()
        if row and row[0] is not None:
            return {"answer": row[0], "answered_ms": row[1],
                    "answered_by": row[2], "broadcast": bool(row[3])}
        if timeout is not None and time.time() - t0 > timeout:
            return None
        time.sleep(poll)


def pending(db, operator=None):
    q = ("SELECT id, agent, question, opened_ms, claimed_ms FROM gates "
         "WHERE answer IS NULL")
    args = ()
    if operator is not None:
        q += " AND (operator IS NULL OR operator=?)"
        args = (operator,)
    return db.execute(q + " ORDER BY opened_ms", args).fetchall()


def claim(db, gate_id, who):
    db.execute("UPDATE gates SET claimed_ms=?, claimed_by=? "
               "WHERE id=? AND claimed_ms IS NULL", (now_ms(), who, gate_id))


def answer(db, gate_id, text, who, broadcast=False):
    db.execute("UPDATE gates SET answer=?, answered_ms=?, answered_by=?, broadcast=? "
               "WHERE id=? AND answer IS NULL",
               (text, now_ms(), who, int(broadcast), gate_id))
