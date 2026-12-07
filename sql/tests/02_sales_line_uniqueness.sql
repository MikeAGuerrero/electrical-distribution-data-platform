SELECT document_number,product_sk FROM gold.fct_sales GROUP BY document_number,product_sk HAVING count(*)>1;
