"""End-to-end ingestion and transformation; reserve demo until explicitly requested."""
import argparse
from uuid import uuid4
from ingestion_common import setup_logging
from run_ingestion import run as ingest
from run_transform import run as transform

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--batch',choices=['initial','demo'],default='initial');p.add_argument('--mode',choices=['fixture','private']);a=p.parse_args();setup_logging()
    run_id=uuid4();ingest(a.batch,a.mode,run_id);transform(a.mode,run_id)
    print(f'PASS: end-to-end pipeline | run_id={run_id}')
