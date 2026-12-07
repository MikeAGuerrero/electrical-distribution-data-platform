"""Independent validation of the persisted data files (not of Kafka or PostgreSQL)."""
import argparse,csv,json,hashlib
from collections import Counter
from decimal import Decimal
from pathlib import Path
from prepare import ROOT, BRANCHES, CUT, NEXT

def main():
    p=argparse.ArgumentParser(); p.add_argument('--mode',choices=['fixture','private'],default='fixture'); a=p.parse_args(); base=ROOT/'data'/('fixtures' if a.mode=='fixture' else 'prepared')
    report=json.loads((base/'manifest.json').read_text()); assert report['mode']==a.mode
    for name,digest in report['sha256'].items(): assert hashlib.sha256((base/name).read_bytes()).hexdigest()==digest, name
    def read(name):
        with (base/name).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
    def events(name):
        with (base/name).open(encoding='utf-8') as f:
            for line in f: yield json.loads(line)
    products=read('products.csv'); sku={r['product_code'] for r in products}; assert len(sku)==len(products)==report['validation']['products']
    assert {int(r['branch_id']):r['branch_name'] for r in read('branches.csv')}==BRANCHES
    snapshots=[]
    for name,cut in [('inventory_initial.csv',str(CUT)),('inventory_demo.csv',str(NEXT))]:
        records=read(name); keys={(int(r['branch_id']),r['product_code']):r for r in records}; assert len(keys)==len(records)==len(sku)*7
        assert set(keys)=={(b,s) for b in BRANCHES for s in sku}
        assert all(r['snapshot_date']==cut and int(r['stock_quantity'])>=0 and Decimal(r['last_unit_cost_mxn'])>0 and r['currency']=='MXN' and all(not r[k] or r[k]<=cut for k in ('last_sale_date','last_purchase_date')) for r in records)
        snapshots.append(keys)
    assert any(snapshots[0][k]['department']!=snapshots[1][k]['department'] for k in snapshots[0])
    ids=set(); docsku=set(); counts=Counter(); totals=Counter(); demo_seen={}
    for name in ('sales_initial.jsonl','sales_demo.jsonl'):
        for r in events(name):
            assert r['product_code'] in sku and r['branch_id'] in BRANCHES and type(r['quantity']) is int and r['quantity']>0
            assert r['document_type'] in ('F','N','DV'); s=-1 if r['document_type']=='DV' else 1
            amount,cost,gain=map(Decimal,[r['sales_amount_mxn'],r['total_cost_mxn'],r['gross_profit_mxn']]); assert amount*s>=0 and cost*s>0 and amount-cost==gain
            k=(r['document_number'],r['product_code']); e=r['event_id']; counts[name]+=1
            if name=='sales_initial.jsonl':
                assert e not in ids and k not in docsku and r['sale_date']<=str(CUT); ids.add(e);docsku.add(k); totals[r['data_origin']]+=amount
            else:
                assert e not in ids and k not in docsku and r['sale_date']==str(NEXT)
                if e in demo_seen: assert demo_seen[e]==r
                demo_seen[e]=r
    assert counts['sales_initial.jsonl']==report['validation']['sales_initial'];assert counts['sales_demo.jsonl']==15 and len(demo_seen)==14
    if a.mode=='fixture': assert set(totals)=={'synthetic'}
    print(f'PASS: {len(sku)} products | {len(snapshots[0])} initial inventory | {len(ids)} initial sales | {len(demo_seen)} new demo events / 15 messages')
    print('PASS: hashes, complete snapshots, keys, dates, signs, monetary identity and exact demo duplicate')
if __name__=='__main__':main()
