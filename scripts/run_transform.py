"""Atomic incremental publication of Silver and Gold, with durable audit log."""
import argparse
import logging
from uuid import uuid4
from pathlib import Path
from psycopg.types.json import Jsonb
from ingestion_common import connect,lock,checkpoint,save_checkpoint,mode_config,MODE_KEY,BRANCH_KEY,Stats,setup_logging
from transform_validation import COLUMNS,parse,InvalidRow

ROOT=Path(__file__).resolve().parents[1]
SQL=ROOT/'sql'
SILVER=[('products','catalog_raw','01_silver_products.sql'),('inventory_snapshots','inventory_raw','02_silver_inventory_snapshots.sql'),('sales_lines','sales_events_raw','03_silver_sales_lines.sql')]
GOLD=[('dim_product','products','05_gold_dim_product.sql'),('fct_sales','sales_lines','07_gold_fct_sales.sql'),('fct_inventory_snapshot','inventory_snapshots','08_gold_fct_inventory_snapshot.sql')]

class SnapshotRejected(RuntimeError):
    def __init__(self,rows):
        super().__init__('Invalid/conflicting snapshot; publication rolled back')
        self.rows=rows

def key(layer,table): return f'transform:{layer}.{table}'
def setting(conn,name,value): conn.execute('SELECT set_config(%s,%s,true)',('pipeline.'+name,str(value)))
def sql(conn,name): return conn.execute((SQL/'transforms'/name).read_text())
def count(conn,table,lo,hi):
    return conn.execute(f'SELECT count(*) FROM silver.{table} WHERE source_raw_id >= %s AND source_raw_id < %s',(lo,hi)).fetchone()[0] if lo<hi else 0

def reject(conn,run_id,table,rows):
    if rows:
        with conn.cursor() as cur:
            cur.executemany('''INSERT INTO control.rejected_rows(run_id,source_table,source_raw_id,reason_code,detail)
             VALUES (%s,%s,%s,%s,%s) ON CONFLICT(source_table,source_raw_id,reason_code) DO NOTHING''',
             [(run_id,'bronze.'+table,raw_id,reason,'Contract or identity validation') for raw_id,reason in rows])

def silver_step(conn,run_id,table,raw,file,lo,hi,s):
    if lo>=hi: return
    cols=COLUMNS[table]; names=','.join(cols)
    conn.execute(f'CREATE TEMP TABLE stage_rows ON COMMIT DROP AS SELECT {names},NULL::text AS disposition FROM silver.{table} WHERE false')
    extra=',event_id' if table=='sales_lines' else ''
    with conn.cursor(name='raw_stream') as cur:
        cur.execute(f'SELECT raw_id,payload{extra} FROM bronze.{raw} WHERE raw_id >= %s AND raw_id < %s ORDER BY raw_id',(lo,hi))
        while rows:=cur.fetchmany(5000):
            good=[]; bad=[]
            for row in rows:
                s.read+=1
                try: good.append(parse(table,*row))
                except InvalidRow as exc: bad.append((row[0],str(exc)))
            if good:
                with conn.cursor() as out:
                    with out.copy(f'COPY stage_rows ({names}) FROM STDIN') as copy:
                        for row in good: copy.write_row(row)
            reject(conn,run_id,raw,bad); s.rejected+=len(bad)
    # Analyze temp table so joins plan appropriately even for the 218k-event dataset.
    conn.execute('ANALYZE stage_rows')
    sql(conn,file)
    groups=dict(conn.execute('SELECT disposition,count(*) FROM stage_rows GROUP BY disposition').fetchall())
    if None in groups: raise RuntimeError('Unclassified staged rows')
    s.written=groups.pop('written',0); s.skipped=groups.pop('skipped',0)
    s.rejected+=sum(groups.values())
    conn.execute('''INSERT INTO control.rejected_rows(run_id,source_table,source_raw_id,reason_code,detail)
      SELECT %s,%s,source_raw_id,disposition,'Contract or identity validation' FROM stage_rows
      WHERE disposition NOT IN ('written','skipped') ON CONFLICT(source_table,source_raw_id,reason_code) DO NOTHING''',(run_id,'bronze.'+raw))
    if s.read!=s.written+s.skipped+s.rejected: raise RuntimeError('Silver row reconciliation failed')
    # A partial or conflicting snapshot must never become the published inventory.
    s.message='; '.join(f'{k}={v}' for k,v in sorted(groups.items()))
    if table=='inventory_snapshots' and s.rejected:
        s.message='Invalid/conflicting snapshot; '+s.message
        raise SnapshotRejected(conn.execute("SELECT source_raw_id,reason_code FROM control.rejected_rows WHERE run_id=%s AND source_table=%s",(run_id,'bronze.'+raw)).fetchall())
    conn.execute('DROP TABLE stage_rows')
    save_checkpoint(conn,key('silver',table),hi,{'source':'bronze.'+raw})

def run(mode=None,run_id=None,fail_before_commit=False):
    mode,_,manifest=mode_config(mode); run_id=run_id or uuid4(); records=[]
    with connect() as conn,connect() as audit:
        lock(conn)
        if checkpoint(conn,MODE_KEY)[1].get('mode')!=mode: raise RuntimeError('Run ingestion for the selected mode first')
        if not checkpoint(conn,BRANCH_KEY)[0]: raise RuntimeError('Branch metadata missing')
        def step(name,keys,fn):
            before={k:checkpoint(conn,k)[0] for k in keys}
            log_id=audit.execute('INSERT INTO control.run_log(run_id,step,status,checkpoint_before) VALUES (%s,%s,\'running\',%s) RETURNING log_id',(run_id,name,Jsonb(before))).fetchone()[0]
            s=Stats(); rec=[log_id,name,keys,s,before,False]; records.append(rec)
            fn(s); rec[5]=True
        try:
            with conn.transaction():
                # Index source positions for incremental scans; does not change table count.
                for t,_,_ in SILVER:
                    conn.execute(f'CREATE INDEX IF NOT EXISTS step4_{t}_raw_idx ON silver.{t}(source_raw_id)')
                upper={t:conn.execute(f'SELECT coalesce(max(raw_id)+1,0) FROM bronze.{r}').fetchone()[0] for t,r,_ in SILVER}
                for t,r,f in SILVER:
                    k=key('silver',t); lo=checkpoint(conn,k)[0]; hi=upper[t]
                    if hi<lo: raise RuntimeError('Bronze source regressed')
                    step('silver.'+t,[k],lambda s,t=t,r=r,f=f,lo=lo,hi=hi:silver_step(conn,run_id,t,r,f,lo,hi,s))
                bk=key('gold','dim_branch')
                def branches(s):
                    if checkpoint(conn,bk)[0]: return
                    s.read=len(checkpoint(conn,BRANCH_KEY)[1]['rows']); s.written=sql(conn,'04_gold_dim_branch.sql').rowcount; s.skipped=s.read-s.written
                    save_checkpoint(conn,bk,1,{'source':BRANCH_KEY})
                step('gold.dim_branch',[bk],branches)
                def gold_step(t,source,file,s):
                    k=key('gold',t); lo=checkpoint(conn,k)[0]; hi=upper[source]
                    if hi<lo: raise RuntimeError('Gold source regressed')
                    if lo==hi:return
                    setting(conn,'lower',lo); setting(conn,'upper',hi)
                    s.read=count(conn,source,lo,hi); s.written=sql(conn,file).rowcount; s.skipped=s.read-s.written
                    if t.startswith('fct_') and s.written!=s.read: raise RuntimeError('Fact load did not match accepted Silver rows')
                    save_checkpoint(conn,k,hi,{'source':'silver.'+source})
                t,source,f=GOLD[0]; step('gold.'+t,[key('gold',t)],lambda s:gold_step(t,source,f,s))
                dk=[key('gold','dim_date:'+x) for x in ('sales','inventory')]
                def dates(s):
                    pairs=[('sales','sales_lines'),('inventory','inventory_snapshots')]
                    for (short,table),k in zip(pairs,dk):
                        lo=checkpoint(conn,k)[0]; hi=upper[table]
                        if hi<lo: raise RuntimeError('Calendar source regressed')
                        setting(conn,short+'_lower',lo);setting(conn,short+'_upper',hi);s.read+=count(conn,table,lo,hi)
                    if not any(checkpoint(conn,k)[0]<upper[table] for (_,table),k in zip(pairs,dk)):return
                    s.written=sql(conn,'06_gold_dim_date.sql').rowcount
                    s.message='Calendar extension: source rows and calendar days have different grains'
                    for (_,table),k in zip(pairs,dk): save_checkpoint(conn,k,upper[table],{'source':'silver.'+table})
                step('gold.dim_date',dk,dates)
                for t,source,f in GOLD[1:]: step('gold.'+t,[key('gold',t)],lambda s,t=t,source=source,f=f:gold_step(t,source,f,s))
                def tests(s):
                    for path in sorted((SQL/'tests').glob('*.sql')):
                        # All tests return bad rows; count only failures, not business records read.
                        n=conn.execute('SELECT count(*) FROM ('+path.read_text().strip().rstrip(';')+') AS bad').fetchone()[0]
                        s.read+=1;s.rejected+=n
                        if n:
                            s.message=f'Quality test failed: {path.name} ({n} bad rows)'
                            raise RuntimeError(s.message)
                        logging.info('PASS: %s',path.name)
                    s.message=f'{s.read} quality tests passed (read counts tests)'
                step('quality_tests',[],tests)
                if fail_before_commit: raise RuntimeError('Intentional failure before publication')
        except BaseException as exc:
            if isinstance(exc,SnapshotRejected):
                reject(audit,run_id,'inventory_raw',exc.rows)
            # Main transaction has rolled back; audit rows survive independently.
            finalize(audit,conn,records,False)
            raise
        finalize(audit,conn,records,True)
    print(f'PASS: Silver and Gold published | mode={mode} run_id={run_id}')
    return run_id

def finalize(audit,conn,records,success):
    for log_id,name,keys,s,before,complete in records:
        after={k:checkpoint(conn,k)[0] for k in keys}
        msg=s.message if success else f'ROLLED BACK; attempted written={s.written}; rejected={s.rejected}; '+('step finished before rollback' if complete else 'step failed')+'; '+s.message
        audit.execute('''UPDATE control.run_log SET finished_at=clock_timestamp(),rows_read=%s,rows_written=%s,rows_rejected=%s,rows_skipped=%s,status=%s,message=%s,checkpoint_after=%s WHERE log_id=%s''',
            (s.read,s.written if success else 0,s.rejected,s.skipped,'ok' if success else 'failed',msg,Jsonb(after),log_id))
        logging.info('step=%s status=%s read=%d written=%d rejected=%d skipped=%d %s',name,'ok' if success else 'failed',s.read,s.written if success else 0,s.rejected,s.skipped,msg)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=['fixture','private']);p.add_argument('--fail-before-commit',action='store_true');a=p.parse_args();setup_logging();run(a.mode,fail_before_commit=a.fail_before_commit)
