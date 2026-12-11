WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz))
SELECT extract(isodow FROM order_time AT TIME ZONE 'Asia/Taipei') weekday,extract(hour FROM order_time AT TIME ZONE 'Asia/Taipei') AS hour,count(*) orders,
 coalesce(sum(total_amount) FILTER(WHERE status='Completed'),0) revenue,round(100.0*count(*) FILTER(WHERE status='Completed')/count(*),2) completed_pct,
 round(100.0*count(*) FILTER(WHERE status='Cancelled')/count(*),2) cancelled_pct FROM orders GROUP BY 1,2 ORDER BY 1,2;
