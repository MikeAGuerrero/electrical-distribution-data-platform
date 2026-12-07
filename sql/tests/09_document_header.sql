SELECT document_number FROM silver.sales_lines GROUP BY document_number HAVING count(DISTINCT ROW(branch_id,sale_date,document_type,customer_id,seller_id,payment_type))>1;
