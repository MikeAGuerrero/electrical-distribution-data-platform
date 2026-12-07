UPDATE stage_rows t SET disposition='unknown_product' WHERE NOT EXISTS (SELECT 1 FROM silver.products p WHERE p.product_code=t.product_code);
INSERT INTO silver.inventory_snapshots (snapshot_date,branch_id,product_code,stock_quantity,last_purchase_date,last_sale_date,last_unit_cost_mxn,currency,department,data_origin,cost_estimated,source_raw_id)
SELECT DISTINCT ON (snapshot_date,branch_id,product_code) snapshot_date,branch_id,product_code,stock_quantity,last_purchase_date,last_sale_date,last_unit_cost_mxn,currency,department,data_origin,cost_estimated,source_raw_id
FROM stage_rows WHERE disposition IS NULL ORDER BY snapshot_date,branch_id,product_code,source_raw_id
ON CONFLICT (snapshot_date,branch_id,product_code) DO NOTHING;
UPDATE stage_rows t SET disposition=CASE WHEN s.source_raw_id=t.source_raw_id THEN 'written'
 WHEN (to_jsonb(s)-'source_raw_id')=(to_jsonb(t)-'source_raw_id'-'disposition') THEN 'skipped' ELSE 'snapshot_conflict' END
FROM silver.inventory_snapshots s WHERE t.disposition IS NULL AND (s.snapshot_date,s.branch_id,s.product_code)=(t.snapshot_date,t.branch_id,t.product_code);
