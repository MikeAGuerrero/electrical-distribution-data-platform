-- Type 1 product dimension source: newest valid delivery wins.
INSERT INTO silver.products (product_code,description,brand,model,unit,supplier,data_origin,source_raw_id)
SELECT DISTINCT ON (product_code) product_code,description,brand,model,unit,supplier,data_origin,source_raw_id
FROM stage_rows ORDER BY product_code,source_raw_id DESC
ON CONFLICT (product_code) DO UPDATE SET description=EXCLUDED.description,brand=EXCLUDED.brand,
 model=EXCLUDED.model,unit=EXCLUDED.unit,supplier=EXCLUDED.supplier,data_origin=EXCLUDED.data_origin,source_raw_id=EXCLUDED.source_raw_id
WHERE silver.products.source_raw_id < EXCLUDED.source_raw_id;
UPDATE stage_rows t SET disposition=CASE WHEN s.source_raw_id=t.source_raw_id THEN 'written' ELSE 'skipped' END
FROM silver.products s WHERE s.product_code=t.product_code;
