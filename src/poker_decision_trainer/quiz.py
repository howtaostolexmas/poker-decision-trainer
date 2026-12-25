"""Which question comes next, and storage of the answers in SQLite.

Question n of a mode is fixed, so reloading the page cannot swap a hard question
for an easier one. Test and practice use separate seeds and never share a question.
"""

import random
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .decision import ev_lost
from .questions import CATEGORIES, Question, generate_question

FIRST_SEED = {"practice": 0, "test": 1_000_000}

SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY,
    answered_at TEXT NOT NULL,        -- UTC, ISO 8601
    mode TEXT NOT NULL CHECK (mode IN ('test', 'practice')),
    category TEXT NOT NULL,
    seed INTEGER NOT NULL,
    equity_guess REAL NOT NULL CHECK (equity_guess BETWEEN 0 AND 1),
    action TEXT NOT NULL CHECK (action IN ('call', 'fold')),
    confidence REAL NOT NULL CHECK (confidence BETWEEN 0.5 AND 1),
    seconds REAL NOT NULL CHECK (seconds >= 0),
    pot INTEGER NOT NULL,             -- before villain's bet
    bet INTEGER NOT NULL,             -- also the amount to call
    equity REAL NOT NULL,             -- true value
    break_even REAL NOT NULL,
    ev_call REAL NOT NULL,
    correct INTEGER NOT NULL CHECK (correct IN (0, 1)),
    ev_lost REAL NOT NULL,
    UNIQUE (mode, seed)
)
"""


def next_question(db: Path, mode: str) -> Question:
    """Return the first question of this mode that has no answer yet."""
    seed = FIRST_SEED[mode] + count_answers(db, mode)
    category = random.Random(f"category:{seed}").choice(list(CATEGORIES))
    return generate_question(category, seed)


def count_answers(db: Path, mode: str) -> int:
    with closing(_connect(db)) as connection:
        query = "SELECT COUNT(*) FROM answers WHERE mode = ?"
        return connection.execute(query, (mode,)).fetchone()[0]


def save_answer(
    db: Path,
    mode: str,
    question: Question,
    *,
    equity_guess: float,
    action: str,
    confidence: float,
    seconds: float,
) -> None:
    """Store one answer. Raises sqlite3.IntegrityError if already answered."""
    row = {
        "answered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,
        "category": question.category,
        "seed": question.seed,
        "equity_guess": equity_guess,
        "action": action,
        "confidence": confidence,
        "seconds": seconds,
        "pot": question.pot,
        "bet": question.bet,
        "equity": question.equity,
        "break_even": question.break_even,
        "ev_call": question.ev_call,
        "correct": action == question.correct_action,
        "ev_lost": ev_lost(action, question.ev_call),
    }
    columns = ", ".join(row)
    values = ", ".join(f":{column}" for column in row)
    with closing(_connect(db)) as connection, connection:
        connection.execute(f"INSERT INTO answers ({columns}) VALUES ({values})", row)


def _connect(db: Path) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db)
    connection.execute(SCHEMA)
    return connection
