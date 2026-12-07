SELECT product_sk,branch_id,date_key FROM gold.fct_inventory_snapshot JOIN gold.dim_date USING(date_key) WHERE last_purchase_date>calendar_date OR last_sale_date>calendar_date;
