WITH monthly AS (
 SELECT b.branch_id,b.branch_name,date_trunc('month',d.calendar_date)::date AS month,
 sum(f.net_sales_amount) AS net_sales,sum(f.gross_profit) AS gross_profit,
 CASE WHEN sum(f.net_sales_amount)>0 THEN 100*sum(f.gross_profit)/sum(f.net_sales_amount) END AS margin_pct,
 count(*) AS lines,count(*) FILTER (WHERE f.cost_estimated) AS estimated_cost_lines
 FROM gold.fct_sales f JOIN gold.dim_branch b USING(branch_id) JOIN gold.dim_date d USING(date_key) JOIN gold.dim_product p USING(product_sk)
 WHERE d.calendar_date BETWEEN %(start_date)s AND %(end_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s) AND (%(brand)s::text IS NULL OR p.brand=%(brand)s)
 GROUP BY b.branch_id,b.branch_name,date_trunc('month',d.calendar_date)::date
), periods AS (
 SELECT *, (month >= %(start_date)s AND month + interval '1 month' - interval '1 day' <= %(end_date)s) AS full_month FROM monthly
), comparison AS (
 SELECT *,lag(net_sales) OVER(PARTITION BY branch_id ORDER BY month) AS previous_sales,
 lag(month) OVER(PARTITION BY branch_id ORDER BY month) AS previous_month,
 lag(full_month) OVER(PARTITION BY branch_id ORDER BY month) AS previous_full_month FROM periods
)
SELECT branch_id,branch_name,month,net_sales,gross_profit,margin_pct,lines,estimated_cost_lines,full_month,
 CASE WHEN full_month AND previous_full_month AND previous_month=month-interval '1 month' AND previous_sales>0 THEN 100*(net_sales-previous_sales)/previous_sales END AS growth_pct
FROM comparison ORDER BY month,branch_id;
