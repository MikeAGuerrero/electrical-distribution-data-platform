"""Test host WSL connections using .env (simple KEY=VALUE, no secrets printed)."""
from pathlib import Path
import os
import psycopg
from confluent_kafka.admin import AdminClient
import streamlit

root = Path(__file__).resolve().parents[1]
for line in (root / '.env').read_text().splitlines():
    if line.strip() and not line.lstrip().startswith('#') and '=' in line:
        key, value = line.split('=', 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"\''))
with psycopg.connect(host='127.0.0.1', port=int(os.getenv('POSTGRES_PORT','55432')),
                     user=os.getenv('POSTGRES_USER','warehouse_admin'),
                     password=os.getenv('POSTGRES_PASSWORD','local_dev_change_me'),
                     dbname=os.getenv('POSTGRES_DB','operations_warehouse'), connect_timeout=10) as conn:
    with conn.cursor() as cur:
        cur.execute('SELECT count(*) FROM information_schema.tables WHERE table_schema IN (%s,%s,%s,%s) AND table_type=%s', ('bronze','silver','gold','control','BASE TABLE'))
        assert cur.fetchone()[0] == 14, 'Unexpected warehouse table count'
metadata = AdminClient({'bootstrap.servers': 'localhost:'+os.getenv('KAFKA_PORT','19092')}).list_topics(timeout=15)
topic = metadata.topics.get('sales_events')
assert topic is not None and topic.error is None and len(topic.partitions) == 1, 'Kafka topic unavailable'
print(f'Streamlit import: {streamlit.__version__}')
print('PASS: Python connections to PostgreSQL and Kafka; Streamlit import')
