"""Random heads-up questions, reproducible from (category, seed)."""

import random
from dataclasses import dataclass

import eval7

from .decision import break_even_equity, ev_call
from .equity import calculate_equity
from .villain import (
    VILLAINS,
    Villain,
    has_flush_draw,
    made_hand,
    pair_rank,
    villain_range,
)

CATEGORIES = {
    "flush_draw": "Flush draw, no pair and no straight draw",
    "straight_draw": "Straight draw with two completing ranks, no pair",
    "gutshot": "Straight draw with one completing rank, no pair",
    "overcards": "Two cards above the board, no pair and no draw",
    "weak_pair": "One hole card pairs a board card below the top one, no draw",
    "top_pair": "One hole card pairs the top board card, no draw",
    "overpair": "Pocket pair above every board card, no draw",
    "small_pair": "Pocket pair 22-88 with a higher card on the board, no draw",
}

EIGHT = 6  # eval7 ranks run from 0 (deuce) to 12 (ace)

POTS = range(40, 201, 20)
BET_FRACTIONS = (0.25, 0.5, 0.75, 1, 1.5, 2)

# Gap between equity and break-even. Below MIN_GAP the choice hardly matters, so
# those spots are skipped.
MIN_GAP = 0.01
NEAR_GAP = 0.06
NEAR_SHARE = 0.5
CALL_SHARE = 0.5

# A quick simulation skips spots that clearly cannot fit, which saves most of the
# work. The slack is over 3 standard errors, so spots that fit are rarely skipped.
SCREEN_TRIALS = 1_000
SCREEN_SLACK = 0.05


@dataclass(frozen=True)
class Question:
    category: str
    seed: int
    hero: str
    board: str
    pot: int
    bet: int  # also the amount to call
    villain: Villain
    villain_range: str
    equity: float
    break_even: float
    ev_call: float

    @property
    def correct_action(self) -> str:
        return "call" if self.ev_call > 0 else "fold"

    @property
    def is_near(self) -> bool:
        return abs(self.equity - self.break_even) <= NEAR_GAP


def generate_question(category: str, seed: int) -> Question:
    """Build one question; the same category and seed always give the same one."""
    if category not in CATEGORIES:
        raise ValueError(f"Unknown category {category!r}")
    rng = random.Random(f"{category}:{seed}")
    # Fix the kind of question first, then redraw spots until one fits.
    want_call = rng.random() < CALL_SHARE
    want_near = rng.random() < NEAR_SHARE

    while True:
        hero, board = _deal(category, rng)
        villain = rng.choice(VILLAINS)
        range_text = villain_range(villain, hero, board)
        rough = calculate_equity(
            hero,
            range_text,
            board,
            method="monte_carlo",
            trials=SCREEN_TRIALS,
            seed=rng.getrandbits(32),
        )
        if not _fitting_bets(rough.equity, want_call, want_near, SCREEN_SLACK):
            continue

        equity = calculate_equity(hero, range_text, board).equity  # exact
        bets = _fitting_bets(equity, want_call, want_near)
        if bets:
            break

    pot = rng.choice(POTS)
    bet = round(pot * rng.choice(bets))
    return Question(
        category=category,
        seed=seed,
        hero=hero,
        board=board,
        pot=pot,
        bet=bet,
        villain=villain,
        villain_range=range_text,
        equity=equity,
        break_even=break_even_equity(pot, bet, bet),
        ev_call=ev_call(equity, pot, bet, bet),
    )


def _fitting_bets(
    equity: float, want_call: bool, want_near: bool, slack: float = 0.0
) -> list[float]:
    """Bet sizes that turn this equity into the wanted kind of question."""
    low, high = (MIN_GAP, NEAR_GAP) if want_near else (NEAR_GAP, 1.0)
    sign = 1 if want_call else -1
    return [
        fraction
        for fraction in BET_FRACTIONS
        if low - slack
        <= sign * (equity - break_even_equity(1, fraction, fraction))
        <= high + slack
    ]


def _deal(category: str, rng: random.Random) -> tuple[str, str]:
    """Deal random cards until they belong to the category."""
    deck = list(eval7.Deck().cards)
    while True:
        cards = rng.sample(deck, 2 + rng.choice((3, 4)))  # flop or turn
        hole, board = cards[:2], cards[2:]
        if classify(hole, board) == category:
            return _text(hole), _text(board)


def classify(hole: list[eval7.Card], board: list[eval7.Card]) -> str | None:
    """Return the single category this spot belongs to, or None if unused."""
    board_ranks = {card.rank for card in board}
    if len(board_ranks) < len(board):
        return None

    made = made_hand(hole, board)
    flush_draw = has_flush_draw(hole, board)
    straight_ranks = completing_ranks(hole, board)
    if made == "High Card":
        if flush_draw:
            return "flush_draw" if not straight_ranks else None
        if straight_ranks:
            return "straight_draw" if straight_ranks >= 2 else "gutshot"
        if min(card.rank for card in hole) > max(board_ranks):
            return "overcards"
        return None
    if made == "Pair" and not flush_draw and not straight_ranks:
        rank, top = pair_rank(hole, board), max(board_ranks)
        if hole[0].rank == hole[1].rank:
            if rank > top:
                return "overpair"
            return "small_pair" if rank <= EIGHT else None
        return "top_pair" if rank == top else "weak_pair"
    return None


def completing_ranks(hole: list[eval7.Card], board: list[eval7.Card]) -> int:
    """Count ranks that would give hero a straight the board does not make alone."""
    board_ranks = {card.rank for card in board}
    all_ranks = board_ranks | {card.rank for card in hole}
    return sum(
        _has_straight(all_ranks | {rank}) and not _has_straight(board_ranks | {rank})
        for rank in range(13)
    )


def _has_straight(ranks: set[int]) -> bool:
    if 12 in ranks:
        ranks = ranks | {-1}  # the ace also plays low
    return any(all(low + i in ranks for i in range(5)) for low in range(-1, 9))


def _text(cards: list[eval7.Card]) -> str:
    return " ".join(str(card) for card in cards)
