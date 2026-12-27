# Do night buyers order more during the day?

Night buyers averaged **3.4391** daytime orders, compared with **3.4373** among other customers. This is a difference of +1.81 orders per 1,000 customers over eight weeks. The data does not establish a daytime purchasing advantage.

![Day orders and confidence intervals](../outputs/customer_behaviour/daytime_comparison.png)

## Cohorts

| Group | Customers | Day buyers | Day orders | Mean before | Mean after |
|---|---:|---:|---:|---:|---:|
| Night buyers | 8,968 | 7,740 | 30,842 | 3.4539 | 3.4391 |
| No night orders | 33,032 | 28,612 | 113,541 | 3.3991 | 3.4373 |

All 42,000 customers are included, even those with no purchases. Night buyers made at least one delivered order between 00:00 and 04:00 IST, excluding 04:00, from 28 September through 22 November 2026. Day covers all remaining hours. The baseline spans 3 August through 27 September.

## Statistical checks

| Comparison | Night group | Other group | Gap | 95% CI | p |
|---|---:|---:|---:|---|---:|
| After launch | 3.4391 | 3.4373 | +0.0018 | -0.0694 to +0.0731 | 0.9602 |
| Before launch | 3.4539 | 3.3991 | +0.0548 | -0.0162 to +0.1258 | 0.1302 |
| Change in gap | -0.0148 | 0.0382 | -0.0530 | -0.1141 to +0.0081 | 0.0889 |
| Weeks 5-8 by weeks 1-4 night use | 1.7352 | 1.7085 | +0.0267 | -0.0178 to +0.0711 | 0.2394 |

The primary outcome is daytime orders per customer after launch. Two-sided Welch tests use one observation per customer. The change comparison uses each customer's post minus pre count. The last check defines groups in weeks 1–4 and counts subsequent day orders in weeks 5–8. The latter three checks and city splits are exploratory, with unadjusted intervals and p-values.

## Decision

Do not assume additional daytime orders will offset night losses. Customers chose when to order, so these comparisons cannot establish causation. The randomized fee experiment answers a different question. To measure the effect of night availability, compare matched areas in a randomized rollout and track total contribution and daytime demand.
