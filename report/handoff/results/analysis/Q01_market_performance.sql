WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), sales AS (
 SELECT market_id,count(*) FILTER(WHERE status='Completed') completed_orders,coalesce(sum(total_amount) FILTER(WHERE status='Completed'),0) revenue,count(DISTINCT user_id) FILTER(WHERE status='Completed') buyers FROM orders GROUP BY market_id
), sessions AS (SELECT market_id,sum(extract(epoch FROM end_time-start_time)) duration_seconds FROM event_session GROUP BY market_id), compared AS (
 SELECT m.market_id,m.market_name,m.venue_id,m.start_date,m.status,s.duration_seconds,coalesce(x.completed_orders,0) completed_orders,coalesce(x.revenue,0) revenue,coalesce(x.buyers,0) buyers,
 lag(x.revenue) OVER(PARTITION BY m.venue_id,split_part(m.market_name,'｜',1),extract(isodow FROM m.start_date),s.duration_seconds ORDER BY m.start_date,m.market_id) previous_comparable_revenue
 FROM scope m JOIN sessions s USING(market_id) LEFT JOIN sales x USING(market_id) WHERE m.status='Finished')
SELECT *,round(revenue/nullif(completed_orders,0),2) basket,round(100.0*(revenue/NULLIF(previous_comparable_revenue,0)-1),2) venue_growth_pct FROM compared ORDER BY revenue DESC,market_id;
