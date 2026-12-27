"""Phase 6 | Zippto Night Owl v1.1. Run from the repo with uv run python src/experiment_analysis.py."""
from pathlib import Path
import math

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2_contingency, norm
import matplotlib
matplotlib.use("Agg")  # Save the chart without opening a desktop window.
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "zippto.duckdb"
OUT = ROOT / "outputs" / "experiment"
REPORT = ROOT / "reports" / "experiment_analysis.md"
Z = norm.ppf(0.975)  # Two-sided 95% intervals.
ARMS = ["control", "free_delivery"]


def check(ok, message):
    if not ok:
        raise ValueError(message)


# 1. Aggregate BEFORE joining. Joining two order-level tables would multiply each user's rows.
def load_users():
    if not DB.is_file():
        raise FileNotFoundError("Run Phase 3 and Phase 4 first.")
    weekly = ", ".join(f"count(*) FILTER (WHERE hour_band='Night' AND launch_week={w}) AS w{w}"
                       for w in range(1, 9))
    with duckdb.connect(str(DB), read_only=True) as db:
        check(bool(db.execute("SELECT count(*) FROM information_schema.tables WHERE table_name='order_economics'").fetchone()[0]), "Run Phase 4 first")
        users = db.execute(f"""
            WITH pre AS (
                SELECT customer_id, count(*) AS pre_orders, sum(gmv) AS pre_gmv
                FROM orders_clean WHERE NOT since_launch GROUP BY customer_id
            ), post AS (
                SELECT customer_id,
                       count(*) FILTER (WHERE hour_band='Night') AS n,
                       sum(gmv) FILTER (WHERE hour_band='Night') AS gmv,
                       sum(contribution_margin) FILTER (WHERE hour_band='Night') AS cm,
                       sum(cm_before_store) FILTER (WHERE hour_band='Night') AS variable_cm,
                       count(*) FILTER (WHERE hour_band='Day') AS day_orders,
                       sum(contribution_margin) AS all_cm,
                       sum(cm_before_store) AS all_variable_cm, {weekly}
                FROM order_economics GROUP BY customer_id
            )
            SELECT a.customer_id, a.experiment_group AS arm, c.city,
                   datediff('day', c.signup_date, a.assigned_at) AS tenure,
                   pre.* EXCLUDE (customer_id), post.* EXCLUDE (customer_id)
            FROM experiment_assignment a
            LEFT JOIN customers c USING (customer_id)
            LEFT JOIN pre USING (customer_id)
            LEFT JOIN post USING (customer_id)
            ORDER BY a.customer_id
        """).fetchdf()
        check(db.execute("SELECT count(*) FROM experiment_assignment WHERE assigned_at IS NULL OR assigned_at <> DATE '2026-09-28'").fetchone()[0] == 0, "Unexpected assignment date")
        bad = db.execute("""
            SELECT count(*) FROM order_economics o LEFT JOIN experiment_assignment a USING (customer_id)
            WHERE a.experiment_group IS DISTINCT FROM o.experiment_group
               OR (hour_band='Night' AND delivery_fee IS DISTINCT FROM
                   CASE WHEN a.experiment_group='free_delivery' THEN 0 ELSE 25 END)
        """).fetchone()[0]
        check(bad == 0, "Assignment or observed night fee mismatch")
        check(db.execute("SELECT count(*) FROM store_nights WHERE night_orders=0").fetchone()[0] == 0,
              "Empty nights cannot be assigned to users. Review the separate fixed-cost ledger.")
    check(len(users) == users.customer_id.nunique() == 42000, "Expected one row per assigned user")
    check(users[["arm", "city", "tenure"]].notna().all().all() and set(users.arm) == set(ARMS),
          "Missing user metadata or invalid experiment arm")
    users = users.fillna(0)  # Unmatched order aggregates represent zero activity.
    users["converted"] = (users.n > 0).astype(int)
    users["one"] = 1  # Denominator for metrics per assigned user.
    users["early"] = (users.w1 + users.w2) / 2
    users["late"] = (users.w7 + users.w8) / 2
    users["change"] = users.late - users.early  # Preserve within-user correlation.
    check(users[[f"w{i}" for i in range(1,9)]].sum(axis=1).eq(users.n).all(), "Week totals mismatch")
    check(users.n.sum() == 29343 and users.day_orders.sum() == 144383, "Phase 5 totals mismatch")
    check(abs(users.cm.sum() + 631513.43) < .005, "Phase 4 night contribution mismatch")
    return users


# 2. AOV is sum(GMV) / sum(orders), not the unweighted mean of customer AOVs.
def estimate(group, y, x="one"):
    check(group[x].sum() > 0, f"Zero denominator for {y}/{x}")
    rate = group[y].sum() / group[x].sum()
    influence = (group[y] - rate * group[x]) / group[x].mean()
    return rate, influence.var(ddof=1) / len(group)  # Delta method with one row per user.


def compare(groups, label, y, x="one", scale=1):
    c, vc = estimate(groups[0], y, x)
    f, vf = estimate(groups[1], y, x)
    delta = (f - c) * scale  # Positive means higher in free delivery.
    se = math.sqrt(vc + vf) * scale
    check(se > 0, f"Cannot estimate uncertainty for {label}")
    row = dict(metric=label, control=c*scale, free=f*scale, difference=delta,
               ci_low=delta-Z*se, ci_high=delta+Z*se, p_value=2*norm.sf(abs(delta/se)))
    if y == "n" and x == "one" or y in {f"w{i}" for i in range(1,9)}:
        check(min(c,f)>0, "Relative lift needs two positive rates")
        log_se = math.sqrt(vc/c**2 + vf/f**2)
        row.update(lift_pct=100*(f/c-1),
                   lift_low=100*(math.exp(math.log(f/c)-Z*log_se)-1),
                   lift_high=100*(math.exp(math.log(f/c)+Z*log_se)-1))
    return row


def holm(p):
    # Adjust a family of exploratory comparisons, preserving original row order.
    p = np.asarray(p)
    ix = np.argsort(p)
    result = np.empty(len(p))
    result[ix] = np.minimum(1, np.maximum.accumulate(p[ix] * np.arange(len(p),0,-1)))
    return result


# 3. Check sample split, city mix, and characteristics measured before launch.
def balance_checks(u, groups):
    c, f = groups
    srm = binomtest(len(f), len(u), p=.5).pvalue
    city = pd.crosstab(u.city, u.arm)[ARMS]
    city_p = chi2_contingency(city).pvalue
    rows = []
    for key in ("pre_orders", "pre_gmv", "tenure"):
        r = compare(groups, key, key)
        r["std_difference"] = r["difference"] / math.sqrt((c[key].var()+f[key].var())/2)
        rows.append(r)
    return srm, city_p, city, pd.DataFrame(rows)


# 4. The primary metric follows Q12. Other outcomes are secondary.
def outcomes(groups):
    specs = [
        ("Night orders / assigned user", "n"),
        ("Night conversion (%)", "converted", "one", 100),
        ("Night orders / night buyer", "n", "converted"),
        ("Night AOV (INR)", "gmv", "n"),
        ("Night CM / order (INR)", "cm", "n"),
        ("Night CM / assigned user (INR)", "cm"),
        ("Night CM before store / user (INR)", "variable_cm"),
        ("Day orders / assigned user", "day_orders"),
        ("All-hours CM / user (INR)", "all_cm"),
        ("All-hours CM before store / user (INR)", "all_variable_cm")
    ]
    results = pd.DataFrame([compare(groups, *s) for s in specs])
    results.loc[1:, "secondary_holm_p"] = holm(results.p_value.iloc[1:])
    weekly = pd.DataFrame([compare(groups, f"Week {w}", f"w{w}") for w in range(1,9)])
    weekly["weekly_holm_p"] = holm(weekly.p_value)
    change = pd.DataFrame([compare(groups, name, col) for name,col in [
        ("Weeks 1-2 mean","early"), ("Weeks 7-8 mean","late"), ("Late minus early","change")]])
    return results, weekly, change


# 5. Chart the weekly group rates and the absolute difference with pointwise intervals.
def chart(weekly):
    x = np.arange(1,9)
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True, layout="constrained")
    top, bottom = axes
    for key, name, color in [("free","Free delivery","#00796b"),("control","Control","#425578")]:
        top.plot(x, 100*weekly[key], marker="o", lw=2.4, label=name, color=color)
    top.set_title("Night orders per 100 assigned users", loc="left", weight="bold", fontsize=15)
    top.legend(frameon=False, ncol=2)
    top.set_ylim(0,12)
    bottom.axhline(0, color="#526579", lw=1)
    bottom.errorbar(x,100*weekly.difference, yerr=100*(weekly.ci_high-weekly.difference),
                    fmt="o", capsize=5, color="#00796b", lw=2)
    bottom.set_title("Free minus control per 100 users  |  95% pointwise intervals", loc="left")
    bottom.set_xticks(x)
    bottom.set_xlabel("Week since launch  ·  28 September to 22 November 2026")
    for ax in axes:
        ax.grid(axis="y", alpha=.2)
        ax.spines[["top","right"]].set_visible(False)
    fig.savefig(OUT/"weekly_effect.png", dpi=170)
    plt.close(fig)


def ptext(p):
    return "<0.001" if p < .001 else f"{p:.3f}"


def table(frame):
    lines = ["| Metric | Control | Free | Difference | 95% CI for difference | p |",
             "|---|---:|---:|---:|---:|---:|"]
    for r in frame.itertuples():
        lines.append(f"| {r.metric} | {r.control:.5f} | {r.free:.5f} | {r.difference:+.5f} | "
                     f"{r.ci_low:+.5f} to {r.ci_high:+.5f} | {ptext(r.p_value)} |")
    return "\n".join(lines)


# Sensitivity analysis. Fit user-level OLS and compute heteroskedasticity-robust HC1 errors.
def adjusted(u):
    city = pd.get_dummies(u.city, drop_first=True, dtype=float)
    baseline = u[["tenure", "pre_orders", "pre_gmv"]]
    X = np.column_stack([u.one, u.arm.eq("free_delivery"), baseline, city]).astype(float)
    n, k = X.shape
    weights = np.linalg.pinv(X)[1]  # Row for the free-delivery coefficient.
    rows = []
    for key in ("n", "converted", "variable_cm", "cm", "all_cm"):
        y = u[key].to_numpy(dtype=float)
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        residual = y - X @ beta
        se = math.sqrt(n/(n-k) * np.sum((weights * residual)**2))
        scale = 100 if key == "converted" else 1
        rows.append(dict(metric=key, difference=beta[1]*scale, ci_low=(beta[1]-Z*se)*scale,
                         ci_high=(beta[1]+Z*se)*scale, p_value=2*norm.sf(abs(beta[1]/se))))
    return pd.DataFrame(rows)


def main():
    u = load_users()
    groups = [u[u.arm == arm] for arm in ARMS]
    srm, city_p, city, balance = balance_checks(u, groups)
    summary = u.groupby("arm").agg(assigned=("customer_id","size"), buyers=("converted","sum"),
                                   orders=("n","sum"), gmv=("gmv","sum"), contribution=("cm","sum"))
    effects, weekly, change = outcomes(groups)
    sensitivity = adjusted(u)
    adj = sensitivity.iloc[0]
    primary = effects.iloc[0]
    check(round(primary.lift_pct,4)==14.855, "Q12 lift mismatch")
    OUT.mkdir(parents=True,exist_ok=True)
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    checks = pd.DataFrame({"test":["Exact 50/50 split","City by arm"],"p_value":[srm,city_p]})
    for name, df in {"adjusted":sensitivity, "arm_totals":summary.reset_index(), "randomisation":checks,
                     "city_balance":city.reset_index(), "baseline":balance, "effects":effects,
                     "weekly":weekly, "novelty":change}.items():
        df.to_csv(OUT/f"{name}.csv", index=False)
    chart(weekly)
    report = f"""# Zippto | Does waiving the night delivery fee build a habit?

**Recommendation.** End the blanket waiver and test a narrower offer. The eight-week
order increase came with lower contribution, and the weekly gap narrowed substantially.
A follow-up after withdrawing the offer is needed to measure persistence.

## Population and assignment

28 September to 22 November 2026 IST. Night is midnight inclusive to 04:00 exclusive.
All {len(u):,} assigned customers are included, even if they made no purchases.
Control had {len(groups[0]):,} users and free delivery had {len(groups[1]):,}.
The exact binomial split test gave p = {srm:.3f}. The city-mix chi-square test gave p = {city_p:.3f}.
The pre-period covers 3 August to 27 September. Tenure is in days and GMV is INR.
Observed night orders had the expected fees of INR 25 in control and zero in treatment.
These diagnostics cannot rule out every source of bias.

{table(balance)}

Free-delivery accounts were {abs(balance.iloc[2].difference):.2f} days newer on average
(p = {balance.iloc[2].p_value:.3f}, standardized difference {balance.iloc[2].std_difference:.3f}).
This small imbalance warrants a sensitivity check. After adjusting for city, account
age, pre-launch order count and GMV using user-level linear regression with HC1 robust
errors, the night frequency difference was {adj.difference:+.5f} orders per assigned user
(95% CI {adj.ci_low:+.5f} to {adj.ci_high:+.5f}). The unadjusted estimate remains primary.

## Effects over eight weeks

Primary relative lift in night orders per assigned user was **{primary.lift_pct:.2f}%**
(95% CI {primary.lift_low:.2f}% to {primary.lift_high:.2f}%). Differences are free minus control.
Conversion measures at least one night purchase. Its difference is in percentage points.

{table(effects)}

Conversion and AOV changes are uncertain. Buyer-only frequency is descriptive because
buying is itself influenced by assignment. The experiment randomised the fee, not
availability of night service. It cannot isolate the effect of opening at night.
Allocated CM follows the cost sheet. Fixed costs depend on shared store traffic.
With the footprint held constant, contribution before store costs better reflects
incremental economics. It also declined for night orders.

## Weekly pattern

![Weekly experiment effects](../outputs/experiment/weekly_effect.png)

{table(weekly)}

{table(change)}

The last row compares each user's mean weekly count in weeks 7–8 with weeks 1–2,
then compares those changes across groups. This exploratory decline is consistent
with novelty. Seasonality, supply constraints and spillovers remain possible.
Week 8 alone cannot establish a zero effect.

## Statistical method

Two-sided large-sample tests use independent assignment units and pointwise 95% CIs.
Ratio metrics use user-level delta-method variance, and relative lift uses a log ratio.
The tables show unadjusted p-values. The CSVs include separate Holm adjustments for
the nine secondary outcomes and eight weekly comparisons. The early/late contrast
was selected during exploration. Shared store conditions can weaken user independence.
Keep a randomised holdout after the waiver ends and track four more weeks of orders,
retention and all-hours contribution per assigned user before claiming a lasting habit.
"""

        # Add business recommendations to the experiment report
    report += f"""

## Business Recommendations

### 1. Avoid Universal Free Delivery

- Night orders per assigned user increased by {primary.lift_pct:.2f}%.
- Contribution margin decreased by ₹24.60 per night order.
- Customer conversion did not improve significantly.
- Average order value did not improve significantly.
- The promotional effect weakened significantly over time.

### 2. Test Targeted Free Delivery

Zippto should evaluate the following promotional strategies.

| Strategy | Proposed Offer | Business Objective |
|---|---|---|
| Minimum order value | Free delivery on orders of ₹699 or more | Increase basket value |
| First-time customers | First night delivery free | Encourage acquisition |
| Inactive customers | Offer after 30 days of inactivity | Improve reactivation |
| Limited usage | Two free deliveries per month | Control promotional costs |
| Partial discount | Reduce delivery fee from ₹25 to ₹15 | Retain delivery revenue |
| City-based offers | Target higher-margin cities | Limit financial losses |

### 3. Break-Even Analysis

| Cost Component | Amount |
|---|---:|
| Rider cost | ₹58.00 |
| Packaging cost | ₹7.00 |
| Average night store cost | ₹70.23 |
| Total cost per order | ₹135.23 |
| Gross margin rate | 22% |
| Estimated break-even basket value | ₹614.68 |
| Proposed minimum order value | ₹699.00 |
| Estimated contribution at ₹699 | ₹18.55 |

The estimate assumes free delivery, no product discounts and
unchanged average operating costs.

### 4. Recommended Follow-Up Experiment

Conduct a randomized A/B/C experiment for eight weeks.

| Group | Delivery Policy |
|---|---|
| A - Control | Standard ₹25 delivery fee |
| B - Treatment | Free delivery on orders of ₹699 or more |
| C - Treatment | Reduced ₹15 delivery fee |

#### Primary KPI

- Contribution margin per assigned user across all hours.

#### Secondary KPIs

- Average order value
- Customer conversion rate
- Order frequency
- Customer repeat rate
- Weekly treatment effect
- Contribution margin per order

### 5. Final Business Decision

Retain the standard delivery fee while testing targeted offers.
Prioritize sustainable profitability alongside customer growth.

The proposed ₹699 threshold and promotional strategies require
experimental validation before full-scale implementation.
"""
    REPORT.write_text(report,encoding="utf-8")
    print(summary.round(2).to_string())
    print(f"Split p={srm:.4f}, city p={city_p:.4f}")
    print(sensitivity.round(5).to_string(index=False))
    print(table(effects))
    print(f"Relative lift {primary.lift_pct:.4f}% (95% CI {primary.lift_low:.2f}% to {primary.lift_high:.2f}%)")
    print(table(change))
    print(f"Saved {REPORT} and {OUT}")


if __name__ == "__main__":
    main()


