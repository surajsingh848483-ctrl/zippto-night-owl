# Zippto Night Owl — AI judgment

I used ChatGPT to draft Python and DuckDB SQL, design validation tests, build the Streamlit dashboard and prepare the experiment analysis and CFO memo. I ran the scripts locally. The checks below include automated tests and a separate AI-assisted recalculation from the raw file. The most important correction concerned which date determines whether a refund belongs in the analysis.

## Where the AI was wrong

The first AI-generated cleaning script required every transaction timestamp to fall between 3 August and 22 November 2026 IST. That check failed during testing. A customer could place an order on the last evening and receive a refund after midnight.

The fix in [data_cleaning.py](../src/data_cleaning.py) separates two decisions. In `normalize()`, the observation window applies to order placements. In `reconcile()`, each refund must match a genuine delivered order by order ID, customer and store. The refund reduces the original order's net GMV and inherits its city and time band.

After deduplication, **36 refunds worth ₹13,056.92** were recorded after the cutoff. All 36 matched deliveries placed on 22 November. The original check stopped the pipeline. Simply dropping those rows to make it pass would have overstated 16-week net GMV.

| Treatment of refunds | Net GMV over 16 weeks |
|---|---:|
| Exclude refunds recorded after the cutoff | ₹176,269,709.67 |
| Include all refunds linked to eligible orders | ₹176,256,652.75 |
| Overstatement avoided | **₹13,056.92** |

## How I checked the analysis

| Risk | Check and result |
|---|---|
| Duplicate orders | The [audit notebook](../notebooks/01_data_exploration.ipynb) found 1,133 exact duplicates but 3,702 excess rows by transaction ID. After standardizing city and time, repeated IDs had no conflicting business values. |
| Missing fixed costs | All 896 enabled store-nights had deliveries. The [unit economics test](../tests/test_unit_economics.py) simulated an empty night in memory. The store still incurred ₹2,300, the order count for that night was zero, and the full bill stayed at ₹2,060,800. |
| Inflated experiment lift | [Question 12](../sql/business_questions.sql) starts with all 42,000 assigned users and left joins night orders. This preserves non-buyers. The [experiment analysis](../src/experiment_analysis.py) reproduced the 14.8550% lift. |

## Where judgment mattered

I kept the 10,777 high-value orders flagged by the IQR rule. They passed the financial checks, and the brief gave no maximum basket value. Removing them solely because of their size would have lowered reported GMV and AOV.

I also distinguished repeat buying from lasting habit formation. Although 85.72% of night buyers ordered again, the weekly advantage of free delivery narrowed, and night contribution before store costs fell by ₹12.48 per assigned user. I recommended ending the blanket waiver and testing store changes separately. The experiment randomized the fee, so it cannot establish the effect of closing stores or whether buyers will return after the waiver ends.

## Reproduce the refund check

Run this in the exploration notebook after the raw `orders` DataFrame is loaded. It reads the original timestamp text and leaves the source unchanged.

```python
import pandas as pd

unique = orders.drop_duplicates("order_id")  # Use each transaction once after the duplicate audit.
real = unique.loc[~unique["is_test"]]  # Exclude test transactions.
sales = real.loc[real.status.eq("DELIVERED")].set_index("order_id")
refunds = real.loc[real.status.eq("REFUNDED")]

def local_time(s):
    clock = pd.to_datetime(s.str[:19].str.replace("T", " ", regex=False))
    return clock + pd.to_timedelta(s.str.endswith("Z").astype(int) * 330, unit="m")

late = refunds.loc[local_time(refunds.created_at) >= pd.Timestamp("2026-11-23")]
parents = sales.loc[late.order_id.str.removesuffix("-R")]  # Missing parents raise an error.
assert len(late) == 36 and local_time(parents.created_at).dt.strftime("%Y-%m-%d").eq("2026-11-22").all()
assert round(-late.gmv.sum(), 2) == 13056.92
assert round(sales.gmv.sum() + refunds.gmv.sum(), 2) == 176256652.75
print(f"Late refunds: {len(late)} | Net GMV overstatement avoided: INR {-late.gmv.sum():,.2f}")
```
