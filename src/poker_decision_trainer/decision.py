"""Pot odds and EV, assuming no further betting after the call.

`pot` is the pot before villain's bet. EV is measured from the moment of the
decision, so EV(fold) = 0.
"""


def break_even_equity(pot: float, bet: float, call: float) -> float:
    return call / (pot + bet + call)


def ev_call(equity: float, pot: float, bet: float, call: float) -> float:
    return equity * (pot + bet + call) - call
