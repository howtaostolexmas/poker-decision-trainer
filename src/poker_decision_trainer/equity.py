"""Heads-up Texas Hold'em equity of a known hand against an assumed range.

Equity = P(win) + P(tie) / 2, assuming both players see the river and every
villain combo that is still possible is equally likely.
"""

import random
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations
from math import sqrt

import eval7

DEFAULT_TRIALS = 100_000


@dataclass(frozen=True)
class EquityResult:
    equity: float
    win: float
    tie: float
    standard_error: float  # 0 for exact results
    method: str  # "exact" or "monte_carlo"
    n: int  # showdowns enumerated or simulated


def parse_cards(text: str) -> list[eval7.Card]:
    """Parse cards separated by spaces, e.g. "As Kd"."""
    return [eval7.Card(card) for card in text.split()]


def villain_combos(range_text: str, seen: list[eval7.Card]) -> list[tuple]:
    """Expand a range such as "TT+, AQs+" and drop combos that use a seen card."""
    seen_mask = _mask(seen)
    combos = [
        cards for mask, cards in _parse_range(range_text) if not mask & seen_mask
    ]
    if not combos:
        raise ValueError(f"No possible villain hand in range {range_text!r}")
    return combos


@lru_cache(maxsize=256)  # parsing is slow and the same ranges come up repeatedly
def _parse_range(range_text: str) -> tuple:
    combos = {}
    for cards, weight in eval7.HandRange(range_text):
        if weight != 1:
            raise ValueError("Weighted ranges are not supported")
        combos[_mask(cards)] = cards  # keyed by mask so overlapping parts count once
    return tuple(combos.items())


def calculate_equity(
    hero: str,
    villain_range: str,
    board: str = "",
    *,
    method: str | None = None,
    trials: int = DEFAULT_TRIALS,
    seed: int = 0,
) -> EquityResult:
    """Return hero's equity.

    By default every runout is enumerated once a flop is out (about a second at
    worst) and Monte Carlo is used before the flop. Pass method="exact" or
    method="monte_carlo" to override. `trials` and `seed` only affect Monte Carlo.
    """
    hero_cards, board_cards = parse_cards(hero), parse_cards(board)
    seen = hero_cards + board_cards
    if len(hero_cards) != 2:
        raise ValueError("Hero needs exactly 2 cards")
    if len(board_cards) not in (0, 3, 4, 5):
        raise ValueError("Board needs 0, 3, 4 or 5 cards")
    if _mask(seen).bit_count() != len(seen):
        raise ValueError("The same card appears twice")

    combos = villain_combos(villain_range, seen)
    seen_mask = _mask(seen)
    deck = [card for card in eval7.Deck().cards if not card.mask & seen_mask]

    if method is None:
        method = "exact" if board_cards else "monte_carlo"
    if method == "exact":
        return _exact(hero_cards, board_cards, combos, deck)
    if method == "monte_carlo":
        return _monte_carlo(hero_cards, board_cards, combos, deck, trials, seed)
    raise ValueError(f"Unknown method {method!r}")


def _mask(cards) -> int:
    mask = 0
    for card in cards:
        mask |= card.mask
    return mask


def _exact(hero, board, combos, deck) -> EquityResult:
    villains = [(_mask(cards), list(cards)) for cards in combos]
    wins = ties = n = 0
    for runout in combinations(deck, 5 - len(board)):
        full_board = board + list(runout)
        runout_mask = _mask(runout)
        hero_score = eval7.evaluate(hero + full_board)
        for villain_mask, villain in villains:
            if villain_mask & runout_mask:
                continue
            villain_score = eval7.evaluate(villain + full_board)
            n += 1
            wins += hero_score > villain_score
            ties += hero_score == villain_score
    return EquityResult((wins + ties / 2) / n, wins / n, ties / n, 0.0, "exact", n)


def _monte_carlo(hero, board, combos, deck, trials, seed) -> EquityResult:
    if trials < 2:
        raise ValueError("Monte Carlo needs at least 2 trials")
    rng = random.Random(seed)
    missing = 5 - len(board)
    villains = [(_mask(cards), list(cards)) for cards in combos]
    wins = ties = 0
    for _ in range(trials):
        villain_mask, villain = rng.choice(villains)
        # Two spare cards cover the case where the draw hits villain's own cards.
        draw = rng.sample(deck, missing + 2)
        runout = [card for card in draw if not card.mask & villain_mask][:missing]
        full_board = board + runout
        hero_score = eval7.evaluate(hero + full_board)
        villain_score = eval7.evaluate(villain + full_board)
        wins += hero_score > villain_score
        ties += hero_score == villain_score

    win, tie = wins / trials, ties / trials
    equity = win + tie / 2
    # Each trial scores 1, 0.5 or 0, so E[X^2] = win + tie / 4.
    sample_variance = (win + tie / 4 - equity**2) * trials / (trials - 1)
    standard_error = sqrt(max(sample_variance, 0.0) / trials)
    return EquityResult(equity, win, tie, standard_error, "monte_carlo", trials)
