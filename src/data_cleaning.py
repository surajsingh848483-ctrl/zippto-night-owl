import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

START = pd.Timestamp("2026-08-03")
LAUNCH = pd.Timestamp("2026-09-28")
END = LAUNCH + pd.Timedelta(weeks=8)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def load_sources():
    tables = {}

    keys = {
        "customers": "customer_id",
        "stores": "store_id",
        "riders": "rider_id",
        "experiment_assignment": "customer_id",
        "cost_rider_by_hour": "hour"
    }

    for name, key in keys.items():
        df = pd.read_csv(RAW / f"{name}.csv")

        check(
            df[key].notna().all() and df[key].is_unique,
            f"Invalid key in {name}"
        )

        tables[name] = df

    users = tables["customers"]
    arms = tables["experiment_assignment"]

    users["signup_date"] = pd.to_datetime(users["signup_date"])
    arms["assigned_at"] = pd.to_datetime(arms["assigned_at"])

    check(
        set(users.customer_id) == set(arms.customer_id),
        "Assignment coverage mismatch"
    )

    check(
        arms.experiment_group.isin(["control", "free_delivery"]).all(),
        "Invalid group"
    )

    check(
        arms.assigned_at.eq(LAUNCH).all(),
        "Unexpected assignment date"
    )

    rates = tables["cost_rider_by_hour"]

    check(
        set(rates.hour) == set(range(24)),
        "Expected 24 hourly rates"
    )

    check(
        rates.rider_cost_per_order.ge(0).all(),
        "Invalid rider rate"
    )

    costs = json.loads(
        (RAW / "cost_sheet.json").read_text(encoding="utf-8")
    )

    tables["cost_sheet"] = pd.DataFrame([costs])

    return pd.read_csv(RAW / "orders.csv"), tables


def normalize(raw, stores, audit):
    df = raw.copy()

    check(
        df.order_id.notna().all(),
        "Missing transaction ID"
    )

    check(
        df.status.isin(["DELIVERED", "REFUNDED", "CANCELLED"]).all(),
        "Unknown status"
    )

    check(
        pd.api.types.is_bool_dtype(df.is_test)
        and df.is_test.notna().all(),
        "Bad test flag"
    )

    stamp = df.created_at

    utc = stamp.str.endswith("Z", na=False)

    check(
        stamp.notna().all()
        and df.source_system.isin(["app", "legacy_pos"]).all()
        and utc.eq(df.source_system.eq("legacy_pos")).all(),
        "Unexpected timestamp source"
    )

    local = pd.to_datetime(
        stamp.loc[~utc],
        format="%Y-%m-%d %H:%M:%S"
    )

    converted = pd.to_datetime(
        stamp.loc[utc],
        utc=True
    ).dt.tz_convert("Asia/Kolkata")

    df["created_at_ist"] = pd.concat([
        local,
        converted.dt.tz_localize(None)
    ])

    placed = df.loc[
        df.status.ne("REFUNDED"),
        "created_at_ist"
    ]

    check(
        df.created_at_ist.notna().all()
        and placed.ge(START).all()
        and placed.lt(END).all(),
        "Invalid IST date"
    )

    city = df.store_id.map(
        stores.set_index("store_id").city
    )

    check(
        city.notna().all(),
        "Unknown store or missing city"
    )

    audit["utc_raw"] = int(utc.sum())

    audit["city_corrections"] = int(
        df.city.ne(city).sum()
    )

    df["city"] = city

    df = df.drop(
        columns=["created_at", "source_system"]
    )

    df = df.drop_duplicates().copy()

    check(
        df.order_id.is_unique,
        "Repeated IDs have conflicting business values"
    )

    audit["duplicates_removed"] = len(raw) - len(df)

    audit["unique_transactions"] = len(df)

    return df


def reconcile(df, audit):
    audit["tests_removed"] = int(df.is_test.sum())

    genuine = df.loc[~df.is_test]

    audit["cancellations_excluded"] = int(
        genuine.status.eq("CANCELLED").sum()
    )

    delivered = genuine.loc[
        genuine.status.eq("DELIVERED")
    ].copy()

    refunds = genuine.loc[
        genuine.status.eq("REFUNDED")
    ].copy()

    audit["refund_rows"] = len(refunds)

    audit["refunds_after_window"] = int(
        refunds.created_at_ist.ge(END).sum()
    )

    check(
        refunds.order_id.str.endswith("-R").all()
        and refunds.gmv.lt(0).all(),
        "Invalid refund"
    )

    refunds["original_id"] = (
        refunds.order_id.str.removesuffix("-R")
    )

    original = delivered.set_index("order_id")

    for key in ["customer_id", "store_id"]:
        check(
            refunds.original_id.map(original[key])
            .eq(refunds[key]).all(),
            f"Missing or mismatched refund parent for {key}"
        )

    amounts = -refunds.groupby("original_id").gmv.sum()

    delivered["refund_amount"] = (
        delivered.order_id.map(amounts).fillna(0)
    )

    delivered["net_gmv"] = (
        delivered.gmv - delivered.refund_amount
    ).round(2)

    check(
        delivered.gmv.gt(0).all()
        and delivered.discount.between(0, delivered.gmv).all()
        and delivered.delivery_fee.ge(0).all()
        and delivered.net_gmv.ge(0).all(),
        "Invalid financial values"
    )

    check(
        delivered.promised_minutes.gt(0).all()
        and delivered.delivered_minutes.gt(0).all(),
        "Missing or invalid delivery duration"
    )

    check(
        abs(delivered.refund_amount.sum() + refunds.gmv.sum()) < 0.005,
        "Refund mismatch"
    )

    audit["delivered"] = len(delivered)

    return delivered


def enrich(df, tables):
    ts = df.created_at_ist

    df["order_date"] = ts.dt.date

    df["hour"] = ts.dt.hour

    df["hour_band"] = df.hour.lt(4).map({
        True: "Night",
        False: "Day"
    })

    df["week_start"] = (
        ts.dt.normalize()
        - pd.to_timedelta(ts.dt.weekday, unit="D")
    )

    df["week_number"] = (ts - START).dt.days // 7 + 1

    df["since_launch"] = ts.ge(LAUNCH)

    df["launch_week"] = (
        (df.week_number - 8)
        .where(df.since_launch)
        .astype("Int64")
    )

    df["on_time"] = df.delivered_minutes.le(
        df.promised_minutes
    )

    check(
        df.customer_id.isin(tables["customers"].customer_id).all(),
        "Unknown customer"
    )

    check(
        df.rider_id.isin(tables["riders"].rider_id).all(),
        "Unknown rider"
    )

    for name, key in [
        ("experiment_assignment", "customer_id"),
        ("cost_rider_by_hour", "hour")
    ]:
        df = df.merge(
            tables[name],
            how="left",
            on=key,
            validate="many_to_one",
            indicator=True
        )

        check(
            df["_merge"].eq("both").all(),
            f"Unmatched rows in {name}"
        )

        df = df.drop(columns="_merge")

    enabled = df.store_id.map(
        tables["stores"].set_index("store_id").night_enabled
    )

    check(
        enabled[df.hour_band.eq("Night")].eq(True).all(),
        "Night order at disabled store"
    )

    check(
        df.order_id.is_unique,
        "Order multiplication after joins"
    )

    return df


def validate(df, audit):
    post = df.loc[df.since_launch]

    audit["post_launch"] = len(post)

    audit["night_since_launch"] = int(
        post.hour_band.eq("Night").sum()
    )

    audit["day_since_launch"] = int(
        post.hour_band.eq("Day").sum()
    )

    audit["gmv"] = round(float(df.gmv.sum()), 2)

    audit["refunds"] = round(
        float(df.refund_amount.sum()), 2
    )

    audit["net_gmv"] = round(float(df.net_gmv.sum()), 2)

    expected = dict(
        raw_rows=340249,
        utc_raw=102224,
        city_corrections=102359,
        duplicates_removed=3702,
        unique_transactions=336547,
        tests_removed=900,
        cancellations_excluded=8661,
        refund_rows=10005,
        delivered=316981,
        post_launch=173726,
        night_since_launch=29343,
        day_since_launch=144383,
        gmv=179631206.20,
        refunds=3374553.45,
        net_gmv=176256652.75
    )

    for name, target in expected.items():
        check(
            audit[name] == target,
            f"{name}: got {audit[name]}, expected {target}"
        )


def export(tables, audit):
    OUT.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(dir=OUT) as temp:
        stage = Path(temp)

        with duckdb.connect(str(stage / "zippto.duckdb")) as db:

            for name, frame in tables.items():
                path = stage / f"{name}.parquet"

                frame.to_parquet(
                    path,
                    index=False,
                    engine="pyarrow",
                    compression="zstd"
                )

                db.read_parquet(str(path)).create(name)

                count = db.execute(
                    f"SELECT count(*) FROM {name}"
                ).fetchall()[0][0]

                check(
                    count == len(frame),
                    f"Export row mismatch for {name}"
                )

            db.execute("""
                CREATE VIEW launch_orders AS
                SELECT *
                FROM orders_clean
                WHERE since_launch
            """)

            db.execute("""
                CREATE VIEW night_orders AS
                SELECT *
                FROM launch_orders
                WHERE hour_band = 'Night'
            """)

            row = db.execute("""
                SELECT
                    count(DISTINCT order_id),
                    round(sum(net_gmv), 2),
                    (SELECT count(*) FROM night_orders)
                FROM orders_clean
            """).fetchall()[0]

            check(
                row == (
                    audit["delivered"],
                    audit["net_gmv"],
                    audit["night_since_launch"]
                ),
                "DuckDB reconciliation failed"
            )

        (stage / "cleaning_audit.json").write_text(
            json.dumps(audit, indent=2),
            encoding="utf-8"
        )

        for path in stage.iterdir():
            path.replace(OUT / path.name)


def main():
    raw, tables = load_sources()

    audit = {"raw_rows": len(raw)}

    unique = normalize(raw, tables["stores"], audit)

    delivered = reconcile(unique, audit)

    clean = enrich(delivered, tables)

    validate(clean, audit)

    tables["orders_clean"] = clean

    export(tables, audit)

    print(json.dumps(audit, indent=2))

    print(f"All checks passed. Outputs saved in {OUT}")


if __name__ == "__main__":
    main()