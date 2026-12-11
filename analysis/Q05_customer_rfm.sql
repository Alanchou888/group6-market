WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), activity AS (
 SELECT user_id,count(*) frequency,sum(total_amount) monetary,max(completed_time) latest FROM orders WHERE status='Completed' AND completed_time<CAST(:analysis_end AS timestamptz) GROUP BY user_id),
scored AS (SELECT *,CAST(:reference_date AS date)-(latest AT TIME ZONE 'Asia/Taipei')::date days_since_last_in_dataset,
 ntile(4) OVER(ORDER BY monetary,user_id) monetary_quartile,ntile(4) OVER(ORDER BY frequency,user_id) frequency_quartile,
 round(100.0*monetary/nullif(sum(monetary) OVER(),0),5) revenue_share_pct FROM activity)
SELECT *,CASE WHEN days_since_last_in_dataset<=14 AND frequency>=20 THEN '近期高頻'
 WHEN days_since_last_in_dataset<=14 THEN '近期一般' WHEN days_since_last_in_dataset<=35 THEN '待喚回' ELSE '長期未回購' END segment FROM scored ORDER BY monetary DESC,user_id;
