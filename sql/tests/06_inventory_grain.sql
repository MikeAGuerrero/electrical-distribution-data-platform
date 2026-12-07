SELECT product_sk,branch_id,date_key FROM gold.fct_inventory_snapshot GROUP BY product_sk,branch_id,date_key HAVING count(*)>1;
