-- Zippto Night Owl v1.1 | DuckDB | Run from the project root after Phases 3 and 4.
-- launch_orders starts 28 Sep 2026 IST. night_orders covers 00:00 inclusive to 04:00 exclusive.
-- Q10 and Q11 intentionally read raw rows. The other questions use cleaned orders.
-- Keep each Q header on its own line for the Python runner.

-- Q01 | How many delivered orders remain after cleaning all 16 weeks?
SELECT COUNT(*) AS delivered_orders
FROM orders_clean;

-- Q02 | How do cities rank by net GMV since launch (INR)?
WITH cities AS (
    SELECT city, SUM(gmv - refund_amount) AS net_gmv
    FROM launch_orders
    GROUP BY city
)
SELECT RANK() OVER (ORDER BY net_gmv DESC) AS city_rank,
       city, ROUND(net_gmv, 2) AS net_gmv_inr
FROM cities
ORDER BY city_rank, city;

-- Q03 | What percentage of orders since launch were placed at night?
SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE hour_band = 'Night')
             / NULLIF(COUNT(*), 0), 4) AS night_share_pct
FROM launch_orders;

-- Q04 | What is the average gross order value by band since launch (INR)?
SELECT hour_band, ROUND(AVG(gmv), 2) AS aov_inr
FROM launch_orders
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q05 | What percentage of orders arrived on time by band since launch?
SELECT hour_band,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes
                              THEN 1 ELSE 0 END), 4) AS on_time_pct
FROM launch_orders
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q06 | What is contribution per order by band since launch (INR), including empty store-nights?
-- Expense rows have no order ID. SUM includes their cost and COUNT(order_id) skips them.
SELECT hour_band,
       ROUND(SUM(net_revenue - rider_cost - packaging_cost - store_cost)
             / NULLIF(COUNT(order_id), 0), 4) AS cm_per_order_inr
FROM margin_ledger
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q07 | Which city has the lowest contribution per night order since launch (INR)?
WITH cities AS (
    SELECT city, SUM(contribution_margin) / NULLIF(COUNT(order_id), 0) AS cm
    FROM margin_ledger
    WHERE hour_band = 'Night'
    GROUP BY city
)
SELECT city, ROUND(cm, 4) AS cm_per_order_inr
FROM cities
WHERE cm = (SELECT MIN(cm) FROM cities)
ORDER BY city;

-- Q08 | What percentage of night buyers placed at least two night orders since launch?
WITH buyers AS (
    SELECT customer_id, COUNT(*) AS n
    FROM night_orders
    GROUP BY customer_id
)
SELECT COUNT(*) FILTER (WHERE n >= 2) AS repeat_buyers,
       COUNT(*) AS night_buyers,
       ROUND(100.0 * COUNT(*) FILTER (WHERE n >= 2)
             / NULLIF(COUNT(*), 0), 4) AS repeat_pct
FROM buyers;

-- Q09 | What percentage of GMV was refunded by band since launch?
SELECT hour_band,
       ROUND(100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0), 4) AS refund_pct
FROM launch_orders
GROUP BY hour_band
ORDER BY hour_band DESC;

-- Q10 | How many excess transaction rows were removed before excluding test orders?
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicates_removed
FROM read_csv_auto('data/raw/orders.csv');

-- Q11 | How many raw timestamps were marked UTC?
-- Preserve the original text so timestamp parsing cannot discard the Z suffix.
SELECT COUNT(*) AS utc_raw_rows
FROM read_csv_auto('data/raw/orders.csv', types = {'created_at': 'VARCHAR'})
WHERE ends_with(created_at, 'Z');

-- Q12 | How many night orders per assigned user did each group place since launch, and what was the lift?
-- Start with all assigned users. COUNT(n.order_id) gives zero for a non-buyer.
WITH per_user AS (
    SELECT a.experiment_group, a.customer_id, COUNT(n.order_id) AS orders
    FROM experiment_assignment a
    LEFT JOIN night_orders n ON n.customer_id = a.customer_id
    GROUP BY a.experiment_group, a.customer_id
), rates AS (
    SELECT AVG(orders) FILTER (WHERE experiment_group = 'free_delivery') AS f,
           AVG(orders) FILTER (WHERE experiment_group = 'control') AS c
    FROM per_user
)
SELECT ROUND(f, 6) AS free_per_user, ROUND(c, 6) AS control_per_user,
       ROUND(100.0 * (f / NULLIF(c, 0) - 1), 4) AS lift_pct
FROM rates;
