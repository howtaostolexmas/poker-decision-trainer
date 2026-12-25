import pytest

from poker_decision_trainer.explain import explain, rule_of_2_and_4
from poker_decision_trainer.questions import CATEGORIES, generate_question

QUESTIONS = [(category, seed) for category in CATEGORIES for seed in range(3)]


@pytest.mark.parametrize("category, seed", QUESTIONS)
def test_groups_average_to_exact_equity_and_estimate_is_close(category, seed):
    question = generate_question(category, seed)
    solution = explain(question)
    assert sum(g.share for g in solution.groups) == pytest.approx(1)
    average = sum(g.share * g.equity for g in solution.groups)
    assert average == pytest.approx(question.equity)
    assert solution.estimate / 100 == pytest.approx(question.equity, abs=0.1)


def test_outs_of_a_known_question():
    # Jd Ks on Qs 2h Tc 8h: any ace or nine makes a straight.
    solution = explain(generate_question("straight_draw", 2))
    straights = set(solution.outs["Straight"].split())
    assert straights == {r + s for r in "A9" for s in "cdhs"}
    assert solution.cards_to_come == 1
    assert (solution.wins, solution.ties, solution.hands) == (7, 1, 171)
    assert solution.ahead == 5


@pytest.mark.parametrize("outs, to_come, percent", [(9, 1, 18), (8, 2, 32), (12, 2, 44)])
def test_rule_of_2_and_4(outs, to_come, percent):
    assert rule_of_2_and_4(outs, to_come) == percent


def test_count_of_hands_for_a_known_question():
    # Tc Ad on Jc 3s Ks, where villain bets every hand in the starting range.
    question = generate_question("gutshot", 14)
    assert (question.hero, question.board) == ("Tc Ad", "Jc 3s Ks")
    solution = explain(question)
    assert (solution.starting_hands, solution.seen, solution.hands) == (326, 86, 240)
    # Hero has ace high: it beats 79 unpaired hands and ties with ace-ten.
    assert (solution.wins, solution.ties) == (79, 9)


@pytest.mark.parametrize("category, seed", QUESTIONS)
def test_group_counts_add_up(category, seed):
    solution = explain(generate_question(category, seed))
    for name in ("hands", "wins", "ties"):
        assert sum(getattr(g, name) for g in solution.groups) == getattr(solution, name)
    assert solution.starting_hands - solution.seen >= solution.hands
