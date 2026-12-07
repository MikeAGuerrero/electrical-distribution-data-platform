INSERT INTO gold.fct_sales(event_id,document_number,document_type,payment_type,product_sk,branch_id,date_key,quantity,net_sales_amount,total_cost,gross_profit,data_origin,cost_estimated,source_raw_id)
SELECT s.event_id,s.document_number,s.document_type,s.payment_type,p.product_sk,s.branch_id,d.date_key,s.quantity,s.sales_amount_mxn,s.total_cost_mxn,s.gross_profit_mxn,s.data_origin,s.cost_estimated,s.source_raw_id
FROM silver.sales_lines s JOIN gold.dim_product p USING(product_code) JOIN gold.dim_date d ON d.calendar_date=s.sale_date
WHERE s.source_raw_id>=current_setting('pipeline.lower')::bigint AND s.source_raw_id<current_setting('pipeline.upper')::bigint
ON CONFLICT(event_id) DO NOTHING;
