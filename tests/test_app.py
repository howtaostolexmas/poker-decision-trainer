from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from poker_decision_trainer.quiz import count_answers, next_question, save_answer

APP = Path(__file__).parent.parent / "app.py"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "answers.db"
    monkeypatch.setenv("TRAINER_DB", str(path))
    return path


def start(mode="practice"):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    if mode == "test":
        app.sidebar.radio[0].set_value("test").run()
    assert not app.exception
    return app


def answer(app, action="call"):
    app.number_input[0].set_value(40)
    app.main.radio[0].set_value(action)
    app.number_input[1].set_value(70)
    app.main.button[0].click().run()
    assert not app.exception
    return app


def labels(app):
    return [metric.label for metric in app.metric]


def test_practice_shows_feedback_then_the_next_question(db):
    app = start()
    question = next_question(db, "practice")
    assert "Equity จริง" not in labels(app)
    answer(app, question.correct_action)
    assert count_answers(db, "practice") == 1
    assert {"Equity จริง", "จุดคุ้มทุน", "EV ที่เสียไป"} <= set(labels(app))
    assert len(app.success) == 1
    assert any("วิธีคำนวณ" in block.value for block in app.markdown)

    app.main.button[0].click().run()
    assert "Equity จริง" not in labels(app)
    assert app.number_input[0].value is None
    assert app.session_state.question == next_question(db, "practice")


def test_wrong_decision_is_reported(db):
    app = start()
    wrong = {"call": "fold", "fold": "call"}
    answer(app, wrong[next_question(db, "practice").correct_action])
    assert len(app.error) == 1


def test_test_mode_gives_no_feedback(db):
    app = answer(start("test"))
    assert count_answers(db, "test") == 1
    assert "Equity จริง" not in labels(app)
    assert not app.success and not app.error
    assert not any("วิธีคำนวณ" in block.value for block in app.markdown)
    assert app.session_state.question == next_question(db, "test")


def test_incomplete_answer_is_not_saved(db):
    app = start()
    app.main.button[0].click().run()
    assert len(app.warning) == 1
    assert count_answers(db, "practice") == 0


def test_question_answered_in_another_window_is_not_saved_again(db):
    app = start()
    save_answer(
        db,
        "practice",
        next_question(db, "practice"),
        equity_guess=0.5,
        action="fold",
        confidence=0.5,
        seconds=1,
    )
    answer(app)
    assert count_answers(db, "practice") == 1
    assert len(app.warning) == 1
    assert app.session_state.question == next_question(db, "practice")


def test_stats_page_uses_practice_answers_only(db):
    app = answer(start("test"))
    app.sidebar.radio[0].set_value("stats").run()
    assert not app.exception
    assert not app.metric

    app.sidebar.radio[0].set_value("practice").run()
    answer(app)
    app.sidebar.radio[0].set_value("stats").run()
    assert not app.exception
    assert {"Bias", "RMSE", "Brier score"} <= set(labels(app))
    assert len(app.dataframe[0].value) == 8
