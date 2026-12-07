INSERT INTO gold.fct_inventory_snapshot(product_sk,branch_id,date_key,stock_quantity,last_unit_cost,currency,department,last_purchase_date,last_sale_date,data_origin,cost_estimated,source_raw_id)
SELECT p.product_sk,s.branch_id,d.date_key,s.stock_quantity,s.last_unit_cost_mxn,s.currency,s.department,s.last_purchase_date,s.last_sale_date,s.data_origin,s.cost_estimated,s.source_raw_id
FROM silver.inventory_snapshots s JOIN gold.dim_product p USING(product_code) JOIN gold.dim_date d ON d.calendar_date=s.snapshot_date
WHERE s.source_raw_id>=current_setting('pipeline.lower')::bigint AND s.source_raw_id<current_setting('pipeline.upper')::bigint
ON CONFLICT(product_sk,branch_id,date_key) DO NOTHING;
