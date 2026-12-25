-- Zippto Night Owl: the 12 questions in SQL (DuckDB dialect, run from repo root)
-- Cleaning CTE shared by every query: city spellings normalised, UTC (legacy_pos, 'Z')
-- converted to IST, app timestamps already IST, duplicates removed by order_id
-- (keep the app copy), test orders removed, refunds (negative rows, id suffix '-R')
-- attached to the original delivered order.
CREATE OR REPLACE VIEW cleaned AS
WITH raw AS (SELECT * FROM read_csv_auto('orders.csv', types={'created_at':'VARCHAR'})),
norm AS (
  SELECT *,
    CASE lower(trim(city))
      WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
      WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
      WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
      WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city_clean,
    CASE WHEN created_at LIKE '%Z'
         THEN CAST(CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata' AS TIMESTAMP)
         ELSE CAST(created_at AS TIMESTAMP) END AS ts_ist,
    ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY source_system) AS rn
  FROM raw),
dedup AS (SELECT * FROM norm WHERE rn = 1 AND NOT is_test),
refunds AS (SELECT replace(order_id,'-R','') AS base_id, SUM(gmv) AS refund_gmv
            FROM dedup WHERE status='REFUNDED' GROUP BY 1)
SELECT d.*, COALESCE(r.refund_gmv,0) AS refund_gmv, d.gmv + COALESCE(r.refund_gmv,0) AS net_gmv,
       EXTRACT(hour FROM d.ts_ist) AS hour, EXTRACT(hour FROM d.ts_ist) < 4 AS night,
       d.ts_ist >= TIMESTAMP '2026-09-28' AS since_launch
FROM dedup d LEFT JOIN refunds r ON r.base_id = d.order_id
WHERE d.status = 'DELIVERED';

-- Q1 delivered orders after cleaning (all 16 weeks)
SELECT COUNT(*) AS q1_delivered_orders FROM cleaned;
-- Q2 net GMV by city since launch, ranked
SELECT city_clean, ROUND(SUM(net_gmv),2) AS net_gmv FROM cleaned
WHERE since_launch GROUP BY 1 ORDER BY 2 DESC;
-- Q3 night share since launch (%)
SELECT 100.0*SUM(CASE WHEN night THEN 1 ELSE 0 END)/COUNT(*) AS q3_night_share_pct
FROM cleaned WHERE since_launch;
-- Q4 AOV (GMV) night vs day since launch
SELECT night, AVG(gmv) AS aov FROM cleaned WHERE since_launch GROUP BY 1;
-- Q5 on-time % night vs day since launch
SELECT night, 100.0*AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_pct
FROM cleaned WHERE since_launch GROUP BY 1;
-- Q6 contribution margin per order night vs day since launch
-- net revenue = 0.22*(GMV-discount)+delivery_fee; minus rider(hour), packaging 7,
-- and night store cost 2300 x 16 night stores x 56 nights spread over night orders
WITH rider AS (SELECT * FROM read_csv_auto('cost_rider_by_hour.csv')),
m AS (SELECT c.*, 0.22*(c.gmv-c.discount)+c.delivery_fee - r.rider_cost_per_order - 7 AS margin_pre_store
      FROM cleaned c JOIN rider r ON r.hour = c.hour WHERE c.since_launch)
SELECT night, (SUM(margin_pre_store) - CASE WHEN night THEN 2300*16*56 ELSE 0 END)/COUNT(*) AS margin_per_order
FROM m GROUP BY 1;
-- Q7 city with most negative margin per night order (4 night stores per city)
WITH rider AS (SELECT * FROM read_csv_auto('cost_rider_by_hour.csv')),
m AS (SELECT c.*, 0.22*(c.gmv-c.discount)+c.delivery_fee - r.rider_cost_per_order - 7 AS margin_pre_store
      FROM cleaned c JOIN rider r ON r.hour = c.hour WHERE c.since_launch AND c.night)
SELECT city_clean, (SUM(margin_pre_store)-2300*4*56)/COUNT(*) AS margin_per_night_order
FROM m GROUP BY 1 ORDER BY 2;
-- Q8 night repeat rate (%)
SELECT 100.0*AVG(CASE WHEN n>=2 THEN 1 ELSE 0 END) AS q8_repeat_pct FROM
  (SELECT customer_id, COUNT(*) n FROM cleaned WHERE since_launch AND night GROUP BY 1);
-- Q9 refund rate (% of GMV) night vs day since launch
SELECT night, -100.0*SUM(refund_gmv)/SUM(gmv) AS refund_rate_pct
FROM cleaned WHERE since_launch GROUP BY 1;
-- Q10 duplicate order rows removed
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS q10_duplicates FROM read_csv_auto('orders.csv', types={'created_at':'VARCHAR'});
-- Q11 raw rows with UTC timestamps
SELECT COUNT(*) AS q11_utc_rows FROM read_csv_auto('orders.csv', types={'created_at':'VARCHAR'}) WHERE created_at LIKE '%Z';
-- Q12 experiment: night orders per assigned user + lift
WITH per_user AS (
  SELECT e.experiment_group, COUNT(c.order_id) AS night_orders
  FROM read_csv_auto('experiment_assignment.csv') e
  LEFT JOIN cleaned c ON c.customer_id=e.customer_id AND c.since_launch AND c.night
  GROUP BY e.customer_id, e.experiment_group)
SELECT experiment_group, AVG(night_orders) AS night_orders_per_user FROM per_user GROUP BY 1;
