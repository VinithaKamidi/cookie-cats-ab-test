import argparse
import numpy as np
import pandas as pd
from scipy import stats


def two_proportion_z_test(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float]:
    p1 = x1 / n1
    p2 = x2 / n2
    p_pool = (x1 + x2) / (n1 + n2)
    se = np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2))
    if se == 0:
        return 0.0, 1.0
    z_stat = (p2 - p1) / se
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))
    return float(z_stat), p_val


def bootstrap_diff_ci(
    control_vals: np.ndarray,
    treatment_vals: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n_c = len(control_vals)
    n_t = len(treatment_vals)
    diffs = np.empty(n_boot, dtype=float)

    for i in range(n_boot):
        c_sample = rng.choice(control_vals, size=n_c, replace=True)
        t_sample = rng.choice(treatment_vals, size=n_t, replace=True)
        diffs[i] = float(np.mean(t_sample) - np.mean(c_sample))

    lower, upper = np.percentile(diffs, [2.5, 97.5])
    return float(lower), float(upper)


def analyze_cookie_cats(csv_path: str, out_json: str = "results.json") -> None:
    df = pd.read_csv(csv_path)
    results = {}

    # 0. Data checks: one row per player, and the known extreme outlier in sum_gamerounds
    assert df["userid"].is_unique, "Expected one row per userid"
    top = df.nlargest(1, "sum_gamerounds").iloc[0]
    print(f"Max sum_gamerounds: {int(top.sum_gamerounds)} (userid {top.userid}, {top.version})")
    p999 = df["sum_gamerounds"].quantile(0.999)
    n_out = int((df["sum_gamerounds"] > p999 * 10).sum())
    if n_out:
        print(f"Removing {n_out} extreme outlier(s) (>10x the 99.9th percentile) from the guardrail only")

    # 1. Sample Ratio Mismatch (SRM) check (expected 50/50 split)
    counts = df["version"].value_counts()
    n_30 = int(counts.get("gate_30", 0))
    n_40 = int(counts.get("gate_40", 0))
    total = n_30 + n_40
    expected = np.array([total / 2.0, total / 2.0])
    observed = np.array([n_30, n_40], dtype=float)
    srm_chi2, srm_p = stats.chisquare(f_obs=observed, f_exp=expected)

    print("=== 1. Sample Ratio Mismatch (SRM) Check ===")
    print(f"gate_30: {n_30} ({n_30 / total:.2%}) | gate_40: {n_40} ({n_40 / total:.2%})")
    print(f"Chi2: {srm_chi2:.4f}, p-value: {srm_p:.4f}")
    results["srm"] = {"gate_30": n_30, "gate_40": n_40, "p_value": float(srm_p)}

    g30 = df[df["version"] == "gate_30"]
    g40 = df[df["version"] == "gate_40"]

    # 2. Retention comparison (1-day and 7-day)
    print("\n=== 2. Retention & Hypothesis Tests (gate_40 minus gate_30) ===")
    for col in ["retention_1", "retention_7"]:
        c_arr = g30[col].astype(int).to_numpy()
        t_arr = g40[col].astype(int).to_numpy()
        r_c = float(np.mean(c_arr))
        r_t = float(np.mean(t_arr))
        z_stat, p_val = two_proportion_z_test(int(c_arr.sum()), len(c_arr), int(t_arr.sum()), len(t_arr))
        ci_low, ci_high = bootstrap_diff_ci(c_arr, t_arr)

        results[col] = {"gate_30": r_c, "gate_40": r_t, "diff": r_t - r_c,
                        "ci_95": [ci_low, ci_high], "z": z_stat, "p_value": p_val}
        print(
            f"{col}: gate_30={r_c:.4%}, gate_40={r_t:.4%}, "
            f"diff={(r_t - r_c):+.4%}, 95% CI=[{ci_low:+.4%}, {ci_high:+.4%}], "
            f"z={z_stat:.3f}, p={p_val:.4f}"
        )

    # 3. Guardrail metric: sum_gamerounds
    keep = df["sum_gamerounds"] <= p999 * 10
    rounds_c = df.loc[keep & (df["version"] == "gate_30"), "sum_gamerounds"].to_numpy(dtype=float)
    rounds_t = df.loc[keep & (df["version"] == "gate_40"), "sum_gamerounds"].to_numpy(dtype=float)
    u_stat, u_p = stats.mannwhitneyu(rounds_c, rounds_t, alternative="two-sided")
    r_ci_low, r_ci_high = bootstrap_diff_ci(rounds_c, rounds_t)

    print("\n=== 3. Guardrail Metric: sum_gamerounds ===")
    print(f"gate_30 mean={np.mean(rounds_c):.2f} (median={np.median(rounds_c):.1f})")
    print(f"gate_40 mean={np.mean(rounds_t):.2f} (median={np.median(rounds_t):.1f})")
    print(f"Mean diff: {np.mean(rounds_t) - np.mean(rounds_c):+.2f}, 95% CI=[{r_ci_low:+.2f}, {r_ci_high:+.2f}]")
    print(f"Mann-Whitney U p-value: {u_p:.4f} (U={u_stat:.1f})")
    results["guardrail_sum_gamerounds"] = {
        "gate_30_mean": float(np.mean(rounds_c)), "gate_40_mean": float(np.mean(rounds_t)),
        "ci_95_mean_diff": [r_ci_low, r_ci_high], "mann_whitney_p": float(u_p),
        "outliers_removed": n_out,
    }

    # Chart: retention by version with 95% confidence intervals
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4))
    x = np.arange(2)
    for i, (col, label) in enumerate([("retention_1", "Day-1"), ("retention_7", "Day-7")]):
        rates = [results[col]["gate_30"], results[col]["gate_40"]]
        ns = [results["srm"]["gate_30"], results["srm"]["gate_40"]]
        errs = [1.96 * np.sqrt(r * (1 - r) / n) for r, n in zip(rates, ns)]
        ax.bar(x + i * 0.38, rates, width=0.36, yerr=errs, capsize=4, label=label)
        for xi, r in zip(x + i * 0.38, rates):
            ax.text(xi, r / 2, f"{r:.1%}", ha="center", va="center", fontsize=10, color="white", fontweight="bold")
    ax.set_xticks(x + 0.19, ["gate_30 (control)", "gate_40 (treatment)"])
    from matplotlib.ticker import PercentFormatter
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_ylabel("Retention rate")
    ax.set_title("Retention by game version (95% CI)")
    ax.legend()
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig("retention_by_version.png", dpi=150)
    plt.close(fig)
    print("Saved chart to retention_by_version.png")

    import json
    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved all numbers to {out_json} - copy them into the README memo.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze Cookie Cats A/B test data.")
    parser.add_argument("--data", required=True, help="Path to cookie_cats.csv")
    parser.add_argument("--output", default="results.json")
    args = parser.parse_args()
    analyze_cookie_cats(args.data, args.output)
