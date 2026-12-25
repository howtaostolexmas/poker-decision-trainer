import pytest

from poker_decision_trainer.questions import CATEGORIES
from poker_decision_trainer.stats import (
    by_category,
    calibration,
    practice_weights,
    proportion,
    summarise,
)


def row(correct=1, confidence=0.8, guess=0.5, equity=0.5, ev_lost=0.0, category="gutshot"):
    return {
        "correct": correct,
        "confidence": confidence,
        "equity_guess": guess,
        "equity": equity,
        "ev_lost": ev_lost,
        "pot": 100,
        "category": category,
    }


def test_summary_matches_hand_calculation():
    s = summarise([row(1, 0.9, 0.6, 0.5), row(0, 0.6, 0.2, 0.5, ev_lost=20)])
    assert s.n == 2
    assert s.bias == pytest.approx(-0.1)  # (0.1 - 0.3) / 2
    assert s.rmse == pytest.approx(0.05**0.5)  # (0.01 + 0.09) / 2
    assert s.brier == pytest.approx(0.185)  # (0.1^2 + 0.6^2) / 2
    assert s.accuracy == 0.5
    assert s.ev_lost == pytest.approx(0.1)


def test_always_50_percent_gives_the_reference_brier_score():
    assert summarise([row(1, 0.5), row(0, 0.5)]).brier == 0.25


def test_proportion_is_the_beta_posterior():
    none = proportion([])
    assert (none.mean, none.low, none.high) == pytest.approx((0.5, 0.025, 0.975))
    # One success: posterior Beta(2, 1) has CDF x^2.
    one = proportion([row(1)])
    assert (one.mean, one.low, one.high) == pytest.approx(
        (2 / 3, 0.025**0.5, 0.975**0.5)
    )


def test_more_answers_narrow_the_interval():
    few, many = proportion([row(1), row(0)]), proportion([row(1), row(0)] * 20)
    assert many.high - many.low < few.high - few.low


def test_calibration_bins():
    bins = calibration([row(1, 0.5), row(0, 0.59), row(1, 0.7), row(1, 0.9), row(1, 1.0)])
    assert [b.observed.n for b in bins] == [2, 1, 2]
    assert [b.confidence for b in bins] == pytest.approx([0.545, 0.7, 0.95])


def test_weak_categories_are_practised_more_but_none_is_dropped():
    weak = [row(0, category="gutshot")] * 10
    strong = [row(1, category="top_pair")] * 10
    weights = practice_weights(weak + strong, list(CATEGORIES))
    assert set(weights) == set(CATEGORIES) == set(by_category([]))
    assert sum(weights.values()) == pytest.approx(1)
    assert weights["gutshot"] > weights["overpair"] > weights["top_pair"] > 0
