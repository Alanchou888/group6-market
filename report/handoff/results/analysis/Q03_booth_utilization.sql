WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), sales AS (SELECT assignment_id,sum(total_amount) revenue FROM orders WHERE status='Completed' GROUP BY assignment_id),
per_booth AS (SELECT b.market_id,b.booth_id,count(a.assignment_id) FILTER(WHERE a.status='Active') active,count(a.assignment_id) ever_allocations,coalesce(sum(s.revenue),0) revenue
 FROM booth b JOIN scope m USING(market_id) LEFT JOIN booth_assignment a USING(booth_id) LEFT JOIN sales s USING(assignment_id) GROUP BY b.market_id,b.booth_id)
SELECT market_id,count(*) physical_booths,count(*) FILTER(WHERE active>0) active_booths,count(*) FILTER(WHERE ever_allocations>0) ever_allocated_booths,
 round(100.0*count(*) FILTER(WHERE active>0)/nullif(count(*),0),2) current_allocated_pct,
 round(100.0*count(*) FILTER(WHERE ever_allocations>0)/nullif(count(*),0),2) historical_ever_allocated_pct,
 sum(revenue) revenue,round(sum(revenue)/nullif(count(*) FILTER(WHERE ever_allocations>0),0),2) revenue_per_ever_allocated_booth,
 count(*) FILTER(WHERE ever_allocations>0 AND revenue=0) zero_sales_booths FROM per_booth GROUP BY market_id ORDER BY market_id;
