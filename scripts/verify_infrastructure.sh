#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
docker compose config --quiet
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
DO $$
DECLARE actual text[]; expected text[] := ARRAY[
'bronze.catalog_raw','bronze.inventory_raw','bronze.sales_events_raw',
'control.checkpoints','control.rejected_rows','control.run_log',
'gold.dim_branch','gold.dim_date','gold.dim_product','gold.fct_inventory_snapshot','gold.fct_sales',
'silver.inventory_snapshots','silver.products','silver.sales_lines'];
BEGIN
  SELECT array_agg(table_schema||'.'||table_name ORDER BY table_schema COLLATE "C",table_name COLLATE "C") INTO actual
  FROM information_schema.tables WHERE table_schema IN ('bronze','silver','gold','control') AND table_type='BASE TABLE';
  IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION 'Unexpected tables: %', actual; END IF;
  IF EXISTS (SELECT 1 FROM information_schema.tables t WHERE t.table_schema IN ('bronze','silver','gold','control') AND t.table_type='BASE TABLE' AND NOT EXISTS (SELECT 1 FROM information_schema.table_constraints c WHERE c.table_schema=t.table_schema AND c.table_name=t.table_name AND c.constraint_type='PRIMARY KEY')) THEN
    RAISE EXCEPTION 'A table has no primary key';
  END IF;
END $$;
SELECT table_schema, count(*) AS tables FROM information_schema.tables
WHERE table_schema IN ('bronze','silver','gold','control') AND table_type='BASE TABLE' GROUP BY 1 ORDER BY 1;
SQL
# Read-only check of topic existence and partition count.
result=$(docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:29092 --describe --topic sales_events)
printf '%s\n' "$result"
if ! grep -Eq 'PartitionCount:[[:space:]]*1([[:space:]]|$)' <<< "$result"; then
  echo 'FAIL: sales_events missing or unexpected partition count' >&2; exit 1
fi
printf '\nPASS: infrastructure, 14 tables, primary keys and Kafka topic\n'
