"""Shared read-only query interface for the Step 5 dashboard."""
from datetime import date
from pathlib import Path
from psycopg.rows import dict_row
ROOT=Path(__file__).resolve().parents[1]
FILES={p.stem.split('_',1)[0]:p for p in (ROOT/'sql'/'metrics').glob('*.sql')}

def query(conn,metric,*,start_date,end_date,snapshot_date,branch_id=None,origin=None,brand=None,department=None):
    params=dict(start_date=start_date,end_date=end_date,snapshot_date=snapshot_date,branch_id=branch_id,origin=origin,brand=brand,department=department)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FILES[str(metric).zfill(2)].read_text(),params)
        return cur.fetchall()
