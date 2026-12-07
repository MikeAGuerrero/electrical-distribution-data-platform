"""Verify Bronze totals, offsets, intentional duplicates and last run counters."""
import argparse
from ingestion_common import connect,mode_config,checkpoint,MODE_KEY,KAFKA_CHECKPOINT,BRANCH_KEY


def verify(mode=None,batch='initial',noop=False,allow_retransmissions=False):
    mode,_,manifest=mode_config(mode); c=manifest['validation']; demo=batch=='demo'
    expected_messages=c['sales_initial']+(c['sales_demo_messages'] if demo else 0)
    expected_unique=c['sales_initial']+(c['sales_demo_unique'] if demo else 0)
    expected_inventory=c['inventory_initial']+(c['inventory_demo'] if demo else 0)
    with connect() as conn:
        assert checkpoint(conn,MODE_KEY)[1].get('mode')==mode,'Unexpected data mode'
        assert len(checkpoint(conn,BRANCH_KEY)[1].get('rows',[]))==7,'Missing branches'
        catalog=conn.execute('SELECT count(*) FROM bronze.catalog_raw').fetchone()[0]
        inventory=conn.execute('SELECT count(*) FROM bronze.inventory_raw').fetchone()[0]
        messages,unique,minimum,maximum=conn.execute('''SELECT count(*),count(DISTINCT event_id),min(kafka_offset),max(kafka_offset) FROM bronze.sales_events_raw''').fetchone()
        offset=checkpoint(conn,KAFKA_CHECKPOINT)[0]
        print(f'catalog={catalog} inventory={inventory} messages={messages} unique_events={unique} next_offset={offset}')
        assert catalog==c['products'] and inventory==expected_inventory,'Unexpected file row counts'
        # Recovery can legitimately create extra transport messages. Strict exact check is for clean demo.
        assert unique==expected_unique,'Unexpected unique events'
        if allow_retransmissions:
            assert messages>=expected_messages,'Missing transport messages'
            conflicts=conn.execute('''SELECT count(*) FROM (SELECT event_id FROM bronze.sales_events_raw GROUP BY event_id HAVING count(DISTINCT payload)>1 OR event_id IS NULL) bad''').fetchone()[0]
            assert conflicts==0,'Conflicting or missing event IDs'
        else:
            assert messages==expected_messages,'Unexpected message count; if recovering from publish failure use --allow-retransmissions after inspecting logs'
        assert minimum==0 and maximum==messages-1 and offset==messages,'Offset gap or incorrect checkpoint'
        last=conn.execute('SELECT run_id FROM control.run_log ORDER BY log_id DESC LIMIT 1').fetchone()
        assert last,'No execution log'
        rows=conn.execute('''SELECT step,status,rows_read,rows_written,rows_rejected,rows_skipped FROM control.run_log WHERE run_id=%s ORDER BY log_id''',(last[0],)).fetchall()
        assert len(rows)==5 and all(r[1]=='ok' for r in rows),'Last ingestion did not finish all steps'
        print('step | status | read | written | rejected | skipped')
        for r in rows:
            print(' | '.join(map(str,r)))
        if noop:
            assert all(r[2]==0 and r[3]==0 for r in rows),'Last run was not a no-op'
    print('PASS: Bronze counts, offsets, duplicates and execution log'+('; no-op verified' if noop else ''))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',choices=['fixture','private'])
    parser.add_argument('--batch',choices=['initial','demo'],default='initial')
    parser.add_argument('--expect-noop',action='store_true')
    parser.add_argument('--allow-retransmissions',action='store_true')
    a=parser.parse_args(); verify(a.mode,a.batch,a.expect_noop,a.allow_retransmissions)
