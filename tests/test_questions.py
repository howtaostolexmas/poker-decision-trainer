import pytest

from poker_decision_trainer.decision import break_even_equity
from poker_decision_trainer.equity import calculate_equity, parse_cards
from poker_decision_trainer.questions import (
    CATEGORIES,
    MIN_GAP,
    classify,
    generate_question,
)
from poker_decision_trainer.villain import VILLAINS, villain_range

SEEDS = range(15)


@pytest.fixture(scope="module", params=CATEGORIES)
def questions(request):
    return [generate_question(request.param, seed) for seed in SEEDS]


@pytest.mark.parametrize(
    "hero, board, category",
    [
        ("Ah 9h", "Kh 7h 2c", "flush_draw"),
        ("9c 8d", "7h 6s 2c", "straight_draw"),
        ("Jc 7d", "9h 8s 5c", "straight_draw"),  # double gutshot: 6 or T
        ("9c 8d", "7h 5s 2c", "gutshot"),
        ("Ac 2d", "3h 4s 9c", "gutshot"),  # ace plays low
        ("Ac Kd", "9h 6s 2c", "overcards"),
        ("Ac 9d", "Kh 9s 4c", "weak_pair"),
        ("Ac Kd", "Kh 9s 4c", "top_pair"),
        ("Qc Qd", "Jh 8s 3c", "overpair"),
        ("6c 6d", "Kh 9s 2c", "small_pair"),
        ("Jc Jd", "Kh 9s 2c", None),  # neither small nor an overpair
        ("Ah 9h", "9d 7h 2h", None),  # pair plus flush draw
        ("Ac Kd", "9h 9s 2c", None),  # paired board
        ("Ac 2d", "9h 8s 7c 6d", None),  # the open-ended draw is on the board
    ],
)
def test_classify(hero, board, category):
    assert classify(parse_cards(hero), parse_cards(board)) == category


def test_villain_ranges_follow_their_definitions():
    hero, board = "Ac Kd", "Qh 8h 3s"
    hands = {
        v.name: set(villain_range(v, hero, board).split(", ")) for v in VILLAINS
    }
    assert hands["top_pair_plus"] < hands["pair_or_draw"] < hands["any"]

    def holds(name, hand):
        return any(set(parse_cards(hand)) == set(_cards(h)) for h in hands[name])

    def _cards(hand):
        return parse_cards(f"{hand[:2]} {hand[2:]}")

    assert holds("top_pair_plus", "Qs Jd")  # top pair
    assert holds("top_pair_plus", "3c 3d")  # set
    assert not holds("top_pair_plus", "Js Jd")  # pair below the top card
    assert holds("pair_or_draw", "Js Jd")
    assert holds("pair_or_draw", "Ah 5h")  # flush draw
    assert not holds("pair_or_draw", "As 5s")
    assert holds("any", "As 5s")
    assert not holds("any", "7c 2d")  # outside the starting range
    assert not holds("any", "Ac Kc")  # hero holds these cards


def test_questions_are_consistent(questions):
    for q in questions:
        hero, board = parse_cards(q.hero), parse_cards(q.board)
        assert classify(hero, board) == q.category
        exact = calculate_equity(q.hero, q.villain_range, q.board)
        assert exact.method == "exact"
        assert q.equity == exact.equity
        assert q.break_even == break_even_equity(q.pot, q.bet, q.bet)
        assert abs(q.equity - q.break_even) >= MIN_GAP
        assert q.correct_action == ("call" if q.equity > q.break_even else "fold")


def test_each_category_mixes_calls_folds_and_near_spots(questions):
    assert {q.correct_action for q in questions} == {"call", "fold"}
    assert {q.is_near for q in questions} == {True, False}


def test_same_seed_gives_same_question(questions):
    first = questions[0]
    assert generate_question(first.category, first.seed) == first
    assert len({(q.hero, q.board) for q in questions}) == len(questions)


def test_known_question_does_not_change():
    # Fails if a code or library change would silently alter saved questions.
    q = generate_question("flush_draw", 0)
    assert (q.hero, q.board, q.pot, q.bet, q.villain.name) == (
        "Ad 2d",
        "9d Qs 8d",
        200,
        100,
        "any",
    )


def test_unknown_category_is_rejected():
    with pytest.raises(ValueError):
        generate_question("nope", 0)
