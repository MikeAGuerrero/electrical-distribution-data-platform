WITH observed AS (
 SELECT f.branch_id,f.product_sk,max(d.calendar_date) AS last_observed_sale
 FROM gold.fct_sales f JOIN gold.dim_date d USING(date_key)
 WHERE f.document_type IN ('F','N') AND d.calendar_date<=%(snapshot_date)s
 GROUP BY f.branch_id,f.product_sk
)
SELECT b.branch_id,b.branch_name,p.product_code,p.description,p.brand,f.department,f.stock_quantity,f.inventory_value,f.last_purchase_date,f.last_sale_date,o.last_observed_sale,
 (o.last_observed_sale IS NOT NULL AND (f.last_sale_date IS NULL OR o.last_observed_sale>f.last_sale_date)) AS recency_discrepancy,
 CASE WHEN f.stock_quantity=0 THEN 'SIN EXISTENCIA'
 WHEN greatest(f.last_sale_date,o.last_observed_sale) >= d.calendar_date-interval '6 months' OR f.last_purchase_date >= d.calendar_date-interval '6 months' THEN 'SIN ALERTA'
 WHEN greatest(f.last_sale_date,o.last_observed_sale) IS NULL OR f.last_purchase_date IS NULL THEN 'SIN INFORMACION'
 WHEN greatest(f.last_sale_date,o.last_observed_sale) < d.calendar_date-interval '18 months' AND f.last_purchase_date < d.calendar_date-interval '18 months' THEN 'NULA'
 ELSE 'BAJA' END AS rotation
FROM gold.fct_inventory_snapshot f JOIN gold.dim_branch b USING(branch_id) JOIN gold.dim_product p USING(product_sk) JOIN gold.dim_date d USING(date_key) LEFT JOIN observed o USING(branch_id,product_sk)
WHERE d.calendar_date=%(snapshot_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s) AND (%(brand)s::text IS NULL OR p.brand=%(brand)s) AND (%(department)s::text IS NULL OR f.department=%(department)s)
ORDER BY f.inventory_value DESC,p.product_code;
