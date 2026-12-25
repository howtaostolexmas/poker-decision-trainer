import pytest

from poker_decision_trainer.equity import (
    calculate_equity,
    parse_cards,
    villain_combos,
)


def test_aces_beat_kings_about_82_percent():
    exact = calculate_equity("As Ah", "KdKc", method="exact")
    assert exact.n == 1_712_304  # C(48, 5) boards
    assert exact.equity == pytest.approx(0.82, abs=0.01)

    simulated = calculate_equity("As Ah", "KdKc")
    assert simulated.method == "monte_carlo"
    assert abs(simulated.equity - exact.equity) < 4 * simulated.standard_error


def test_flush_draw_matches_hand_count():
    # Only the 9 remaining hearts win, out of 44 unseen river cards.
    result = calculate_equity("Th 9h", "AsAd", "2h 5h Kc 7s")
    assert (result.method, result.n) == ("exact", 44)
    assert result.equity == pytest.approx(9 / 44)


def test_tie_counts_as_half():
    result = calculate_equity("2c 3d", "44", "As Ks Qs Js Ts")
    assert (result.win, result.tie, result.equity) == (0, 1, 0.5)


@pytest.mark.parametrize(
    "hero, villain_range, board",
    [
        ("Ah 9h", "TT+, AQ+, KQs", "Kh 7h 2c"),
        ("8s 8d", "AK, AQ, KQ, JJ+", "Jc 6h 3d"),
        ("Ac Jd", "22+, A2s+, KTs+, QJ", "Jh 9s 4c 4d"),
    ],
)
def test_monte_carlo_agrees_with_exact(hero, villain_range, board):
    exact = calculate_equity(hero, villain_range, board)
    simulated = calculate_equity(hero, villain_range, board, method="monte_carlo")
    assert abs(simulated.equity - exact.equity) < 4 * simulated.standard_error


def test_standard_error_has_right_size():
    # About 95% of independent runs should land within 1.96 standard errors.
    spot = ("Ah 9h", "TT+, AQ+, KQs", "Kh 7h 2c")
    truth = calculate_equity(*spot).equity
    runs = [
        calculate_equity(*spot, method="monte_carlo", trials=1_000, seed=seed)
        for seed in range(400)
    ]
    covered = sum(abs(r.equity - truth) < 1.96 * r.standard_error for r in runs)
    assert 0.92 <= covered / len(runs) <= 0.98


def test_same_seed_gives_same_result():
    first = calculate_equity("Qs Qh", "AK", trials=1_000, seed=7)
    assert first == calculate_equity("Qs Qh", "AK", trials=1_000, seed=7)
    assert first != calculate_equity("Qs Qh", "AK", trials=1_000, seed=8)


def test_seen_cards_are_removed_from_range():
    assert len(villain_combos("AA", [])) == 6
    assert len(villain_combos("AA", parse_cards("As"))) == 3
    assert len(villain_combos("AA", parse_cards("As Kd Ah 7c 2d"))) == 1
    assert len(villain_combos("AK", parse_cards("As Kd"))) == 9


def test_overlapping_range_parts_count_once():
    assert len(villain_combos("AA, KK+", [])) == 12


@pytest.mark.parametrize(
    "hero, villain_range, board",
    [
        ("As", "KK", ""),
        ("As Ah", "KK", "2c 3d"),
        ("As As", "KK", ""),
        ("As Ah", "KK", "As 3d 4c"),
        ("As Ah", "AA", "Ad 3d 4c"),
        ("As Ah", "50%(KK)", ""),
    ],
)
def test_invalid_input_is_rejected(hero, villain_range, board):
    with pytest.raises(ValueError):
        calculate_equity(hero, villain_range, board)
