"""Numbers behind the worked solution shown after a practice answer.

Two views of the same question:
- groups: villain's range split by hand strength, with hero's exact equity
  against each part. The share-weighted average of these is the exact equity.
- a mental estimate from who is ahead now and how many cards change that,
  using the rule of 2 and 4.
"""

from collections import defaultdict
from dataclasses import dataclass
from statistics import mean

import eval7

from .equity import calculate_equity, parse_cards, villain_combos
from .questions import Question
from .villain import STARTING_RANGE, has_flush_draw, made_hand, pair_rank

GROUPS = ("two_pair_plus", "top_pair", "lower_pair", "flush_draw", "nothing")


@dataclass(frozen=True)
class Group:
    name: str
    share: float  # of villain's range
    equity: float  # hero's exact equity against this part
    hands: int
    wins: int  # hands hero beats now
    ties: int

    @property
    def losses(self) -> int:
        return self.hands - self.wins - self.ties


@dataclass(frozen=True)
class Explanation:
    groups: list[Group]
    starting_hands: int  # hands in the starting range before removing any
    seen: int  # of these, how many use a card that is already visible
    cards_to_come: int
    hands: int  # hands villain can hold here
    wins: int  # of these, how many hero beats now
    ties: int
    ahead: int  # wins + ties / 2 as a % of hands, to the nearest 5
    outs: dict[str, str]  # hand hero makes -> cards, for the usual outs
    hero_outs: int  # average number that work when hero is behind
    villain_outs: int  # average number that beat hero when hero is ahead
    behind_equity: int  # %
    ahead_equity: int  # %
    estimate: int  # %


def explain(question: Question) -> Explanation:
    hero, board = parse_cards(question.hero), parse_cards(question.board)
    combos = [parse_cards(f"{h[:2]} {h[2:]}") for h in question.villain_range.split(", ")]

    seen = {card.mask for card in hero + board}
    deck = [card for card in eval7.Deck().cards if card.mask not in seen]
    # Chance that hero is in front: 1, 0.5 for a tie, or 0.
    now = [_compare(hero, villain, board) for villain in combos]
    behind, ahead = [], []
    works = defaultdict(list)  # next card -> results against hands now in front
    for villain, result in zip(combos, now):
        if result == 0.5:
            continue
        held = {card.mask for card in villain}
        after = {
            card: _compare(hero, villain, board + [card])
            for card in deck
            if card.mask not in held
        }
        if result == 0:
            behind.append(sum(after.values()))
            for card, value in after.items():
                works[str(card)].append(value)
        else:
            ahead.append(len(after) - sum(after.values()))

    outs = defaultdict(list)
    for card in deck:
        results = works.get(str(card))
        if results and mean(results) > 0.5:
            outs[made_hand(hero, board + [card])].append(str(card))

    everything = villain_combos(STARTING_RANGE, [])
    to_come = 5 - len(board)
    hero_outs = round(mean(behind)) if behind else 0
    villain_outs = round(mean(ahead)) if ahead else 0
    share = 5 * round(mean(now) * 20)
    behind_equity = rule_of_2_and_4(hero_outs, to_come)
    ahead_equity = 100 - rule_of_2_and_4(villain_outs, to_come)
    return Explanation(
        groups=_groups(question, combos, now, board),
        starting_hands=len(everything),
        seen=len(everything) - len(villain_combos(STARTING_RANGE, hero + board)),
        cards_to_come=to_come,
        hands=len(now),
        wins=now.count(1),
        ties=now.count(0.5),
        ahead=share,
        outs={hand: " ".join(cards) for hand, cards in outs.items()},
        hero_outs=hero_outs,
        villain_outs=villain_outs,
        behind_equity=behind_equity,
        ahead_equity=ahead_equity,
        estimate=round((share * ahead_equity + (100 - share) * behind_equity) / 100),
    )


def rule_of_2_and_4(outs: int, cards_to_come: int) -> int:
    """Rough % chance to hit; x4 overshoots above 8 outs, so trim the excess."""
    if cards_to_come == 1:
        return 2 * outs
    return 4 * outs - max(outs - 8, 0)


def _compare(hero, villain, board) -> float:
    a, b = eval7.evaluate(hero + board), eval7.evaluate(villain + board)
    return (a > b) + (a == b) / 2


def _groups(question: Question, combos, now, board) -> list[Group]:
    members, results = defaultdict(list), defaultdict(list)
    for hole, result in zip(combos, now):
        name = _group(hole, board)
        members[name].append(f"{hole[0]}{hole[1]}")
        results[name].append(result)
    return [
        Group(
            name=name,
            share=len(members[name]) / len(combos),
            equity=calculate_equity(
                question.hero, ", ".join(members[name]), question.board
            ).equity,
            hands=len(members[name]),
            wins=results[name].count(1),
            ties=results[name].count(0.5),
        )
        for name in GROUPS
        if name in members
    ]


def _group(hole, board) -> str:
    made = made_hand(hole, board)
    if made == "Pair":
        top = max(card.rank for card in board)
        return "top_pair" if pair_rank(hole, board) >= top else "lower_pair"
    if made != "High Card":
        return "two_pair_plus"
    return "flush_draw" if has_flush_draw(hole, board) else "nothing"
