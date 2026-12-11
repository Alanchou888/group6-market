WITH sales AS (
 SELECT p.category_id,p.product_id,p.product_name,sum(i.qty) AS qty,sum(i.qty*i.unit_price) AS revenue
 FROM order_item i JOIN customer_order o USING(order_id) JOIN product p USING(product_id)
 WHERE o.status='Completed' GROUP BY p.category_id,p.product_id,p.product_name
)
SELECT c.category_name,s.*,rank() OVER(PARTITION BY s.category_id ORDER BY revenue DESC) AS category_rank,
 round(100.0*revenue/nullif(sum(revenue) OVER(),0),3) AS total_share_pct
FROM sales s JOIN product_category c USING(category_id) ORDER BY revenue DESC,product_id;
