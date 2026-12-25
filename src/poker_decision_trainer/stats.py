"""Accuracy, calibration and weak spots, computed from saved answers.

Each answer is a row of the `answers` table, as a dict.
"""

from dataclasses import dataclass
from math import sqrt
from statistics import mean

from scipy.stats import beta

from .questions import CATEGORIES

# Accuracy from looking only at the bet size and villain type
# (scripts/measure_baseline.py). A fairer comparison than a coin flip.
CUE_ONLY_ACCURACY = 0.70
# Brier score from always answering 50%.
COIN_FLIP_BRIER = 0.25


@dataclass(frozen=True)
class Summary:
    n: int
    bias: float  # mean of guess - true equity
    rmse: float
    brier: float  # 0 is perfect
    accuracy: float
    ev_lost: float  # mean EV lost as a fraction of the pot before villain's bet


@dataclass(frozen=True)
class Proportion:
    """Beta-Binomial estimate of the chance of a correct decision."""

    n: int
    correct: int
    mean: float
    low: float  # 95% credible interval
    high: float


@dataclass(frozen=True)
class CalibrationBin:
    confidence: float  # mean stated confidence of the answers in the bin
    observed: Proportion


def summarise(answers: list[dict]) -> Summary:
    errors = [a["equity_guess"] - a["equity"] for a in answers]
    return Summary(
        n=len(answers),
        bias=mean(errors),
        rmse=sqrt(mean(e**2 for e in errors)),
        brier=mean((a["confidence"] - a["correct"]) ** 2 for a in answers),
        accuracy=mean(a["correct"] for a in answers),
        ev_lost=mean(a["ev_lost"] / a["pot"] for a in answers),
    )


def proportion(answers: list[dict]) -> Proportion:
    """Uniform Beta(1, 1) prior, so the posterior is Beta(1 + right, 1 + wrong)."""
    n = len(answers)
    correct = sum(a["correct"] for a in answers)
    a, b = 1 + correct, 1 + n - correct
    low, high = beta.ppf([0.025, 0.975], a, b)
    return Proportion(n, correct, a / (a + b), float(low), float(high))


def by_category(answers: list[dict]) -> dict[str, Proportion]:
    return {
        category: proportion([a for a in answers if a["category"] == category])
        for category in CATEGORIES
    }


def calibration(answers: list[dict]) -> list[CalibrationBin]:
    """Group answers by confidence: 50-59%, 60-69%, ..., 90-100%."""
    bins = {}
    for answer in answers:
        percent = round(answer["confidence"] * 100)
        bins.setdefault(min(percent // 10, 9), []).append(answer)
    return [
        CalibrationBin(mean(a["confidence"] for a in group), proportion(group))
        for _, group in sorted(bins.items())
    ]


def practice_weights(answers: list[dict], allowed: list[str]) -> dict[str, float]:
    """Chance that each allowed category comes next, proportional to its error rate.

    The posterior mean is never 0 or 1, so every category keeps coming up.
    """
    estimates = by_category(answers)
    errors = {name: 1 - estimates[name].mean for name in allowed}
    total = sum(errors.values())
    return {name: error / total for name, error in errors.items()}
