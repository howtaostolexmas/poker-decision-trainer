"""Pot odds and EV, assuming no further betting after the call.

`pot` is the pot before villain's bet. EV is measured from the moment of the
decision, so EV(fold) = 0.
"""


def break_even_equity(pot: float, bet: float, call: float) -> float:
    return call / (pot + bet + call)


def ev_call(equity: float, pot: float, bet: float, call: float) -> float:
    return equity * (pot + bet + call) - call


def ev_lost(action: str, ev_of_call: float) -> float:
    """EV given up compared with the better of calling and folding."""
    chosen = ev_of_call if action == "call" else 0.0
    return max(ev_of_call, 0.0) - chosen
