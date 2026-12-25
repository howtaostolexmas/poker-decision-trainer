import sqlite3
from datetime import datetime, timedelta

import pytest

from poker_decision_trainer import quiz
from poker_decision_trainer.decision import ev_lost
from poker_decision_trainer.quiz import count_answers, next_question, save_answer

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
    question = next_question(db, "practice")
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
    first = next_question(db, "practice")
    assert next_question(db, "practice") == first
    save_answer(db, "practice", first, **ANSWER)
    assert next_question(db, "practice") != first


def test_modes_are_counted_separately_and_use_different_seeds(db):
    practice, test = next_question(db, "practice"), next_question(db, "test")
    assert practice.seed != test.seed
    save_answer(db, "practice", practice, **ANSWER)
    assert (count_answers(db, "practice"), count_answers(db, "test")) == (1, 0)
    assert next_question(db, "test") == test


def test_same_question_cannot_be_stored_twice(db):
    question = next_question(db, "test")
    save_answer(db, "test", question, **ANSWER)
    with pytest.raises(sqlite3.IntegrityError):
        save_answer(db, "test", question, **ANSWER)
    assert count_answers(db, "test") == 1


def test_out_of_range_confidence_is_rejected(db):
    question = next_question(db, "test")
    with pytest.raises(sqlite3.IntegrityError):
        save_answer(db, "test", question, **ANSWER | {"confidence": 0.4})


def test_practice_favours_weak_categories_and_test_ignores_them(db, monkeypatch):
    # Record only the category, so no real questions have to be generated.
    monkeypatch.setattr(quiz, "generate_question", lambda category, seed: category)
    answers = [{"category": "gutshot", "correct": 0}] * 30
    answers += [{"category": c, "correct": 1} for c in quiz.CATEGORIES for _ in range(30)]
    drawn = {"practice": [], "test": []}
    for mode, categories in drawn.items():
        for extra in range(150):
            rows = answers + [{"category": "overpair", "correct": 1}] * extra
            monkeypatch.setattr(quiz, "load_answers", lambda db, mode, rows=rows: rows)
            categories.append(next_question(db, mode))
    assert drawn["practice"].count("gutshot") > 3 * drawn["test"].count("gutshot")
    assert set(drawn["practice"]) == set(quiz.CATEGORIES)
