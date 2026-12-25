"""Assumed villain ranges.

These are simple assumptions made for training. They are not GTO ranges and do
not describe how any real opponent plays.
"""

from dataclasses import dataclass

import eval7

from .equity import parse_cards, villain_combos

# Hands villain is assumed to bring to the flop in every question.
STARTING_RANGE = (
    "22+, A2s+, K9s+, Q9s+, J9s+, T8s+, 97s+, 86s+, 75s+, 64s+, 54s, "
    "ATo+, KTo+, QTo+, JTo"
)


@dataclass(frozen=True)
class Villain:
    name: str
    description: str


VILLAINS = (
    Villain("any", "any hand in the starting range"),
    Villain(
        "pair_or_draw",
        "hands in the starting range with a pair or better, or a flush draw",
    ),
    Villain(
        "top_pair_plus",
        "hands in the starting range with top pair or better",
    ),
)


def villain_range(villain: Villain, hero: str, board: str) -> str:
    """List villain's possible hands as range text, without any seen card."""
    board_cards = parse_cards(board)
    combos = villain_combos(STARTING_RANGE, parse_cards(hero) + board_cards)
    kept = [c for c in combos if _bets(villain.name, list(c), board_cards)]
    return ", ".join(f"{a}{b}" for a, b in kept)


def _bets(name: str, hole: list[eval7.Card], board: list[eval7.Card]) -> bool:
    if name == "any":
        return True
    made = made_hand(hole, board)
    if name == "pair_or_draw":
        return made != "High Card" or has_flush_draw(hole, board)
    if name == "top_pair_plus":
        return made not in ("High Card", "Pair") or (
            made == "Pair" and pair_rank(hole, board) >= max(c.rank for c in board)
        )
    raise ValueError(f"Unknown villain {name!r}")


# The helpers below assume a flop or turn with no pair on the board, so any
# pair or better must use at least one hole card.


def made_hand(hole: list[eval7.Card], board: list[eval7.Card]) -> str:
    return eval7.handtype(eval7.evaluate(hole + board))


def pair_rank(hole: list[eval7.Card], board: list[eval7.Card]) -> int:
    """Rank of the pair in a one-pair hand."""
    if hole[0].rank == hole[1].rank:
        return hole[0].rank
    board_ranks = {card.rank for card in board}
    return next(card.rank for card in hole if card.rank in board_ranks)


def has_flush_draw(hole: list[eval7.Card], board: list[eval7.Card]) -> bool:
    """Two suited hole cards with exactly two more of that suit on the board."""
    suit = hole[0].suit
    return hole[1].suit == suit and sum(card.suit == suit for card in board) == 2
