"""Zippto v1.1 bonus. Run uv run python src/customer_behaviour.py after Phase 3."""
from pathlib import Path
import pandas as pd
import numpy as np
from scipy.stats import t, ttest_ind
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "customer_behaviour"
REPORT = ROOT / "reports" / "customer_behaviour.md"
LABELS = ["Night buyers", "No night orders"]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def cohorts():
    # Start from all customers. A filtered order table alone excludes inactive customers.
    u = pd.read_parquet(DATA / "customers.parquet", columns=["customer_id", "city"])
    o = pd.read_parquet(DATA / "orders_clean.parquet",
                        columns=["customer_id", "order_id", "hour_band", "week_number", "gmv"])
    check(u.customer_id.nunique() == len(u) == 42000, "Customer master mismatch")
    check(o.order_id.nunique() == len(o) == 316981, "Expected cleaned Phase 3 deliveries")
    check(o.customer_id.isin(u.customer_id).all(), "Unknown customer")
    check(o.hour_band.isin(["Day","Night"]).all() and o.week_number.between(1,16).all(),
          "Check the Phase 3 time fields")
    day = o.hour_band.eq("Day")  # 04:00 through 23:59 IST.
    post = o.week_number.ge(9)  # Dataset week 9 starts 28 September.
    early = o.week_number.between(9,12)
    late = o.week_number.between(13,16)
    measures = pd.DataFrame({
        "pre_day": day & ~post, "post_day": day & post, "night": ~day & post,
        "early_night": ~day & early, "late_day": day & late,
        "day_gmv": o.gmv.where(day & post, 0)
    }).groupby(o.customer_id).sum()  # Exactly one aggregate per customer with any activity.
    u = u.join(measures, on="customer_id", validate="one_to_one")
    u[measures.columns] = u[measures.columns].fillna(0)  # Zero orders is a valid outcome.
    u["night_buyer"] = u.night.gt(0)
    u["early_buyer"] = u.early_night.gt(0)
    u["day_buyer"] = u.post_day.gt(0).astype(int)
    u["change"] = u.post_day - u.pre_day  # Per-person change over two equal eight-week windows.
    check((u.night_buyer.sum(),u.night.sum(),u.post_day.sum(),u.pre_day.sum()) ==
          (8968,29343,144383,143255), "Counts differ from Phases 3 and 5")
    return u


def summary(u):
    rows = []
    for flag,label in zip([True,False], LABELS):
        g = u[u.night_buyer.eq(flag)]
        rows.append(dict(cohort=label, customers=len(g), day_buyers=int(g.day_buyer.sum()),
                         day_orders=int(g.post_day.sum()), pre_per_user=g.pre_day.mean(),
                         post_per_user=g.post_day.mean(), change=g.change.mean(),
                         daytime_buyer_pct=100*g.day_buyer.mean(), day_gmv_per_user=g.day_gmv.mean()))
    return pd.DataFrame(rows)


def compare(u, metric, name, flag="night_buyer"):
    # Welch's two-sided test allows unequal group sizes and variances.
    # Positive values mean the night cohort has the higher mean.
    a = u.loc[u[flag],metric].astype(float)
    b = u.loc[~u[flag],metric].astype(float)
    va, vb = a.var()/len(a), b.var()/len(b)
    se = np.sqrt(va+vb)
    df = (va+vb)**2 / (va**2/(len(a)-1) + vb**2/(len(b)-1))
    gap = a.mean()-b.mean()
    half = t.ppf(.975, df)*se
    p = ttest_ind(a,b,equal_var=False).pvalue
    return dict(comparison=name,night_users=len(a),other_users=len(b),night_mean=a.mean(),
                other_mean=b.mean(),difference=gap,ci_low=gap-half,ci_high=gap+half,p_value=p)


def plot(s, tests):
    fig, (left,right) = plt.subplots(1,2,figsize=(11,4.5),layout="constrained")
    colors = ["#414DA0","#08796F"]
    bars = left.barh(LABELS,s.post_per_user,color=colors,height=.45)
    left.bar_label(bars,fmt="%.4f",padding=6)
    left.invert_yaxis()
    left.set_xlim(0,4.25)
    left.set_title("Day orders per user after launch",loc="left",weight="bold")
    left.set_xlabel("Eight-week total per customer")
    right.axvline(0,color="#687784",ls="--")
    for i,row in tests.iloc[:3].iterrows():
        right.errorbar(row.difference,i,xerr=row.ci_high-row.difference,fmt="o",
                       color=colors[0],capsize=5,lw=2)
    right.set_yticks([0,1,2],["After launch","Before launch","Change in gap"])
    right.invert_yaxis()
    right.set_ylim(2.55,-.55)
    right.set_xlim(-.18,.18)
    right.set_title("Night buyers minus other users",loc="left",weight="bold")
    right.set_xlabel("Day orders per user · 95% confidence intervals")
    for ax in [left,right]:
        ax.spines[["top","right","left"]].set_visible(False)
        ax.grid(axis="x",alpha=.15)
        ax.set_axisbelow(True)
    fig.savefig(OUT/"daytime_comparison.png",dpi=165,bbox_inches="tight")
    plt.close(fig)


def main():
    u = cohorts()
    s = summary(u)
    # Primary comparison, then exploratory baseline, change and forward-looking checks.
    tests = pd.DataFrame([
        compare(u,"post_day","After launch"),
        compare(u,"pre_day","Before launch"),
        compare(u,"change","Change in gap"),
        compare(u,"late_day","Weeks 5-8 by weeks 1-4 night use","early_buyer")])
    cities = pd.DataFrame([compare(g,"post_day",name) for name,g in u.groupby("city")])
    OUT.mkdir(parents=True,exist_ok=True)
    REPORT.parent.mkdir(exist_ok=True)
    for name,frame in [("cohorts",s),("comparisons",tests),("cities",cities)]:
        frame.to_csv(OUT/f"{name}.csv",index=False)
    plot(s,tests)
    a,b = s.iloc[0],s.iloc[1]
    primary = tests.iloc[0]
    lines = ["# Do night buyers order more during the day?", "",
             f"Night buyers averaged **{a.post_per_user:.4f}** daytime orders, compared with "
             f"**{b.post_per_user:.4f}** among other customers. This is a difference of "
             f"{1000*primary.difference:+.2f} orders per 1,000 customers over eight weeks. "
             "The data does not establish a daytime purchasing advantage.", "",
             "![Day orders and confidence intervals](../outputs/customer_behaviour/daytime_comparison.png)", "",
             "## Cohorts", "",
             "| Group | Customers | Day buyers | Day orders | Mean before | Mean after |",
             "|---|---:|---:|---:|---:|---:|"]
    for r in s.itertuples():
        lines.append(f"| {r.cohort} | {r.customers:,} | {r.day_buyers:,} | {r.day_orders:,} | {r.pre_per_user:.4f} | {r.post_per_user:.4f} |")
    lines += ["", "All 42,000 customers are included, even those with no purchases. Night buyers made at least one "
              "delivered order between 00:00 and 04:00 IST, excluding 04:00, from 28 September through 22 November 2026. "
              "Day covers all remaining hours. The baseline spans 3 August through 27 September.", "",
              "## Statistical checks", "",
              "| Comparison | Night group | Other group | Gap | 95% CI | p |",
              "|---|---:|---:|---:|---|---:|"]
    for r in tests.itertuples():
        lines.append(f"| {r.comparison} | {r.night_mean:.4f} | {r.other_mean:.4f} | {r.difference:+.4f} | {r.ci_low:+.4f} to {r.ci_high:+.4f} | {r.p_value:.4f} |")
    lines += ["", "The primary outcome is daytime orders per customer after launch. Two-sided Welch tests use one "
              "observation per customer. The change comparison uses each customer's post minus pre count. "
              "The last check defines groups in weeks 1–4 and counts subsequent day orders in weeks 5–8. "
              "The latter three checks and city splits are exploratory, with unadjusted intervals and p-values.", "",
              "## Decision", "",
              "Do not assume additional daytime orders will offset night losses. Customers chose when to order, "
              "so these comparisons cannot establish causation. The randomized fee experiment answers a different "
              "question. To measure the effect of night availability, compare matched areas in a randomized rollout "
              "and track total contribution and daytime demand."]
    REPORT.write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(s.round(5).to_string(index=False))
    print(tests.round(6).to_string(index=False))
    print(cities.round(5).to_string(index=False))
    print(f"Saved {REPORT} and {OUT}")


if __name__ == "__main__":
    main()
