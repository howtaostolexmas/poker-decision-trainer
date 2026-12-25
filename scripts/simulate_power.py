"""How large must an improvement be before the experiment can detect it?

Simulates players who guess true equity plus noise, then runs the real assignment
and analysis code on their answers. Practice shrinks the errors of the practised
categories by a given share and leaves the other categories unchanged.
Run with: uv run python scripts/simulate_power.py   (takes a few minutes)
"""

import random
from concurrent.futures import ProcessPoolExecutor
from math import exp
from statistics import mean, median

from poker_decision_trainer.decision import ev_lost
from poker_decision_trainer.experiment import assign, effect, test_schedule
from poker_decision_trainer.questions import CATEGORIES, generate_question

FIRST_SEED = 7_000_000  # away from the seeds used by the trainer
POOL = 200  # questions per category to draw from
RUNS = 2_000
TYPICAL_ERRORS = (0.10, 0.15, 0.20)  # SD of a guess around the true equity
REDUCTIONS = (0, 0.25, 0.5, 0.75, 0.9)
CATEGORY_BIAS = 0.05  # SD of a player's constant bias per category
CATEGORY_SPREAD = 0.2  # how much the typical error varies between categories
DRIFT = 0.1  # change in a category's error that has nothing to do with practice


def answer(question, bias: float, sd: float, rng: random.Random) -> dict:
    guess = min(max(question.equity + rng.gauss(bias, sd), 0), 1)
    action = "call" if guess > question.break_even else "fold"
    return {
        "category": question.category,
        "equity_guess": guess,
        "equity": question.equity,
        "pot": question.pot,
        "ev_lost": ev_lost(action, question.ev_call),
        "correct": action == question.correct_action,
        "confidence": 0.7,
    }


def simulate(args: tuple) -> list[str]:
    pool, sd, reduction = args
    rng = random.Random(f"{sd}:{reduction}")
    bias, spread, change = {}, {}, {}

    def take_test(test: str) -> list[dict]:
        questions = {name: rng.sample(pool[name], 13) for name in CATEGORIES}
        return [
            answer(
                questions[name].pop(),
                bias[name] * change[name],
                spread[name] * change[name],
                rng,
            )
            for name, _ in test_schedule(test)
        ]

    results = {name: [] for name in ("equity_error", "ev_lost")}
    for _ in range(RUNS):
        for name in CATEGORIES:
            bias[name] = rng.gauss(0, CATEGORY_BIAS)
            spread[name] = sd * exp(rng.gauss(0, CATEGORY_SPREAD))
            change[name] = 1
        pre = take_test("pre")
        practised = {pair.practised for pair in assign(pre)}
        for name in CATEGORIES:
            left = 1 - reduction if name in practised else 1
            change[name] = left * exp(rng.gauss(0, DRIFT))
        post = take_test("post")
        for name, found in results.items():
            found.append(effect(pre, post, name))

    rows = []
    for name, found in results.items():
        detected = mean(e.low > 0 for e in found)
        margin = median((e.high - e.low) / 2 for e in found)
        rows.append(
            f"{sd:.0%} | {reduction:.0%} | {name} | effect {mean(e.mean for e in found):.3f}"
            f" | detected {detected:.0%} | margin {margin:.3f}"
        )
    return rows


def main() -> None:
    keys = [(name, FIRST_SEED + i) for name in CATEGORIES for i in range(POOL)]
    with ProcessPoolExecutor() as workers:
        questions = list(workers.map(generate_question, *zip(*keys), chunksize=20))
        pool = {n: [q for q in questions if q.category == n] for n in CATEGORIES}
        settings = [(pool, sd, cut) for sd in TYPICAL_ERRORS for cut in REDUCTIONS]
        for rows in workers.map(simulate, settings):
            print("\n".join(rows))


if __name__ == "__main__":
    main()
