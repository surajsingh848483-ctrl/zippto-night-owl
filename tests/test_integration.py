"""Regression checks for the eight dashboard pages and saved Zippto inputs."""
import sys
from pathlib import Path
from zipfile import ZipFile
from streamlit.testing.v1 import AppTest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
app = AppTest.from_file(str(root / "app.py"), default_timeout=60)

def check(page=None):
    if page:
        app.radio(key="page").set_value(page)
    app.run()
    issues = [str(e.value) for e in [*app.exception, *app.error]]
    assert not issues, issues
    values = [m.value for m in app.metric]
    print(app.radio(key="page").value, values)
    return values

assert check()[0] == "29,343"
app.selectbox(key="city").select("Hyderabad")
app.slider(key="weeks").set_range(2, 5)
filtered = check()
assert check("Unit economics") == filtered
check("Store drill-down")
assert check("Experiment")[0] == "42,000"
assert check("Customer behaviour")[0] == "3.4391"
app.selectbox(key="cohort_city").select("Bengaluru")
assert check()[0] == "3.4079"
assert check("Demand forecast")[0] == "14,152"
app.selectbox(key="forecast_city").select("Hyderabad")
app.radio(key="forecast_interval").set_value("Daily")
assert check()[0] == "2,340"
check("Ask the Data")
app.chat_input[0].set_value("Night orders")
check()
assert "29,343" in app.text[-1].value, app.text[-1].value
check("CFO insights")
assert not app.warning, [w.value for w in app.warning]
assert len(app.get("download_button")) == 6
assert (root/"reports/cfo_memo.pdf").read_bytes().startswith(b"%PDF")
with ZipFile(root/"outputs/business_questions/answer_table.xlsx") as book:
    assert book.testzip() is None and "xl/workbook.xml" in book.namelist()
assert check("Overview") == filtered
app.button[0].click()
assert check()[0] == "29,343"
print("PASS - 8 pages, filter persistence, reset, chat and 6 report buttons")
