SELECT b.branch_id,b.branch_name,p.brand,f.department,count(*) AS products,sum(f.inventory_value) AS inventory_value,count(*) FILTER (WHERE f.cost_estimated) AS estimated_cost_products
FROM gold.fct_inventory_snapshot f JOIN gold.dim_branch b USING(branch_id) JOIN gold.dim_product p USING(product_sk) JOIN gold.dim_date d USING(date_key)
WHERE d.calendar_date=%(snapshot_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s) AND (%(brand)s::text IS NULL OR p.brand=%(brand)s) AND (%(department)s::text IS NULL OR f.department=%(department)s)
GROUP BY b.branch_id,b.branch_name,p.brand,f.department ORDER BY inventory_value DESC;
