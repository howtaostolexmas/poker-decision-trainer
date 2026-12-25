# Analysis plan: does practice improve my decisions?

Written on 26 December 2026, before the pre-test. After the pre-test starts, this
file and the code it names do not change. Any departure from the plan is listed in
the final report with its reason.

## Question

Do I improve more in hand categories that I practise than in similar categories
that I do not practise?

## Design

One participant (me) goes through three stages, in this order:

1. **Pre-test:** 100 questions, no feedback.
2. **Practice:** 300 questions from four of the eight categories, with the full
   solution after each answer.
3. **Post-test:** 100 new questions, no feedback.

- Both tests have the same category mix. 100 does not divide by 8, so four
  categories have 13 questions and four have 12, the same ones in both tests.
- Pre-test, post-test and practice use separate random seeds. The questions are
  fixed by code before the start.
- Practice draws weaker categories more often, but only among the four practised ones.
- Practice scores are never used to measure improvement, because practice questions
  are not drawn evenly.

### Choosing the practised categories

1. After the pre-test, rank the eight categories by mean EV lost per question, as a
   share of the pot. Ties are broken by category name.
2. Pair neighbours in the ranking: 1st with 2nd, 3rd with 4th, and so on.
3. In each pair, draw one category to practise. The other is its control. The draw
   uses Python's `random` with seed `20261226`, on the pair in alphabetical order.

Practising only the weakest categories would be misleading. A category can look weak
through bad luck, and would then score better next time without any practice
(regression to the mean). Pairing and drawing at random exposes both groups to this
equally on average.

## Outcomes

All are averaged within a category first, so each category counts equally. Lower is
better for all of them.

- **Primary:** equity error, the mean of |my equity guess - true equity|.
- **Secondary:** EV lost as a share of the pot, share of wrong decisions, Brier score.

Equity error is primary because it is the least noisy (see the simulation below).
Secondary results are descriptive and cannot replace the primary result.

## Analysis

For each category, improvement = pre-test mean - post-test mean. For each pair,
difference = improvement of the practised category - improvement of its control.

The estimate is the mean of the four differences, with a 95% t interval on 3 degrees
of freedom. The category pair is the unit of analysis because practice was assigned
to categories, not to single questions. The interval assumes that the four
differences are independent and roughly normal, which four values cannot verify.

| 95% interval for the primary outcome | Conclusion |
|---|---|
| Entirely above 0 | Practised categories improved more |
| Includes 0 | Inconclusive. This is not evidence that practice does nothing |
| Entirely below 0 | Practised categories improved less |

The report will show all four differences and every outcome above, whatever the result.
Before and after averages for each group will be reported without claiming a cause,
since no group went without practice altogether.

The analysis is `scripts/analyse_experiment.py`, which shows nothing until the
post-test is complete.

## What this experiment can detect

I simulated 2,000 experiments per setting with the real analysis code
(`scripts/simulate_power.py`). The simulated player guesses the true equity plus
noise, and practice removes part of the error in the practised categories only.
This table is for a typical error of 15 percentage points:

| Error removed by practice | Chance that equity error detects it | Chance that EV lost detects it |
|---|---|---|
| 0% | 3% | 2% |
| 25% | 13% | 4% |
| 50% | 40% | 10% |
| 75% | 73% | 22% |
| 90% | 86% | 31% |

- Typical errors of 10 or 20 points give nearly the same chances.
- The interval would reach about 7 points either side of the estimate (5 points for a
  typical error of 10, and 8 to 9 points for 20).
- **Practice would have to remove about four fifths of my error to be detected 80% of
  the time. An inconclusive result is likely even if practice helps.**

The simulation is a simplified player, not a forecast of my results.

## Rules during the experiment

- Work out every answer in my head: no calculator, notes, solver or other help.
- Take breaks freely, with at most 25 test questions in one sitting.
- Do not study poker elsewhere until the post-test is done.
- Do not look at the test answers in the database before the end.
- Keep every submitted answer, including typing mistakes. No outliers are removed.
- Do not stop early because of the results. If the post-test is not completed, there
  is no primary analysis, and the report says so.

## Limits

- There is one participant, so the result says nothing about other people.
- General skills, such as break-even points or the rule of 2 and 4, carry over to the
  control categories. The comparison shows only the extra gain from practising a
  category, and may understate the total benefit.
- I can see which categories I practise, so effort and expectations may differ.
- With four pairs, one unusual category can change the result.
- I used free practice, with solutions, before the pre-test. Those answers are not in
  the analysis, but they affect how often each practised category is drawn.
