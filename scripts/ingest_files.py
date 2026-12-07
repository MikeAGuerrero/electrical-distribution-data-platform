"""Whole-file atomic delivery to Bronze, retaining CSV field strings."""
import csv
from psycopg.types.json import Jsonb
from ingestion_common import checkpoint, save_checkpoint, require_hash, BRANCH_KEY

BRANCHES = [(1,'JUAREZ'),(2,'CASTELLON'),(3,'NUEVO LEON'),(4,'ISLAS AGRARIAS'),(5,'PEÑASCO'),(6,'OBREGON'),(7,'HERMOSILLO')]
CATALOG_FIELDS = 'product_code description brand model unit supplier data_origin'.split()
INVENTORY_FIELDS = 'snapshot_date branch_id product_code stock_quantity last_purchase_date last_sale_date last_unit_cost_mxn currency department data_origin cost_estimated'.split()


def file_key(table, digest):
    return f'file:{table}:{digest}'


def read_csv(path, fields):
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != fields:
            raise ValueError(f'Unexpected CSV header: {path.name}')
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f'Invalid CSV structure: {path.name}')
            yield row


def ingest_branches(conn, path, digest, stats):
    pos, meta = checkpoint(conn, BRANCH_KEY)
    if pos:
        if meta['sha256'] != digest:
            raise ValueError('Fixed branch catalog changed')
        stats.message = 'already registered'
        return
    require_hash(path,digest)
    rows = list(read_csv(path,['branch_id','branch_name']))
    stats.read = len(rows)
    # Names fixed by RFC; store source as checkpoint metadata, not an extra table.
    if [(int(r['branch_id']),r['branch_name']) for r in rows] != BRANCHES:
        raise ValueError('Branch catalog differs from RFC')
    with conn.transaction():
        save_checkpoint(conn, BRANCH_KEY, 1, {'sha256':digest,'rows':rows})
    stats.written = len(rows)
    stats.message = 'seven branches recorded in control metadata'


def ingest_csv(conn, path, digest, table, expected, stats):
    if table not in ('catalog_raw','inventory_raw'):
        raise ValueError('Invalid Bronze target')
    key = file_key(table,digest)
    if checkpoint(conn,key)[0]:
        stats.message = 'delivery already loaded'
        return
    require_hash(path,digest)
    fields = CATALOG_FIELDS if table == 'catalog_raw' else INVENTORY_FIELDS
    statement = f'''INSERT INTO bronze.{table}(source_file,file_sha256,row_number,payload)
        VALUES (%s,%s,%s,%s) ON CONFLICT(file_sha256,row_number) DO NOTHING'''
    written = 0
    with conn.transaction():
        with conn.cursor() as cur:
            batch = []
            for i,row in enumerate(read_csv(path,fields),1):
                batch.append((path.name,digest,i,Jsonb(row)))
                stats.read += 1
                if len(batch) == 2000:
                    cur.executemany(statement,batch)
                    written += cur.rowcount
                    batch.clear()
            if batch:
                cur.executemany(statement,batch)
                written += cur.rowcount
        if stats.read != expected:
            raise ValueError(f'Row count mismatch: {path.name}')
        save_checkpoint(conn,key,1,{'file':path.name,'rows':stats.read,'sha256':digest})
    stats.written = written
    stats.skipped = stats.read - written
