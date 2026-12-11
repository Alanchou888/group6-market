WITH activity AS (
 SELECT user_id,count(*) AS frequency,sum(total_amount) AS monetary,max(completed_time) AS latest
 FROM customer_order WHERE status='Completed' GROUP BY user_id
)
SELECT *,ntile(4) OVER(ORDER BY monetary,user_id) AS monetary_quartile,
 ntile(4) OVER(ORDER BY frequency,user_id) AS frequency_quartile,
 round(100.0*monetary/sum(monetary) OVER(),3) AS revenue_share_pct,
 (max(latest) OVER() AT TIME ZONE 'Asia/Taipei')::date-(latest AT TIME ZONE 'Asia/Taipei')::date AS days_since_last_in_dataset
FROM activity ORDER BY monetary DESC,user_id;
