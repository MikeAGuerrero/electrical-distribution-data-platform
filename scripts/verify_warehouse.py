"""Manifest-based certification, query smoke tests, and persistent Gold fingerprints."""
import argparse,json,hashlib
from datetime import date
from pathlib import Path
from ingestion_common import connect,mode_config,checkpoint,MODE_KEY
from metrics import query
ROOT=Path(__file__).resolve().parents[1]
TABLES={'dim_branch':'branch_id','dim_product':'product_sk','dim_date':'date_key','fct_sales':'event_id','fct_inventory_snapshot':'product_sk,branch_id,date_key'}

def fingerprint(conn):
    return {t:{'count':r[0],'md5':r[1]} for t,k in TABLES.items() for r in [conn.execute(f"SELECT count(*),md5(coalesce(string_agg(md5(to_jsonb(t)::text),'' ORDER BY {k}),'')) FROM gold.{t} t").fetchone()]}

def verify(mode,batch,save,compare,noop):
    mode,_,m=mode_config(mode);v=m['validation'];demo=batch=='demo'; expected_sales=v['sales_initial']+(v['sales_demo_unique'] if demo else 0); expected_inventory=v['inventory_initial']+(v['inventory_demo'] if demo else 0)
    with connect() as conn,conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        assert checkpoint(conn,MODE_KEY)[1].get('mode')==mode,'Unexpected mode'
        fp=fingerprint(conn)
        for t,n in [('dim_branch',7),('dim_product',v['products']),('fct_sales',expected_sales),('fct_inventory_snapshot',expected_inventory)]: assert fp[t]['count']==n,f'{t}: expected {n}, found {fp[t]["count"]}'
        for p in sorted((ROOT/'sql'/'tests').glob('*.sql')):
            assert not conn.execute(p.read_text()).fetchone(),f'FAIL: {p.name}'
            print('PASS:',p.name)
        # Validate all eight queries execute against Gold; empty results may be legitimate.
        cut=date.fromisoformat(m['demo_cut' if demo else 'initial_cut']);start=conn.execute('SELECT min(calendar_date) FROM gold.dim_date').fetchone()[0]
        for i in range(1,9):
            rows=query(conn,i,start_date=start,end_date=cut,snapshot_date=cut)
            print(f'Q{i:02d}: {len(rows)} result rows')
        run=conn.execute("SELECT run_id FROM control.run_log WHERE step='quality_tests' ORDER BY log_id DESC LIMIT 1").fetchone()
        assert run,'Missing transformation run'
        logs=conn.execute('SELECT step,status,rows_read,rows_written,rows_rejected,rows_skipped FROM control.run_log WHERE run_id=%s ORDER BY log_id',(run[0],)).fetchall()
        assert len([r for r in logs if r[0].startswith(('silver.','gold.'))])==8 and all(r[1]=='ok' for r in logs),'Last pipeline did not succeed'
        for r in logs: print(' | '.join(map(str,r)))
        if noop: assert all(r[2]==0 and r[3]==0 for r in logs if r[0]!='quality_tests'),'Expected incremental no-op'
        print(json.dumps(fp,indent=2)); path=ROOT/'logs'/f'gold_{mode}_{batch}.json'
        if compare: assert json.loads(path.read_text())==fp,'Gold fingerprint changed'
        if save: path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(fp,indent=2)+'\n')
    print('PASS: Gold counts, 12 quality tests, 8 business queries and run log'+('; unchanged Gold fingerprint' if compare else ''))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=['fixture','private']);p.add_argument('--batch',choices=['initial','demo'],default='initial');p.add_argument('--save-fingerprint',action='store_true');p.add_argument('--compare-fingerprint',action='store_true');p.add_argument('--expect-noop',action='store_true');a=p.parse_args();verify(a.mode,a.batch,a.save_fingerprint,a.compare_fingerprint,a.expect_noop)
