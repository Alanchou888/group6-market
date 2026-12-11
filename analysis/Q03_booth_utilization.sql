WITH sales AS (
 SELECT assignment_id,sum(total_amount) AS revenue FROM customer_order WHERE status='Completed' GROUP BY assignment_id
)
SELECT b.market_id,count(*) AS physical_booths,count(a.assignment_id) AS active_booths,
 round(100.0*count(a.assignment_id)/nullif(count(*),0),2) AS allocated_pct,
 round(coalesce(sum(s.revenue),0)/nullif(count(a.assignment_id),0),2) AS revenue_per_active_booth,
 count(*) FILTER(WHERE a.assignment_id IS NOT NULL AND s.assignment_id IS NULL) AS zero_sales_booths
FROM booth b LEFT JOIN booth_assignment a ON a.booth_id=b.booth_id AND a.status='Active'
 LEFT JOIN sales s USING(assignment_id) GROUP BY b.market_id ORDER BY b.market_id;
