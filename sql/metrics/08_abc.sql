WITH sales AS (
 SELECT f.branch_id,f.product_sk,sum(f.net_sales_amount) AS net_sales FROM gold.fct_sales f JOIN gold.dim_date d USING(date_key)
 WHERE d.calendar_date BETWEEN %(start_date)s AND %(end_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s)
 GROUP BY f.branch_id,f.product_sk
), base AS (
 SELECT b.branch_id,b.branch_name,p.product_code,p.description,p.brand,coalesce(s.net_sales,0) AS net_sales FROM gold.dim_product p CROSS JOIN gold.dim_branch b LEFT JOIN sales s ON s.product_sk=p.product_sk AND s.branch_id=b.branch_id
 WHERE (%(branch_id)s::int IS NULL OR b.branch_id=%(branch_id)s)
), ranked AS (
 SELECT *,sum(greatest(net_sales,0)) OVER(PARTITION BY branch_id) AS total_positive,
 coalesce(sum(greatest(net_sales,0)) OVER(PARTITION BY branch_id ORDER BY net_sales DESC,product_code ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING),0) AS previous_amount FROM base
)
SELECT branch_id,branch_name,product_code,description,brand,net_sales,
 CASE WHEN net_sales>0 THEN 100*net_sales/NULLIF(total_positive,0) END AS share_pct,
 CASE WHEN net_sales>0 THEN 100*(previous_amount+net_sales)/NULLIF(total_positive,0) END AS cumulative_pct,
 CASE WHEN net_sales<=0 THEN 'SIN VENTA NETA POSITIVA' WHEN previous_amount<0.80*total_positive THEN 'A' WHEN previous_amount<0.95*total_positive THEN 'B' ELSE 'C' END AS abc_class
FROM ranked WHERE (%(brand)s::text IS NULL OR brand=%(brand)s) ORDER BY branch_id,net_sales DESC,product_code;
