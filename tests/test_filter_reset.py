"""Run with uv run python tests/test_filter_reset.py from the project root."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=60)

def run(page=None):
    if page:
        app.radio(key="page").set_value(page)
    app.run()
    assert not app.exception and not app.error, (app.exception, app.error)
    return [m.value for m in app.metric]

def check_defaults():
    assert app.selectbox(key="city").value == "All cities"
    assert app.selectbox(key="band").value == "Night"
    assert tuple(app.slider(key="weeks").value) == (1, 8)
    assert app.selectbox(key="group").value == "All users"
    assert [m.value for m in app.metric] == baseline

def reset():
    next(b for b in app.button if b.label == "Reset filters").click()
    run()
    check_defaults()
    # Verify Streamlit sends the new values to the browser, even on an existing widget.
    widgets = [app.selectbox(key=k) for k in ("city", "band", "group")]
    widgets.append(app.slider(key="weeks"))
    assert all(w.proto.set_value for w in widgets), "Missing browser reset signal"

baseline = run()
assert baseline[0] == "29,343"
app.selectbox(key="city").select("Bengaluru")
app.selectbox(key="band").select("Day")
app.slider(key="weeks").set_range(2, 8)
app.selectbox(key="group").select("Control")
filtered = run()
assert filtered != baseline
run("Experiment")
assert run("Overview") == filtered
reset()
run("Unit economics")
check_defaults()
run("Experiment")
run("Overview")
check_defaults()
run("Store drill-down")
app.selectbox(key="store").select_index(1)
run()
app.selectbox(key="hour").select_index(1)
assert run() != baseline
reset()
assert app.selectbox(key="store").value == "All stores"
assert app.selectbox(key="hour").value == "All hours"
run("Overview")
check_defaults()
print("PASS - filters persist until reset, then stay at defaults across pages")
