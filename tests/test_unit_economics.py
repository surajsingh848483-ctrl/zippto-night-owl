"""Run with uv run python tests/test_unit_economics.py after Phase 3."""
from pathlib import Path
import sys
import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.unit_economics import DB, build

# Only copy inputs into memory. The project database is opened read-only.
with duckdb.connect(":memory:") as db, duckdb.connect(str(DB), read_only=True) as source:
    for name in ("stores", "cost_sheet", "launch_orders"):
        df = source.table(name).df()
        db.register("frame", df)
        db.execute(f"CREATE TABLE {name} AS SELECT * FROM frame")
        db.unregister("frame")
    db.execute("CREATE VIEW night_orders AS SELECT * FROM launch_orders WHERE hour_band='Night'")
    build(db)
    assert db.execute("SELECT count(*) FROM store_nights WHERE night_orders=0").fetchone()[0] == 0
    assert db.execute("SELECT round(total_cm,2) FROM cm_by_band WHERE hour_band='Night'").fetchone()[0] == -631513.43
    # Remove all night deliveries from one store on one date in the in-memory copy.
    store, day, n = db.execute("""
        SELECT store_id, order_date, night_orders FROM store_nights
        ORDER BY store_id, order_date LIMIT 1
    """).fetchone()
    db.execute("DELETE FROM launch_orders WHERE store_id=? AND order_date=? AND hour_band='Night'", [store, day])
    build(db)
    assert db.execute("SELECT count(*) FROM store_nights WHERE night_orders=0").fetchone()[0] == 1
    assert db.execute("""
        SELECT count(order_id),sum(store_cost),sum(contribution_margin)
        FROM margin_ledger WHERE store_id=? AND order_date=? AND hour_band='Night'
    """, [store, day]).fetchone() == (0, 2300, -2300)
    assert db.execute("SELECT orders, round(store_cost,2) FROM cm_by_band WHERE hour_band='Night'").fetchone() == (29343-n, 2060800)
    print("PASS: the empty store-night costs INR 2,300 and adds zero orders.")
