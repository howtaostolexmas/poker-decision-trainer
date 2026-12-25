from collections import Counter

import pytest

from poker_decision_trainer import experiment
from poker_decision_trainer.experiment import (
    FIRST_TEST_SEED,
    TEST_SIZE,
    assign,
    effect,
    progress,
    test_schedule as schedule,  # renamed so pytest does not collect it
)
from poker_decision_trainer.questions import CATEGORIES, generate_question
from poker_decision_trainer.quiz import save_answer

NAMES = list(CATEGORIES)


def row(category, error=0.1, lost=0.0):
    return {
        "category": category,
        "equity": 0.5,
        "equity_guess": 0.5 + error,
        "ev_lost": lost,
        "pot": 1,
        "correct": 1,
        "confidence": 0.7,
    }


# EV loss rises in the order of NAMES, so neighbours form the pairs.
PRE = [row(name, error=0.2, lost=i / 10) for i, name in enumerate(NAMES)]


def test_both_tests_have_the_same_mix_and_no_shared_question():
    pre, post = schedule("pre"), schedule("post")
    mix = Counter(category for category, _ in pre)
    assert mix == Counter(category for category, _ in post)
    assert sum(mix.values()) == TEST_SIZE
    assert set(mix.values()) == {12, 13}
    questions = [generate_question(*key) for key in pre + post]
    spots = {(frozenset(q.hero.split()), frozenset(q.board.split())) for q in questions}
    assert len(spots) == 2 * TEST_SIZE


def test_pairs_are_neighbours_in_ev_loss_and_split_into_two_groups():
    pairs = assign(PRE)
    assert [{p.practised, p.control} for p in pairs] == [
        set(NAMES[i : i + 2]) for i in range(0, 8, 2)
    ]
    assert assign(PRE) == pairs


def test_draw_ignores_which_of_a_pair_did_worse():
    swapped = [row(name, lost=(i ^ 1) / 10) for i, name in enumerate(NAMES)]
    assert assign(swapped) == assign(PRE)


def test_effect_matches_hand_calculation():
    pairs = assign(PRE)
    gains = dict(zip([p.practised for p in pairs], [0.02, 0.04, 0.06, 0.08]))
    post = [row(name, error=0.2 - 0.01 - gains.get(name, 0)) for name in NAMES]
    result = effect(PRE, post, "equity_error")
    # The 0.01 that every category gained cancels out.
    assert result.by_pair == pytest.approx([0.02, 0.04, 0.06, 0.08])
    assert result.mean == pytest.approx(0.05)
    margin = 3.18245 * 0.0258199 / 2  # t(3) * SD / sqrt(4)
    assert (result.low, result.high) == pytest.approx(
        (0.05 - margin, 0.05 + margin), abs=1e-6
    )


def test_stages_follow_the_saved_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(experiment, "TEST_SIZE", 8)
    monkeypatch.setattr(experiment, "PRACTICE_SIZE", 6)
    db = tmp_path / "answers.db"

    def answer(question, mode):
        save_answer(
            db, mode, question, equity_guess=0.5, action="call", confidence=0.5, seconds=1
        )

    # Free practice before the pre-test does not count towards the 6.
    answer(generate_question("gutshot", 0), "practice")
    seen = []
    while (now := progress(db)).stage != "done":
        question = experiment.next_question(db, now)
        assert experiment.next_question(db, now) == question
        answer(question, "practice" if now.stage == "practice" else "test")
        seen.append((now.stage, question))
    assert [stage for stage, _ in seen] == ["pre"] * 8 + ["practice"] * 6 + ["post"] * 8

    now = progress(db)
    practised = {pair.practised for pair in assign(now.pre)}
    assert {q.category for stage, q in seen if stage == "practice"} <= practised
    assert min(a["seed"] for a in now.post) == FIRST_TEST_SEED["post"]
    assert {a["category"] for a in now.pre} == set(CATEGORIES)
