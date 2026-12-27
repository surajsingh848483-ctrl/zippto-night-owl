# Zippto Night Owl

**Should Zippto keep midnight delivery and waive the ₹25 fee?**

[Live dashboard](DASHBOARD_URL) · [Full report and SQL appendix](reports/zippto_report.pdf) · [One-page CFO memo](reports/cfo_memo.pdf) · [12 answers with SQL](outputs/business_questions/answer_table.xlsx)

**Restore the fee and pause expansion.** Free delivery raised night orders per assigned user by 14.86%, but reduced night contribution by ₹12.48 per user even before shared store costs. Keep paid service in Bengaluru and Mumbai under review. Test a smaller overnight store footprint in Hyderabad and Gurugram, which accounted for 84% of the loss.

## What happened after launch?

The synthetic Zippto v1.1 dataset covers 16 weeks in four Indian cities. The comparison below uses 173,726 delivered orders from 28 September through 22 November 2026. Night starts at midnight IST and ends just before 04:00.

| Metric | Night | Day |
|---|---:|---:|
| Delivered orders | 29,343 | 144,383 |
| Average gross basket | ₹475.08 | ₹575.30 |
| Delivered on time | 80.31% | 66.58% |
| Refunded share of GMV | 2.72% | 1.81% |
| Contribution per order | **−₹21.52** | **+₹97.17** |

Night orders covered riders and packaging, leaving ₹48.71 each toward the store bill. Keeping 16 stores open for 56 nights cost ₹2,060,800, or ₹70.23 per order. **The eight-week night loss was ₹631,513.43.**

![Contribution per night order across the four cities](reports/night_margin.svg)

## Did the waiver build a habit?

The randomized fee test included all 42,000 assigned users, including people who never ordered. Night orders rose from 0.6501 to 0.7467 per user (95% CI for lift 10.09% to 19.83%). The increase fell from 2.52 extra orders per 100 users per week in weeks 1–2 to 0.30 in weeks 7–8.

Although 85.72% of night buyers ordered at least twice, the data end before we can observe persistence after withdrawal. A four-week follow-up should track repeat buying and all-hours contribution by original assignment. Test store consolidation separately because the experiment randomized the fee.

[Experiment methods and uncertainty](reports/experiment_analysis.md) · [Customer behaviour](reports/customer_behaviour.md) · [Forecast assumptions](reports/forecasting.md)

## Explore the dashboard

1. Open **Overview** and filter by city, hour band, launch weeks and experiment group. Follow Hyderabad into **Unit economics** and **Store drill-down**.
2. Open **Experiment** for the complete assigned population. **Customer behaviour** compares daytime purchases among night buyers and other users.
3. **Demand forecast** projects 14,152 night deliveries for 23 November–20 December 2026 under unchanged operations. Estimated break-even was 21,158. Refresh the projection if fees or coverage change.
4. Try “Compare day and night AOV in Bengaluru” in **Ask the Data**. It uses predefined rules and saved results. **CFO insights** includes downloadable evidence.

## Reproduce the dashboard

Use Python 3.13 and uv. The dashboard reads prepared data from the repository. No API key is required.

```powershell
git clone https://github.com/surajsingh848483-ctrl/zippto-night-owl.git
cd zippto-night-owl
uv sync --locked
uv run python tests/test_dashboard.py
uv run python tests/test_chatbot.py
uv run python tests/test_integration.py
uv run streamlit run app.py
```

## Audit the analysis

For the source audit, extract the [original dataset](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) into `data/raw/` so that `orders.csv` is directly inside it. Keep the raw files out of Git.

| Question | Evidence |
|---|---|
| How did 340,249 transaction rows become 316,981 deliveries? | [Exploration notebook](notebooks/01_data_exploration.ipynb) · [Cleaning](src/data_cleaning.py) |
| How are discounts, rider costs and empty store-nights treated? | [Unit economics](src/unit_economics.py) · Full report, page 3 |
| Can I inspect the exact queries? | [DuckDB SQL](sql/business_questions.sql) · Full report, pages 6–9 |
| How were randomization, confidence intervals and novelty checked? | [Experiment code](src/experiment_analysis.py) · Full report, page 4 |
| What did AI get wrong? | [AI judgment](reports/ai_judgment.md) documents 36 late refunds worth ₹13,056.92. |

**Suraj Singh** · Python, pandas, DuckDB, Plotly and Streamlit
