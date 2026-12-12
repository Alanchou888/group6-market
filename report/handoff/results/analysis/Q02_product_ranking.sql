WITH scope AS (SELECT * FROM market_event WHERE start_date>=CAST(:analysis_start AS date) AND end_date<CAST(:analysis_end AS date) AND (NOT :history_only OR description LIKE '%[history-v2]%')),
orders AS (SELECT o.*,b.market_id FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id) JOIN scope m USING(market_id) WHERE o.order_time>=CAST(:analysis_start AS timestamptz) AND o.order_time<CAST(:analysis_end AS timestamptz)), sales AS (
 SELECT p.category_id,p.product_id,p.product_name,sum(i.qty) qty,sum(i.qty*i.unit_price) revenue FROM order_item i JOIN orders o USING(order_id) JOIN product p USING(product_id) WHERE o.status='Completed' GROUP BY p.category_id,p.product_id,p.product_name)
 SELECT c.category_name,s.*,rank() OVER(PARTITION BY s.category_id ORDER BY revenue DESC) category_rank,
 sum(revenue) OVER(PARTITION BY s.category_id) category_revenue,
 round(100.0*sum(revenue) OVER(PARTITION BY s.category_id)/nullif(sum(revenue) OVER(),0),4) category_share_pct,
 round(100.0*revenue/nullif(sum(revenue) OVER(),0),4) total_share_pct FROM sales s JOIN product_category c USING(category_id) ORDER BY revenue DESC,product_id;
