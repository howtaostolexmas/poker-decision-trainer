"""Print the planned analysis (ANALYSIS_PLAN.md) once the post-test is complete.

Run with: uv run python scripts/analyse_experiment.py
"""

from pathlib import Path
from statistics import mean

from poker_decision_trainer.experiment import OUTCOMES, assign, effect, progress

DB = Path(__file__).parent.parent / "data" / "answers.db"


def main() -> None:
    now = progress(DB)
    if now.stage != "done":
        raise SystemExit("The experiment is not finished, so no results are shown.")
    pairs = assign(now.pre)
    groups = {
        "practised": {pair.practised for pair in pairs},
        "control": {pair.control for pair in pairs},
    }
    print("Pairs (practised / control):")
    for pair in pairs:
        print(f"  {pair.practised} / {pair.control}")
    for i, (outcome, value) in enumerate(OUTCOMES.items()):
        print(f"\n{outcome} ({'primary' if i == 0 else 'secondary'}, lower is better)")
        for group, names in groups.items():
            before, after = (
                mean(
                    mean(value(a) for a in answers if a["category"] == name)
                    for name in names
                )
                for answers in (now.pre, now.post)
            )
            print(f"  {group}: {before:.3f} before, {after:.3f} after")
        e = effect(now.pre, now.post, outcome)
        print(f"  extra improvement by pair: {[round(d, 3) for d in e.by_pair]}")
        print(f"  mean {e.mean:+.3f}, 95% CI {e.low:+.3f} to {e.high:+.3f}")


if __name__ == "__main__":
    main()
