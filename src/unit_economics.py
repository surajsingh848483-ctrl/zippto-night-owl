"""Phase 4 | Zippto Night Owl v1.1. Run after src/data_cleaning.py."""
from pathlib import Path
from math import isclose

import duckdb

ROOT = Path(__file__).resolve().parents[1]  # Resolve paths from this script.
DATA = ROOT / "data" / "processed"
DB = DATA / "zippto.duckdb"
OUT = ROOT / "outputs" / "unit_economics"


def check(ok, message):
    if not ok:
        raise ValueError(message)


# 1. Build every enabled store x date BEFORE looking at order volume.
#    The fixed eight-week window remains complete even on a day with no sales.
CALENDAR = """
CREATE OR REPLACE TABLE store_nights AS
WITH calendar AS (
    SELECT s.store_id, s.city, d::DATE AS order_date,
           c.night_store_cost_per_store_per_night_inr AS fixed_cost
    FROM stores s CROSS JOIN cost_sheet c
    CROSS JOIN generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY) dates(d)
    WHERE s.night_enabled
), counts AS (
    SELECT store_id, order_date, count(*) AS night_orders
    FROM night_orders GROUP BY store_id, order_date
)
SELECT cal.*, coalesce(n.night_orders, 0) AS night_orders,
       cal.fixed_cost / nullif(n.night_orders, 0) AS cost_per_order
FROM calendar cal LEFT JOIN counts n USING (store_id, order_date);
"""

# 2. Keep one row per delivered order since launch. Phase 3 matched rider rates by IST hour.
#    The supplied goods margin uses GMV less discounts. Refunds affect net GMV separately.
ORDERS = """
CREATE OR REPLACE TABLE order_economics AS
WITH priced AS (
    SELECT o.*,
           (o.gmv - o.discount) * c.gross_margin_on_goods AS goods_margin,
           o.rider_cost_per_order AS rider_cost,
           c.packaging_cost_per_order AS packaging_cost,
           CASE WHEN o.hour_band = 'Night' THEN n.cost_per_order ELSE 0 END AS store_cost
    FROM launch_orders o CROSS JOIN cost_sheet c
    LEFT JOIN store_nights n USING (store_id, order_date)
), revenue AS (
    SELECT *, goods_margin + delivery_fee AS net_revenue FROM priced
), variable AS (
    SELECT *, net_revenue - rider_cost - packaging_cost AS cm_before_store FROM revenue
)
SELECT *, cm_before_store - store_cost AS contribution_margin FROM variable;
"""

# 3. Keep zero-order expenses as separate entries. Never invent a customer or an order.
LEDGER = """
CREATE OR REPLACE VIEW margin_ledger AS
SELECT order_id, city, store_id, order_date, hour_band, launch_week, gmv, discount,
       goods_margin, delivery_fee, net_revenue, rider_cost, packaging_cost, store_cost,
       cm_before_store, contribution_margin
FROM order_economics
UNION ALL
SELECT NULL, city, store_id, order_date, 'Night',
       1 + ((order_date - DATE '2026-09-28') // 7),
       0, 0, 0, 0, 0, 0, 0, fixed_cost, 0, -fixed_cost
FROM store_nights WHERE night_orders = 0;
"""

# 4. The same formula works for each grouping. Count actual order IDs, not expense rows.
def summarize(db, name, dimensions):
    db.execute(f"""
        CREATE OR REPLACE TABLE {name} AS
        WITH totals AS (
            SELECT {dimensions}, count(order_id) AS orders,
                   sum(gmv) AS gmv, sum(discount) AS discount,
                   sum(goods_margin) AS goods_margin, sum(delivery_fee) AS delivery_fee,
                   sum(net_revenue) AS net_revenue, sum(rider_cost) AS rider_cost,
                   sum(packaging_cost) AS packaging_cost, sum(store_cost) AS store_cost,
                   sum(cm_before_store) AS cm_before_store,
                   sum(contribution_margin) AS total_cm
            FROM margin_ledger GROUP BY {dimensions}
        )
        SELECT *, gmv / nullif(orders,0) AS aov,
               net_revenue / nullif(orders,0) AS revenue_per_order,
               rider_cost / nullif(orders,0) AS rider_per_order,
               packaging_cost / nullif(orders,0) AS packaging_per_order,
               store_cost / nullif(orders,0) AS store_per_order,
               cm_before_store / nullif(orders,0) AS variable_cm_per_order,
               total_cm / nullif(orders,0) AS cm_per_order
        FROM totals ORDER BY {dimensions}
    """)


# 5. Break-even assumes unchanged basket mix, fees, rider rates and store footprint.
#    A missing threshold means the observed variable contribution cannot cover fixed cost.
BREAK_EVEN = """
CREATE OR REPLACE TABLE night_break_even AS
WITH markets AS (
    SELECT city, orders, store_cost, variable_cm_per_order, total_cm, cm_per_order
    FROM cm_by_city WHERE hour_band='Night'
    UNION ALL
    SELECT 'All cities', orders, store_cost, variable_cm_per_order, total_cm, cm_per_order
    FROM cm_by_band WHERE hour_band='Night'
), exposure AS (
    SELECT coalesce(city,'All cities') AS city, count(*) AS store_nights
    FROM store_nights GROUP BY GROUPING SETS ((city), ())
), target AS (
    SELECT m.*, e.store_nights, orders * 1.0 / e.store_nights AS actual_per_store_night,
           CASE WHEN variable_cm_per_order > 0
                THEN ceil(store_cost / variable_cm_per_order)::BIGINT END AS required_orders
    FROM markets m JOIN exposure e USING(city)
)
SELECT *, required_orders * 1.0 / store_nights AS required_per_store_night,
       CASE WHEN required_orders IS NOT NULL THEN greatest(required_orders-orders,0) END AS extra_orders,
       100.0 * (required_orders-orders) / nullif(orders,0) AS volume_change_pct
FROM target ORDER BY city;
"""


def build(db):
    # Validate inputs before changing the database.
    check(db.execute("SELECT count(*) FROM cost_sheet").fetchone()[0] == 1, "Expected one cost sheet")
    check(db.execute("SELECT count(*) FROM launch_orders").fetchone()[0] > 0, "No launch orders")
    db.execute(CALENDAR)
    db.execute(ORDERS)
    db.execute(LEDGER)
    summarize(db, "cm_by_band", "hour_band")
    summarize(db, "cm_by_city", "city, hour_band")
    summarize(db, "cm_by_week", "launch_week, hour_band")
    db.execute(BREAK_EVEN)

    # 6. Independently compare total contribution to revenue less the full calendar bill.
    n, idle, bill = db.execute("""
        SELECT count(*), count(*) FILTER (WHERE night_orders=0), sum(fixed_cost) FROM store_nights
    """).fetchone()
    check(n == 896 and isclose(bill, 2060800, abs_tol=0.001), "Unexpected v1.1 store exposure")
    count, unique, missing = db.execute("""
        SELECT count(*), count(DISTINCT order_id), count(*)-count(contribution_margin)
        FROM order_economics
    """).fetchone()
    check(count == unique == db.execute("SELECT count(*) FROM launch_orders").fetchone()[0]
          and missing == 0, "Lost, duplicated or unpriced orders")
    expected = db.execute("""
        SELECT sum(0.22*(gmv-discount) + delivery_fee - rider_cost_per_order - 7)
        FROM launch_orders
    """).fetchone()[0] - bill
    for table in ("cm_by_band", "cm_by_city", "cm_by_week"):
        rows, fixed, actual = db.execute(
            f"SELECT sum(orders), sum(store_cost), sum(total_cm) FROM {table}"
        ).fetchone()
        check(rows == count and abs(fixed-bill) < 0.005 and abs(actual-expected) < 0.005,
              f"Failed reconciliation in {table}")
    check(db.execute("""
        SELECT count(*) FROM (
            SELECT n.store_id,n.order_date,n.fixed_cost,sum(l.store_cost) AS charged
            FROM store_nights n LEFT JOIN margin_ledger l
              ON n.store_id=l.store_id AND n.order_date=l.order_date AND l.hour_band='Night'
            GROUP BY n.store_id,n.order_date,n.fixed_cost
            HAVING charged IS NULL OR abs(charged-n.fixed_cost) >= 0.005
        )
    """).fetchone()[0] == 0, "A store-night was overcharged or undercharged")
    print(f"Store-nights: {n:,} | Empty: {idle:,} | Store cost: INR {bill:,.2f}")


def main():
    if not DB.exists():
        raise FileNotFoundError("Run uv run python src/data_cleaning.py first.")
    OUT.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DB)) as db:
        db.execute("BEGIN TRANSACTION")
        try:
            build(db)
            db.execute("COMMIT")
        except Exception:
            db.execute("ROLLBACK")  # Leave the previous tables intact if a check fails.
            raise
        # 7. Keep full precision in DuckDB and Parquet. Round only for reporting.
        db.table("order_economics").to_parquet(str(DATA / "order_economics.parquet"), compression="zstd")
        for name in ("cm_by_band", "cm_by_city", "cm_by_week", "store_nights", "night_break_even"):
            frame = db.table(name).df()
            frame.to_csv(OUT / f"{name}.csv", index=False, float_format="%.2f")
            if name in ("cm_by_band", "cm_by_city", "night_break_even"):
                print(f"\n{name}\n{frame.round(2).to_string(index=False)}")
        print(f"\nAll checks passed. Reports saved in {OUT}")


if __name__ == "__main__":
    main()
