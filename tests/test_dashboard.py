"""Run with uv run python tests/test_dashboard.py after preparing the extract."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=60)
def verify():
    app.run()
    assert not app.exception, app.exception
    return [m.value for m in app.metric]

assert verify() == ["29,343","₹139.40 L","₹475.08","₹-21.52","85.72%","80.31%"]
app.selectbox(key="city").select("Hyderabad")
assert verify()[3] == "₹-52.14"
app.selectbox(key="city").select("All cities")
app.selectbox(key="band").select("Day")
assert verify()[0] == "144,383"
app.selectbox(key="band").select("Both")
assert verify()[0] == "173,726"
app.selectbox(key="band").select("Night")
app.selectbox(key="group").select("Free delivery")
assert verify()[0] == "15,754"
app.slider(key="weeks").set_range(1,1)
assert verify()[0] == "2,287"
app.radio(key="page").set_value("Unit economics")
assert verify()[0] == "2,287"
app.radio(key="page").set_value("Store drill-down")
verify()
app.selectbox(key="store").select("SBEN00")
verify()
app.selectbox(key="hour").select(1)
assert int(verify()[0]) > 0
app.radio(key="page").set_value("Experiment")
assert verify() == ["42,000","+14.8550%","₹-19.17"]
print("PASS: KPI totals, filters, drill-down, and experiment population")
