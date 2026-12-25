import pytest

from poker_decision_trainer.decision import break_even_equity, ev_call


def test_worked_example():
    assert break_even_equity(pot=100, bet=50, call=50) == pytest.approx(0.25)
    assert ev_call(0.20, pot=100, bet=50, call=50) == pytest.approx(-10)


def test_calling_at_break_even_has_zero_ev():
    equity = break_even_equity(pot=80, bet=60, call=60)
    assert ev_call(equity, pot=80, bet=60, call=60) == pytest.approx(0)
