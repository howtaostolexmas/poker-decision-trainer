"""How often is a guess right if it uses only the bet size and villain type?

Learns the more common correct action for each (bet / pot, villain) pair on half
of the questions and scores it on the other half, so luck does not inflate it.
Run with: uv run python scripts/measure_baseline.py   (takes a few minutes)
"""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from poker_decision_trainer.questions import CATEGORIES, generate_question

FIRST_SEED = 5_000_000  # away from the seeds used by the trainer
PER_CATEGORY = 500


def summarise(key: tuple[str, int]) -> tuple:
    question = generate_question(*key)
    cue = (round(question.bet / question.pot, 2), question.villain.name)
    return cue, question.correct_action


def main() -> None:
    keys = [
        (category, FIRST_SEED + i)
        for i in range(PER_CATEGORY)
        for category in CATEGORIES
    ]
    with ProcessPoolExecutor() as pool:
        spots = list(pool.map(summarise, keys, chunksize=20))

    half = len(spots) // 2
    seen = defaultdict(Counter)
    for cue, action in spots[:half]:
        seen[cue][action] += 1
    rule = {cue: actions.most_common(1)[0][0] for cue, actions in seen.items()}
    hits = sum(rule.get(cue, "fold") == action for cue, action in spots[half:])
    n = len(spots) - half
    print(f"Cue-only guess: {hits / n:.1%} correct on {n} questions")
    calls = sum(action == "call" for _, action in spots) / len(spots)
    print(f"Questions where calling is right: {calls:.1%}")


if __name__ == "__main__":
    main()
