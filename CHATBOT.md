# Ask the Data

Run from the Zippto project root in PowerShell.

```powershell
uv run python tests/test_chatbot.py
uv run streamlit run src/chatbot.py --server.port 8502
```

The chat uses deterministic English keyword matching and a fixed set of calculations. It runs locally without paid services, an LLM or an API key. Prompts never become executable code or SQL. The interface keeps up to 20 exchanges in session memory, but each question is parsed independently. Use a fresh question with its own city, week and band.

## Files read

- Phase 7 supplies dashboard/data/launch.parquet for the eight-week order metrics.
- Phase 6 supplies outputs/experiment/effects.csv for full-population experiment effects.
- Phase 10 supplies outputs/customer_behaviour/comparisons.csv for the cohort comparison.
- Phase 11 supplies outputs/forecasting/four_week_summary.csv for night demand and break-even estimates.

Historical questions default to all eight post-launch weeks and both bands. Night runs from midnight until just before 04:00 IST. Revenue means net revenue per the cost sheet. GMV is gross basket value. Net GMV deducts linked refunds. Margin defaults to contribution per order unless total contribution is requested. Repeat means two or more purchases within the specified subset.

## Try these

- Rank cities by night revenue
- Night orders in Mumbai in week 3
- Compare day and night AOV
- Why is Hyderabad losing money at night?
- Did free delivery increase conversion?
- Do night users order more during the day?
- Forecast for Hyderabad
- How many additional orders are required to break even?

## Scope and integration

Forecast and break-even answers refer to the four weeks after 22 November 2026 and assume unchanged conditions. Experiment and cohort estimates apply to all cities. Historical city and week filters do not apply to these study results. No individual record lookup or unrestricted database access is provided. Some paraphrases may be misunderstood. Verify the displayed scope, formula and source before using an answer.

To integrate with the existing Streamlit app, add an Ask the Data option to the View radio and call the following branch immediately after page selection, before order filters are created.

```python
if page == "Ask the Data":
    from src.chatbot import render_chat
    render_chat()
    st.stop()
```
