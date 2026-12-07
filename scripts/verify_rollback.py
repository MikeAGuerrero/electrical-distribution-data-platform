"""Fixture-only rollback rehearsal: new Bronze data, failed publication, unchanged Gold/checkpoints."""
from uuid import uuid4
from ingestion_common import connect, checkpoint, MODE_KEY, mode_config, setup_logging
from run_ingestion import run as ingest
from run_transform import run as transform
from verify_warehouse import fingerprint

def state():
    with connect() as c,c.transaction():
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        assert checkpoint(c,MODE_KEY)[1]['mode']=='fixture'
        return fingerprint(c),c.execute("SELECT checkpoint_key,next_position,metadata FROM control.checkpoints WHERE checkpoint_key LIKE 'transform:%' ORDER BY 1").fetchall()

def main():
    setup_logging(); mode,_,m=mode_config(); assert mode=='fixture','Refusing rollback test outside fixture'
    before=state(); assert before[0]['fct_sales']['count']==m['validation']['sales_initial']; assert before[0]['fct_inventory_snapshot']['count']==m['validation']['inventory_initial']
    ingest('demo','fixture'); run_id=uuid4()
    try: transform('fixture',run_id,fail_before_commit=True)
    except RuntimeError as e:
        if str(e)!='Intentional failure before publication': raise
    else: raise AssertionError('Failure was not injected')
    assert state()==before,'Gold or transformation checkpoints changed despite rollback'
    with connect() as c:
        rows=c.execute('SELECT status,rows_written,checkpoint_before,checkpoint_after FROM control.run_log WHERE run_id=%s',(run_id,)).fetchall()
        assert len(rows)==9 and all(s=='failed' and w==0 and b==a for s,w,b,a in rows),rows
    print('PASS: controlled rollback, unchanged Gold and transformation checkpoints, durable failure log')
if __name__=='__main__': main()
