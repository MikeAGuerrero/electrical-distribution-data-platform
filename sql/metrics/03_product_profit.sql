SELECT p.product_code,p.description,p.brand,p.unit,sum(f.net_quantity) AS net_quantity,sum(f.net_sales_amount) AS net_sales,sum(f.gross_profit) AS gross_profit,
 CASE WHEN sum(f.net_sales_amount)>0 THEN 100*sum(f.gross_profit)/sum(f.net_sales_amount) END AS margin_pct
FROM gold.fct_sales f JOIN gold.dim_date d USING(date_key) JOIN gold.dim_product p USING(product_sk)
WHERE d.calendar_date BETWEEN %(start_date)s AND %(end_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s) AND (%(brand)s::text IS NULL OR p.brand=%(brand)s)
GROUP BY p.product_code,p.description,p.brand,p.unit ORDER BY net_sales DESC,p.product_code;
