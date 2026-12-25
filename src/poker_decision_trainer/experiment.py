"""The training experiment: pre-test, practice on half the categories, post-test.

ANALYSIS_PLAN.md explains the design. Nothing here may change once the pre-test
has started. The current stage is worked out from the saved answers.
"""

import random
from collections.abc import Callable
from dataclasses import dataclass
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from scipy.stats import t

from .questions import CATEGORIES, Question, generate_question
from .quiz import FIRST_PRACTICE_SEED, load_answers, pick_practice_category

TEST_SIZE = 100
PRACTICE_SIZE = 300
FIRST_TEST_SEED = {"pre": 2_000_000, "post": 3_000_000}
ASSIGNMENT_SEED = 20261226

# Lower is better for every outcome. The first one is the primary outcome.
OUTCOMES: dict[str, Callable[[dict], float]] = {
    "equity_error": lambda a: abs(a["equity_guess"] - a["equity"]),
    "ev_lost": lambda a: a["ev_lost"] / a["pot"],
    "wrong_decision": lambda a: 1 - a["correct"],
    "brier": lambda a: (a["confidence"] - a["correct"]) ** 2,
}


@dataclass(frozen=True)
class Pair:
    practised: str
    control: str


@dataclass(frozen=True)
class Progress:
    stage: str  # "pre", "practice", "post" or "done"
    answered: int  # within the stage
    pre: list[dict]
    practice: list[dict]  # practice answers given after the pre-test
    post: list[dict]

    @property
    def started(self) -> bool:
        return bool(self.pre)

    @property
    def running(self) -> bool:
        return self.started and self.stage != "done"


@dataclass(frozen=True)
class Effect:
    """How much more practised categories improved than their paired controls."""

    by_pair: list[float]
    mean: float
    low: float  # 95% confidence interval
    high: float


def test_schedule(test: str) -> list[tuple[str, int]]:
    """Category and seed of each question. Both tests have the same category mix."""
    names = list(CATEGORIES)
    each, extra = divmod(TEST_SIZE, len(names))
    # 100 does not divide by 8, so four categories get one more question.
    mix = names * each + random.Random("extra").sample(names, extra)
    random.Random(f"order:{test}").shuffle(mix)
    first = FIRST_TEST_SEED[test]
    return [(category, first + i) for i, category in enumerate(mix)]


def progress(db: Path) -> Progress:
    tests = load_answers(db, "test")
    pre, post = (
        [a for a in tests if first <= a["seed"] < first + TEST_SIZE]
        for first in FIRST_TEST_SEED.values()
    )
    practice = []
    if len(pre) < TEST_SIZE:
        stage, answered = "pre", len(pre)
    else:
        pre_test_end = max(a["id"] for a in pre)
        later = [a for a in load_answers(db, "practice") if a["id"] > pre_test_end]
        practice = later[:PRACTICE_SIZE]
        if len(practice) < PRACTICE_SIZE:
            stage, answered = "practice", len(practice)
        elif len(post) < TEST_SIZE:
            stage, answered = "post", len(post)
        else:
            stage, answered = "done", 0
    return Progress(stage, answered, pre, practice, post)


def next_question(db: Path, now: Progress) -> Question:
    """Next question of the current stage; `now.stage` must not be "done"."""
    if now.stage in FIRST_TEST_SEED:
        return generate_question(*test_schedule(now.stage)[now.answered])
    answers = load_answers(db, "practice")
    seed = FIRST_PRACTICE_SEED + len(answers)
    practised = [pair.practised for pair in assign(now.pre)]
    return generate_question(pick_practice_category(answers, seed, practised), seed)


def assign(pre: list[dict]) -> list[Pair]:
    """Pair categories with similar pre-test EV loss, then draw one of each pair."""
    loss = {name: _category_mean(pre, name, "ev_lost") for name in CATEGORIES}
    ranked = sorted(CATEGORIES, key=lambda name: (loss[name], name))
    rng = random.Random(ASSIGNMENT_SEED)
    pairs = []
    for i in range(0, len(ranked), 2):
        # Sorted by name, so the draw does not depend on which one did worse.
        control, practised = rng.sample(sorted(ranked[i : i + 2]), 2)
        pairs.append(Pair(practised, control))
    return pairs


def effect(pre: list[dict], post: list[dict], outcome: str) -> Effect:
    """Paired comparison with a t interval over the category pairs."""

    def improvement(category: str) -> float:
        before = _category_mean(pre, category, outcome)
        return before - _category_mean(post, category, outcome)

    differences = [
        improvement(pair.practised) - improvement(pair.control) for pair in assign(pre)
    ]
    n, centre = len(differences), mean(differences)
    margin = float(t.ppf(0.975, n - 1)) * stdev(differences) / sqrt(n)
    return Effect(differences, centre, centre - margin, centre + margin)


def _category_mean(answers: list[dict], category: str, outcome: str) -> float:
    return mean(OUTCOMES[outcome](a) for a in answers if a["category"] == category)
