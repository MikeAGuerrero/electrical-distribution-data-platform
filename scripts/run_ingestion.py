"""Run one controlled Bronze ingestion: initial or demo, never mix datasets."""
import argparse
import logging
from uuid import uuid4
from ingestion_common import (connect,mode_config,lock,bind_mode,checkpoint,run_step,setup_logging,
    BRANCH_KEY,KAFKA_CHECKPOINT)
from ingest_files import ingest_branches,ingest_csv,file_key
from producer import publish,producer_key
from consumer import make_consumer,watermarks,consume


def run(batch='initial',mode=None,run_id=None):
    mode,directory,manifest = mode_config(mode)
    hashes = manifest['sha256']; counts = manifest['validation']
    run_id = run_id or uuid4()
    consumer = make_consumer()
    try:
        with connect() as conn:
            lock(conn)
            low,high = watermarks(consumer)
            bind_mode(conn,mode,manifest,low,high)
            if batch=='demo':
                if not (checkpoint(conn,producer_key(hashes['sales_initial.jsonl']))[1].get('complete')
                    and checkpoint(conn,file_key('inventory_raw',hashes['inventory_initial.csv']))[0]
                    and checkpoint(conn,KAFKA_CHECKPOINT)[0] >= counts['sales_initial']):
                    raise RuntimeError('Complete initial ingestion before demo')
            logging.info('run=%s mode=%s batch=%s',run_id,mode,batch)
            run_step(conn,run_id,'branches',[BRANCH_KEY],lambda s:ingest_branches(conn,directory/'branches.csv',hashes['branches.csv'],s))
            cat = 'products.csv'; inv = f'inventory_{batch}.csv'; sales = f'sales_{batch}.jsonl'
            run_step(conn,run_id,'catalog',[file_key('catalog_raw',hashes[cat])],lambda s:ingest_csv(conn,directory/cat,hashes[cat],'catalog_raw',counts['products'],s))
            run_step(conn,run_id,'inventory',[file_key('inventory_raw',hashes[inv])],lambda s:ingest_csv(conn,directory/inv,hashes[inv],'inventory_raw',counts[f'inventory_{batch}'],s))
            n = counts['sales_initial' if batch=='initial' else 'sales_demo_messages']
            run_step(conn,run_id,'producer',[producer_key(hashes[sales])],lambda s:publish(conn,directory/sales,hashes[sales],n,s))
            run_step(conn,run_id,'consumer',[KAFKA_CHECKPOINT],lambda s:consume(conn,consumer,s))
    finally:
        consumer.close()
    print(f'PASS: Bronze ingestion | mode={mode} batch={batch} run_id={run_id}')
    return run_id


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch',choices=['initial','demo'],default='initial')
    parser.add_argument('--mode',choices=['fixture','private'])
    args=parser.parse_args()
    setup_logging()
    run(args.batch,args.mode)
