"""Check the demo's transport duplicate, unique facts and department history."""
import argparse
from ingestion_common import connect,mode_config,checkpoint,MODE_KEY,KAFKA_CHECKPOINT

def main(mode=None):
    mode,_,manifest=mode_config(mode);v=manifest['validation']
    expected=v['sales_initial']+v['sales_demo_unique']; received=v['sales_initial']+v['sales_demo_messages']
    with connect() as conn,conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        assert checkpoint(conn,MODE_KEY)[1]['mode']==mode
        messages,unique,lo,hi=conn.execute('SELECT count(*),count(DISTINCT event_id),min(kafka_offset),max(kafka_offset) FROM bronze.sales_events_raw').fetchone()
        assert (messages,unique,lo,hi)==(received,expected,0,received-1), 'Unexpected Bronze offsets or counts'
        assert checkpoint(conn,KAFKA_CHECKPOINT)[0]==received
        assert conn.execute('SELECT count(*) FROM silver.sales_lines').fetchone()[0]==expected
        assert conn.execute('SELECT count(*) FROM gold.fct_sales').fetchone()[0]==expected
        assert conn.execute('SELECT count(*) FROM gold.fct_inventory_snapshot').fetchone()[0]==v['inventory_initial']+v['inventory_demo']
        groups=conn.execute('SELECT count(*) FROM (SELECT event_id FROM bronze.sales_events_raw GROUP BY event_id HAVING count(*)=2 AND count(DISTINCT payload)=1) d').fetchone()[0]
        assert groups==1, 'Expected one identical retransmission'
        changes=conn.execute('''SELECT count(*) FROM gold.fct_inventory_snapshot a JOIN gold.fct_inventory_snapshot b USING(product_sk,branch_id) JOIN gold.dim_date da ON da.date_key=a.date_key JOIN gold.dim_date db ON db.date_key=b.date_key WHERE da.calendar_date=%s AND db.calendar_date=%s AND a.department<>b.department''',(manifest['initial_cut'],manifest['demo_cut'])).fetchone()[0]
        assert changes==7, f'Expected seven department changes, got {changes}'
        print(f'PASS: demo mode={mode} Bronze={messages} Gold={expected} duplicate={messages-unique} department_changes={changes}')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=['fixture','private']);main(p.parse_args().mode)
