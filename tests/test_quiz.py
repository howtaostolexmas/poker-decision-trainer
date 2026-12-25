import sqlite3
from datetime import datetime, timedelta

import pytest

from poker_decision_trainer.decision import ev_lost
from poker_decision_trainer.questions import CATEGORIES
from poker_decision_trainer.quiz import (
    count_answers,
    next_question,
    pick_practice_category,
    save_answer,
)

ANSWER = {"equity_guess": 0.4, "action": "call", "confidence": 0.7, "seconds": 12.5}


@pytest.fixture
def db(tmp_path):
    return tmp_path / "data" / "answers.db"


@pytest.mark.parametrize(
    "action, ev_of_call, expected",
    [("call", 10, 0), ("fold", 10, 10), ("call", -10, 10), ("fold", -10, 0)],
)
def test_ev_lost(action, ev_of_call, expected):
    assert ev_lost(action, ev_of_call) == expected


def test_saved_row_holds_answer_and_true_values(db):
    question = next_question(db)
    save_answer(db, "practice", question, **ANSWER)

    connection = sqlite3.connect(db)
    connection.row_factory = sqlite3.Row
    [row] = connection.execute("SELECT * FROM answers").fetchall()
    connection.close()
    assert {key: row[key] for key in ANSWER} == ANSWER
    assert row["mode"] == "practice"
    for name in ("category", "seed", "pot", "bet", "equity", "break_even", "ev_call"):
        assert row[name] == getattr(question, name)
    assert row["correct"] == (question.correct_action == "call")
    assert row["ev_lost"] == ev_lost("call", question.ev_call)
    assert datetime.fromisoformat(row["answered_at"]).utcoffset() == timedelta(0)


def test_question_stays_until_answered_then_moves_on(db):
    first = next_question(db)
    assert next_question(db) == first
    save_answer(db, "practice", first, **ANSWER)
    assert next_question(db) != first


def test_modes_are_counted_separately(db):
    save_answer(db, "practice", next_question(db), **ANSWER)
    assert (count_answers(db, "practice"), count_answers(db, "test")) == (1, 0)


def test_same_question_cannot_be_stored_twice(db):
    question = next_question(db)
    save_answer(db, "test", question, **ANSWER)
    with pytest.raises(sqlite3.IntegrityError):
        save_answer(db, "test", question, **ANSWER)
    assert count_answers(db, "test") == 1


def test_out_of_range_confidence_is_rejected(db):
    question = next_question(db)
    with pytest.raises(sqlite3.IntegrityError):
        save_answer(db, "test", question, **ANSWER | {"confidence": 0.4})


def test_practice_favours_weak_categories_among_the_allowed_ones():
    answers = [{"category": "gutshot", "correct": 0}] * 30
    answers += [{"category": c, "correct": 1} for c in CATEGORIES for _ in range(30)]
    everything = [pick_practice_category(answers, s, list(CATEGORIES)) for s in range(150)]
    assert everything.count("gutshot") > 3 * 150 / len(CATEGORIES)
    some = {pick_practice_category(answers, s, ["overpair", "top_pair"]) for s in range(30)}
    assert some == {"overpair", "top_pair"}
