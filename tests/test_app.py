from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from poker_decision_trainer import experiment
from poker_decision_trainer.experiment import FIRST_TEST_SEED
from poker_decision_trainer.quiz import count_answers, next_question, save_answer

TRUE_EQUITY = "โอกาสชนะจริง (equity)"
APP = Path(__file__).parent.parent / "app.py"


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "answers.db"
    monkeypatch.setenv("TRAINER_DB", str(path))
    return path


def start(view="practice"):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    return switch(app, view)


def switch(app, view):
    app.sidebar.radio[0].set_value(view).run()
    assert not app.exception
    return app


def start_pre_test():
    app = start("experiment")
    app.checkbox[0].check().run()
    app.main.button[0].click().run()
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
    question = next_question(db)
    assert TRUE_EQUITY not in labels(app)
    answer(app, question.correct_action)
    assert count_answers(db, "practice") == 1
    assert {TRUE_EQUITY, "ต้องชนะอย่างน้อย", "เสียไปเฉลี่ย (EV)"} <= set(labels(app))
    assert len(app.success) == 1
    assert any("วิธีคิดข้อนี้" in block.value for block in app.markdown)

    app.main.button[0].click().run()
    assert TRUE_EQUITY not in labels(app)
    assert app.number_input[0].value is None
    assert app.session_state.question == next_question(db)


def test_wrong_decision_is_reported(db):
    app = start()
    wrong = {"call": "fold", "fold": "call"}
    answer(app, wrong[next_question(db).correct_action])
    assert len(app.error) == 1


def test_pre_test_needs_the_plan_confirmed(db):
    app = start("experiment")
    assert app.main.button[0].disabled
    assert not app.number_input


def test_pre_test_gives_no_feedback_and_closes_free_practice(db):
    app = answer(start_pre_test())
    assert count_answers(db, "test") == 1
    assert TRUE_EQUITY not in labels(app)
    assert not app.success and not app.error
    assert not any("วิธีคิดข้อนี้" in block.value for block in app.markdown)
    assert app.session_state.question.seed == FIRST_TEST_SEED["pre"] + 1

    switch(app, "practice")
    assert not app.number_input
    switch(app, "stats")
    assert not app.metric  # pre-test answers stay hidden


def test_last_practice_answer_shows_feedback_before_the_post_test(db, monkeypatch):
    monkeypatch.setattr(experiment, "TEST_SIZE", 8)
    monkeypatch.setattr(experiment, "PRACTICE_SIZE", 1)
    app = start_pre_test()
    for _ in range(8):
        answer(app)
    assert app.session_state.stage == "practice"
    answer(app)
    assert TRUE_EQUITY in labels(app)
    app.main.button[0].click().run()
    assert app.session_state.stage == "post"
    for _ in range(8):
        answer(app)
    assert experiment.progress(db).stage == "done"
    assert len(app.success) == 1 and not app.number_input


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
        next_question(db),
        equity_guess=0.5,
        action="fold",
        confidence=0.5,
        seconds=1,
    )
    answer(app)
    assert count_answers(db, "practice") == 1
    assert len(app.warning) == 1
    assert app.session_state.question == next_question(db)


def test_stats_page(db):
    app = answer(start())
    switch(app, "stats")
    for name in ("bias", "RMSE", "Brier score"):
        assert any(name in label for label in labels(app))
    assert len(app.dataframe[0].value) == 8
