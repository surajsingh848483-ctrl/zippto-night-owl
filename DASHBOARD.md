# Zippto Night Owl dashboard

The included extract covers the eight launch weeks of the synthetic Zippto v1.1 dataset. In a standalone copy, install requirements.txt and run `python -m streamlit run app.py`. In the original uv project, run the following from the repository root.

```powershell
uv run python app.py --prepare
uv run python tests/test_dashboard.py
uv run streamlit run app.py
```

Preparation reads the Phase 4 Parquet file and store-night audit plus the Phase 6 aggregate CSV files. It replaces the previous dashboard extract. Each preparation shuffles rows and creates new random buyer codes. Rebuild only after input updates. These are pseudonyms within a synthetic dataset. Never use this workflow to release private records.

## Files for deployment

Include app.py, requirements.txt, dashboard/data/launch.parquet and the three outputs/experiment CSVs named effects, weekly and arm_totals. The app needs no API keys or database credentials. The full project may also include uv.lock and pyproject.toml. Keep the dashboard packages available through the dependency manager used by the host.

## Interpreting the filters

The default view reproduces night-only metrics across all weeks. Both applies combined totals to the cards and shows the day and night series separately. Select a city and then Store drill-down to see stores in that city, followed by the hour selector. Each rate uses the selected population. Weekly repeat is repeat inside the week, so it cannot be averaged to obtain the eight-week repeat rate.

Costs are allocated before applying filters. All 896 store-nights had deliveries in this dataset. Preparation stops if a future release includes empty nights because the order-only extract cannot represent unassigned expenses. The financial ledger in Phase 4 handles that scenario separately.

Experiment uses the full assigned population. AOV and buyer-only outcomes need care because treatment can change who buys. See the Phase 6 report for statistical assumptions and adjusted comparisons.
