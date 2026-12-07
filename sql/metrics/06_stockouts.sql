WITH demand AS (
 SELECT f.branch_id,f.product_sk,sum(f.net_quantity) AS demand_quantity FROM gold.fct_sales f JOIN gold.dim_date d USING(date_key)
 WHERE d.calendar_date BETWEEN (%(snapshot_date)s::date-interval '18 months') AND %(snapshot_date)s AND (%(branch_id)s::int IS NULL OR f.branch_id=%(branch_id)s) AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s)
 GROUP BY f.branch_id,f.product_sk HAVING sum(f.net_quantity)>0
)
SELECT b.branch_id,b.branch_name,p.product_code,p.description,p.brand,p.unit,f.stock_quantity,x.demand_quantity
FROM gold.fct_inventory_snapshot f JOIN gold.dim_date d USING(date_key) JOIN gold.dim_branch b USING(branch_id) JOIN gold.dim_product p USING(product_sk) JOIN demand x USING(branch_id,product_sk)
WHERE d.calendar_date=%(snapshot_date)s AND f.department='STOCK' AND f.stock_quantity=0 AND (%(origin)s::text IS NULL OR f.data_origin=%(origin)s) AND (%(brand)s::text IS NULL OR p.brand=%(brand)s) AND (%(department)s::text IS NULL OR f.department=%(department)s)
ORDER BY x.demand_quantity DESC,p.product_code;
