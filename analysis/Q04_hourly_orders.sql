SELECT extract(isodow FROM order_time AT TIME ZONE 'Asia/Taipei') AS weekday,
 extract(hour FROM order_time AT TIME ZONE 'Asia/Taipei') AS hour,count(*) AS orders,
 sum(total_amount) FILTER(WHERE status='Completed') AS revenue,
 round(100.0*count(*) FILTER(WHERE status='Completed')/count(*),2) AS completed_pct,
 round(100.0*count(*) FILTER(WHERE status='Cancelled')/count(*),2) AS cancelled_pct
FROM customer_order GROUP BY 1,2 ORDER BY 1,2;
