SELECT b.branch_id,b.branch_name,sum(f.net_sales_amount) AS net_sales,sum(f.total_cost) AS total_cost,sum(f.gross_profit) AS gross_profit,
 CASE WHEN sum(f.net_sales_amount)>0 THEN 100*sum(f.gross_profit)/sum(f.net_sales_amount) END AS margin_pct,
 count(*) AS lines,count(*) FILTER (WHERE f.cost_estimated) AS estimated_cost_lines
FROM gold.fct_sales f JOIN gold.dim_branch b USING(branch_id) JOIN gold.dim_date d USING(date_key) JOIN gold.dim_product p USING(product_sk)
WHERE d.calendar_date BETWEEN %(start_date)s AND %(end_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s) AND (%(brand)s::text IS NULL OR p.brand=%(brand)s)
GROUP BY b.branch_id,b.branch_name ORDER BY net_sales DESC;
