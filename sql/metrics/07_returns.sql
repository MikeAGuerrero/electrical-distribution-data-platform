SELECT b.branch_id,b.branch_name,coalesce(sum(f.net_sales_amount) FILTER (WHERE f.document_type IN ('F','N')),0) AS gross_sales,
 -coalesce(sum(f.net_sales_amount) FILTER (WHERE f.document_type='DV'),0) AS return_amount,
 coalesce(sum(f.gross_profit) FILTER (WHERE f.document_type='DV'),0) AS return_profit_impact,
 100*(-coalesce(sum(f.net_sales_amount) FILTER (WHERE f.document_type='DV'),0))/NULLIF(sum(f.net_sales_amount) FILTER (WHERE f.document_type IN ('F','N')),0) AS return_rate_pct
FROM gold.fct_sales f JOIN gold.dim_branch b USING(branch_id) JOIN gold.dim_product p USING(product_sk) JOIN gold.dim_date d USING(date_key)
WHERE d.calendar_date BETWEEN %(start_date)s AND %(end_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s) AND (%(brand)s::text IS NULL OR p.brand=%(brand)s)
GROUP BY b.branch_id,b.branch_name ORDER BY return_amount DESC;
