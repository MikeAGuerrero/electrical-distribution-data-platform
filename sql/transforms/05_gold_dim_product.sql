INSERT INTO gold.dim_product(product_code,description,brand,model,unit,supplier,data_origin)
SELECT product_code,description,brand,model,unit,supplier,data_origin FROM silver.products
WHERE source_raw_id >= current_setting('pipeline.lower')::bigint AND source_raw_id < current_setting('pipeline.upper')::bigint
ON CONFLICT(product_code) DO UPDATE SET description=EXCLUDED.description,brand=EXCLUDED.brand,model=EXCLUDED.model,unit=EXCLUDED.unit,supplier=EXCLUDED.supplier,data_origin=EXCLUDED.data_origin
WHERE (gold.dim_product.description,gold.dim_product.brand,gold.dim_product.model,gold.dim_product.unit,gold.dim_product.supplier,gold.dim_product.data_origin)
 IS DISTINCT FROM (EXCLUDED.description,EXCLUDED.brand,EXCLUDED.model,EXCLUDED.unit,EXCLUDED.supplier,EXCLUDED.data_origin);
