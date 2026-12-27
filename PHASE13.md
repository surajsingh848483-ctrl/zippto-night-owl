# Zippto Night Owl • Integrated dashboard

Run from the project root with the saved Phase 7–12 assets.

```powershell
uv run python tests/test_dashboard.py
uv run python tests/test_chatbot.py
uv run python tests/test_integration.py
uv run streamlit run app.py
```

## Walkthrough

1. Open Overview. The default includes all four cities and eight launch weeks, with 29,343 night deliveries. Compare Hyderabad with the overall contribution per order.
2. Keep Hyderabad selected. Visit Unit economics and then Store drill-down. The city, hour band, week range and experiment group carry across these pages. Store and hour refine the drill-down.
3. Open Experiment. All 42,000 assigned users count, including customers with zero orders. The offer affects order frequency and contribution differently.
4. Open Customer behaviour. Daytime orders per customer are almost identical across the two observed groups. This comparison alone cannot establish causality.
5. Open Demand forecast. Switch between weekly and daily views. The same four-week total is shown in each. This is a historical projection for 23 November through 20 December 2026, conditional on unchanged pricing and coverage.
6. Open Ask the Data. Try “Night orders” and “Compare day and night AOV in Bengaluru”. The rule-based assistant reads the question independently of sidebar filters.
7. Open CFO insights. Download the memo and answer workbook. Return to Overview and reset the filters.

## Runtime inputs

Keep the following files alongside the existing dependencies. Use the same spelling and capitalization on Linux hosts.

- dashboard/data/launch.parquet
- src/chatbot.py
- outputs/experiment/{arm_totals,effects,weekly}.csv
- outputs/customer_behaviour/{cohorts,comparisons,cities}.csv
- outputs/forecasting/{daily_history,weekly_history,daily_forecast,weekly_forecast,model_comparison,four_week_summary}.csv
- outputs/business_questions/answer_table.xlsx
- reports/cfo_memo.pdf
- reports/{ai_judgment,experiment_analysis,customer_behaviour,forecasting}.md

The braces list separate files. The app reads saved analysis results. Refresh upstream scripts together when inputs change. The integration test uses the original Zippto v1.1 data as its reference.
