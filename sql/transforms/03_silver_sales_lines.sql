-- Reject unknown product references before insertion.
UPDATE stage_rows t SET disposition='unknown_product' WHERE NOT EXISTS (SELECT 1 FROM silver.products p WHERE p.product_code=t.product_code);
-- Existing document header takes precedence; otherwise earliest valid raw row establishes it.
WITH incoming AS (
 SELECT DISTINCT ON (document_number) document_number,branch_id,sale_date,document_type,customer_id,seller_id,payment_type
 FROM stage_rows WHERE disposition IS NULL ORDER BY document_number,source_raw_id
), existing AS (
 SELECT DISTINCT ON (s.document_number) s.document_number,s.branch_id,s.sale_date,s.document_type,s.customer_id,s.seller_id,s.payment_type
 FROM silver.sales_lines s JOIN incoming i USING(document_number) ORDER BY s.document_number,s.source_raw_id
), headers AS (
 SELECT * FROM existing UNION ALL SELECT * FROM incoming i WHERE NOT EXISTS (SELECT 1 FROM existing e WHERE e.document_number=i.document_number)
)
UPDATE stage_rows t SET disposition='document_header_conflict' FROM headers h
WHERE t.disposition IS NULL AND t.document_number=h.document_number AND
 ROW(t.branch_id,t.sale_date,t.document_type,t.customer_id,t.seller_id,t.payment_type)
 IS DISTINCT FROM ROW(h.branch_id,h.sale_date,h.document_type,h.customer_id,h.seller_id,h.payment_type);
-- Exclude identities already present, then retain first candidate per event and folio/SKU.
WITH new_rows AS (
 SELECT t.* FROM stage_rows t WHERE disposition IS NULL
 AND NOT EXISTS (SELECT 1 FROM silver.sales_lines s WHERE s.event_id=t.event_id)
 AND NOT EXISTS (SELECT 1 FROM silver.sales_lines s WHERE s.document_number=t.document_number AND s.product_code=t.product_code)
), first_event AS (
 SELECT DISTINCT ON(event_id) * FROM new_rows ORDER BY event_id,source_raw_id
), first_line AS (
 SELECT DISTINCT ON(document_number,product_code) * FROM first_event ORDER BY document_number,product_code,source_raw_id
)
INSERT INTO silver.sales_lines (event_id,schema_version,document_number,document_type,branch_id,product_code,customer_id,seller_id,payment_type,sale_date,quantity,sales_amount_mxn,total_cost_mxn,gross_profit_mxn,data_origin,cost_estimated,source_raw_id)
SELECT event_id,schema_version,document_number,document_type,branch_id,product_code,customer_id,seller_id,payment_type,sale_date,quantity,sales_amount_mxn,total_cost_mxn,gross_profit_mxn,data_origin,cost_estimated,source_raw_id FROM first_line
ON CONFLICT DO NOTHING;
UPDATE stage_rows t SET disposition=CASE WHEN s.source_raw_id=t.source_raw_id THEN 'written'
 WHEN (to_jsonb(s)-'source_raw_id'-'net_quantity')=(to_jsonb(t)-'source_raw_id'-'disposition') THEN 'skipped' ELSE 'event_conflict' END
FROM silver.sales_lines s WHERE t.disposition IS NULL AND t.event_id=s.event_id;
UPDATE stage_rows SET disposition='line_identity_conflict' WHERE disposition IS NULL;
