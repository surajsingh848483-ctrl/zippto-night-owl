# Zippto | Does waiving the night delivery fee build a habit?

**Recommendation.** End the blanket waiver and test a narrower offer. The eight-week
order increase came with lower contribution, and the weekly gap narrowed substantially.
A follow-up after withdrawing the offer is needed to measure persistence.

## Population and assignment

28 September to 22 November 2026 IST. Night is midnight inclusive to 04:00 exclusive.
All 42,000 assigned customers are included, even if they made no purchases.
Control had 20,902 users and free delivery had 21,098.
The exact binomial split test gave p = 0.341. The city-mix chi-square test gave p = 0.492.
The pre-period covers 3 August to 27 September. Tenure is in days and GMV is INR.
Observed night orders had the expected fees of INR 25 in control and zero in treatment.
These diagnostics cannot rule out every source of bias.

| Metric | Control | Free | Difference | 95% CI for difference | p |
|---|---:|---:|---:|---:|---:|
| pre_orders | 3.41412 | 3.40757 | -0.00655 | -0.06483 to +0.05173 | 0.826 |
| pre_gmv | 1972.91063 | 1961.77944 | -11.13119 | -46.18727 to +23.92489 | 0.534 |
| tenure | 256.56880 | 253.61717 | -2.95163 | -5.16134 to -0.74192 | 0.009 |

Free-delivery accounts were 2.95 days newer on average
(p = 0.009, standardized difference -0.026).
This small imbalance warrants a sensitivity check. After adjusting for city, account
age, pre-launch order count and GMV using user-level linear regression with HC1 robust
errors, the night frequency difference was +0.09678 orders per assigned user
(95% CI +0.06716 to +0.12641). The unadjusted estimate remains primary.

## Effects over eight weeks

Primary relative lift in night orders per assigned user was **14.85%**
(95% CI 10.09% to 19.83%). Differences are free minus control.
Conversion measures at least one night purchase. Its difference is in percentage points.

| Metric | Control | Free | Difference | 95% CI for difference | p |
|---|---:|---:|---:|---:|---:|
| Night orders / assigned user | 0.65013 | 0.74671 | +0.09658 | +0.06696 to +0.12619 | <0.001 |
| Night conversion (%) | 21.17501 | 21.52811 | +0.35310 | -0.43072 to +1.13692 | 0.377 |
| Night orders / night buyer | 3.07027 | 3.46852 | +0.39825 | +0.32916 to +0.46734 | <0.001 |
| Night AOV (INR) | 474.54272 | 475.53594 | +0.99322 | -4.20646 to +6.19290 | 0.708 |
| Night CM / order (INR) | -8.31492 | -32.91367 | -24.59875 | -26.16937 to -23.02812 | <0.001 |
| Night CM / assigned user (INR) | -5.40577 | -24.57683 | -19.17106 | -20.49993 to -17.84218 | <0.001 |
| Night CM before store / user (INR) | 40.29844 | 27.82105 | -12.47739 | -14.15540 to -10.79938 | <0.001 |
| Day orders / assigned user | 3.42130 | 3.45393 | +0.03263 | -0.02598 to +0.09124 | 0.275 |
| All-hours CM / user (INR) | 326.13144 | 311.97274 | -14.15870 | -20.38837 to -7.92903 | <0.001 |
| All-hours CM before store / user (INR) | 371.83566 | 364.37063 | -7.46503 | -13.77192 to -1.15814 | 0.020 |

Conversion and AOV changes are uncertain. Buyer-only frequency is descriptive because
buying is itself influenced by assignment. The experiment randomised the fee, not
availability of night service. It cannot isolate the effect of opening at night.
Allocated CM follows the cost sheet. Fixed costs depend on shared store traffic.
With the footprint held constant, contribution before store costs better reflects
incremental economics. It also declined for night orders.

## Weekly pattern

![Weekly experiment effects](../outputs/experiment/weekly_effect.png)

| Metric | Control | Free | Difference | 95% CI for difference | p |
|---|---:|---:|---:|---:|---:|
| Week 1 | 0.07937 | 0.10840 | +0.02903 | +0.02224 to +0.03582 | <0.001 |
| Week 2 | 0.07889 | 0.10034 | +0.02145 | +0.01491 to +0.02799 | <0.001 |
| Week 3 | 0.08511 | 0.09536 | +0.01025 | +0.00365 to +0.01685 | 0.002 |
| Week 4 | 0.07904 | 0.09044 | +0.01140 | +0.00511 to +0.01769 | <0.001 |
| Week 5 | 0.08014 | 0.08830 | +0.00817 | +0.00185 to +0.01448 | 0.011 |
| Week 6 | 0.08148 | 0.09167 | +0.01019 | +0.00381 to +0.01657 | 0.002 |
| Week 7 | 0.08186 | 0.08797 | +0.00611 | -0.00031 to +0.01253 | 0.062 |
| Week 8 | 0.08425 | 0.08423 | -0.00002 | -0.00632 to +0.00627 | 0.994 |

| Metric | Control | Free | Difference | 95% CI for difference | p |
|---|---:|---:|---:|---:|---:|
| Weeks 1-2 mean | 0.07913 | 0.10437 | +0.02524 | +0.01996 to +0.03052 | <0.001 |
| Weeks 7-8 mean | 0.08305 | 0.08610 | +0.00304 | -0.00191 to +0.00800 | 0.229 |
| Late minus early | 0.00392 | -0.01827 | -0.02219 | -0.02789 to -0.01650 | <0.001 |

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


## Business Recommendations

### 1. Avoid Universal Free Delivery

- Night orders per assigned user increased by 14.85%.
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
