SELECT event_id FROM gold.fct_sales GROUP BY event_id HAVING count(*)>1;
