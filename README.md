# Cookie Cats A/B Test: Should the First Gate Move from Level 30 to Level 40?

![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![SciPy](https://img.shields.io/badge/SciPy-stats-orange) ![Topic](https://img.shields.io/badge/Topic-A%2FB%20testing-green)

Cookie Cats is a mobile puzzle game. At certain levels, players reach a **gate** where they must wait or pay before they can continue. In this experiment, **90,189 players** were split between two versions:

- `gate_30` (control): first gate at level 30
- `gate_40` (treatment): first gate at level 40

**Business question:** does moving the first gate later change how many players keep playing?

**Data:** [Mobile Games A/B Testing – Cookie Cats (Kaggle)](https://www.kaggle.com/datasets/yufengsui/mobile-games-ab-testing). It has one row per player, with columns `userid`, `version`, `sum_gamerounds`, `retention_1` and `retention_7`. The data file is not included in this repo.

---

## Decision

> **Do not ship `gate_40`. Keep the first gate at level 30.**
> Day-7 retention, the primary metric, was **0.82 percentage points lower** with the gate at level 40 (19.02% → 18.20%, about 4.3% fewer players in relative terms). The drop is statistically significant (p = 0.0016).

## Results

| Metric | gate_30 (control) | gate_40 (treatment) | Difference | 95% CI of difference | p-value | Verdict |
|---|---|---|---|---|---|---|
| Players | 44,700 (49.56%) | 45,489 (50.44%) | – | – | 0.0086 (SRM) | ⚠️ Split is not 50/50 |
| Day-1 retention | 44.82% | 44.23% | -0.59 pts | [-1.24, +0.05] | 0.074 | Not significant |
| **Day-7 retention (primary)** | **19.02%** | **18.20%** | **-0.82 pts** | **[-1.35, -0.34]** | **0.0016** | **Significant drop** |
| Game rounds (guardrail) | mean 51.34, median 17 | mean 51.30, median 16 | -0.04 (mean) | [-1.36, +1.31] | 0.051 (Mann-Whitney) | Borderline, no clear change |

![Retention by version](retention_by_version.png)

*Chart: retention rate for each group. Error bars show 95% confidence intervals for each group's rate. The CIs in the table are bootstrap intervals for the difference between groups.*

## Key findings

1. **Day-7 retention drops with the later gate.** Roughly 8 fewer players in every 1,000 return after a week. The whole confidence interval is below zero, so the drop is unlikely to be noise.
2. **Day-1 retention shows no clear difference.** That is expected: most players have not reached level 30 or 40 on their first day, so the gate cannot affect them yet.
3. **Engagement (game rounds) shows no clear change**, so the lower retention is not offset by players playing more.
4. **The split check failed, so treat the size of the effect with caution.** The groups are 49.56% vs 50.44%, and a chi-square test gives p = 0.0086. An imbalance this large is unlikely from a fair 50/50 random split. The assignment or the logging may have a problem, so the -0.82 point effect should not be treated as exact. The decision still stands, because it keeps the current design: if the result turned out to be wrong, very little would be lost.

## Recommended next steps

- Find out why the split is uneven before running another test. Possible causes include an assignment bug, gaps in event logging, or bot accounts.
- Then test an **earlier** gate (level 20) against level 30, with Day-7 retention as the primary metric and an SRM check before reading any results.
- Add revenue data (in-app purchases at the gate) so the decision can weigh retention against monetisation.

## Method

| Step | What was done | Why |
|---|---|---|
| Data checks | Confirmed one row per player; found one extreme outlier (49,854 rounds, userid 6390605) | Bad rows can distort the results |
| Sample ratio mismatch (SRM) | Chi-square test against the expected 50/50 split | If the random split failed, the results may be biased |
| Retention tests | Two-proportion z-test, plus a 2,000-sample bootstrap 95% CI of the difference (seed 42) | Retention is a yes/no outcome; the bootstrap does not rely on a normal approximation |
| Guardrail | Mann-Whitney U test and a bootstrap CI on `sum_gamerounds`, with the one extreme outlier removed (guardrail only) | Game rounds are heavily skewed, so a rank-based test fits better than a t-test |

**Limitations:** retention is only measured at Day 1 and Day 7, the data has no revenue information, and the failed SRM check means the effect size is uncertain.

## Repository structure

```
cookie-cats-ab-test/
├── .gitignore                  # Keeps the dataset out of the repo
├── ab_test_cookie_cats.py      # Full analysis: checks, SRM, tests, guardrail, chart
├── requirements.txt            # Python dependencies
├── results.json                # Every number from the run
├── run_log.txt                 # Console output of the run
├── retention_by_version.png    # Chart used above
└── README.md
```

## How to reproduce

1. Download `cookie_cats.csv` from the [Kaggle dataset](https://www.kaggle.com/datasets/yufengsui/mobile-games-ab-testing).
2. Run:

```bash
pip install -r requirements.txt
python ab_test_cookie_cats.py --data path/to/cookie_cats.csv
```

This prints the results and recreates `results.json` and `retention_by_version.png`. The bootstrap uses a fixed seed, so the numbers come out the same every time.

## Skills shown

A/B testing · hypothesis testing (z-test, chi-square, Mann-Whitney U) · bootstrap confidence intervals · experiment health checks (SRM) · guardrail metrics · Python (pandas, NumPy, SciPy, Matplotlib) · turning results into a business decision

---

**Author:** Vinitha Kamidi · [LinkedIn](https://www.linkedin.com/in/vinitha-kamidi) · [GitHub](https://github.com/VinithaKamidi)
