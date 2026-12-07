-- Dates observed in the new input only; extend the continuous calendar at either end.
WITH dates AS (
 SELECT sale_date AS d FROM silver.sales_lines WHERE source_raw_id >= current_setting('pipeline.sales_lower')::bigint AND source_raw_id < current_setting('pipeline.sales_upper')::bigint
 UNION ALL SELECT snapshot_date FROM silver.inventory_snapshots WHERE source_raw_id >= current_setting('pipeline.inventory_lower')::bigint AND source_raw_id < current_setting('pipeline.inventory_upper')::bigint
), bounds AS (SELECT min(d) AS lo,max(d) AS hi FROM dates), existing AS (SELECT min(calendar_date) AS lo,max(calendar_date) AS hi FROM gold.dim_date), days AS (
 SELECT g::date AS d FROM bounds b CROSS JOIN existing e CROSS JOIN LATERAL generate_series(LEAST(b.lo,e.lo)::timestamp,GREATEST(b.hi,e.hi)::timestamp,interval '1 day') g
 WHERE b.lo IS NOT NULL AND (e.lo IS NULL OR g::date<e.lo OR g::date>e.hi)
)
INSERT INTO gold.dim_date(date_key,calendar_date,day_of_month,month,quarter,year,iso_week,iso_year)
SELECT to_char(d,'YYYYMMDD')::integer,d,extract(day from d),extract(month from d),extract(quarter from d),extract(year from d),extract(week from d),extract(isoyear from d) FROM days ON CONFLICT DO NOTHING;
