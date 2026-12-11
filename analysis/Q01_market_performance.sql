WITH sales AS (
 SELECT b.market_id, count(*) AS orders, sum(o.total_amount) AS revenue,
 count(DISTINCT o.user_id) AS buyers
 FROM customer_order o JOIN booth_assignment a USING(assignment_id) JOIN booth b USING(booth_id)
 WHERE o.status='Completed' GROUP BY b.market_id
), capacity AS (
 SELECT b.market_id, count(*) AS booths, count(a.assignment_id) AS assigned
 FROM booth b LEFT JOIN booth_assignment a ON a.booth_id=b.booth_id AND a.status='Active'
 GROUP BY b.market_id
)
SELECT m.market_id,m.market_name,m.venue_id,m.start_date,coalesce(s.orders,0) AS completed_orders,
 coalesce(s.revenue,0) AS revenue, round(s.revenue/nullif(s.orders,0),2) AS basket,
 coalesce(s.buyers,0) AS buyers, c.booths,c.assigned,
 round(100.0*c.assigned/nullif(c.booths,0),2) AS utilization_pct,
 round(100.0*(s.revenue/NULLIF(lag(s.revenue) OVER(PARTITION BY m.venue_id ORDER BY m.start_date,m.market_id),0)-1),2) AS venue_growth_pct
FROM market_event m LEFT JOIN sales s USING(market_id) LEFT JOIN capacity c USING(market_id)
ORDER BY revenue DESC,m.market_id;
