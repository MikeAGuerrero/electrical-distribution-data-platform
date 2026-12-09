"""Show two actual fixture messages and their persisted rows after demo (read only)."""
import json
from ingestion_common import connect,mode_config,checkpoint,MODE_KEY

def main():
    mode,folder,_=mode_config(); assert mode=='fixture','Use the public fixture for classroom examples'
    events=[json.loads(l) for l in (folder/'sales_demo.jsonl').read_text().splitlines()][:2]
    with connect() as c,c.transaction():
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        assert checkpoint(c,MODE_KEY)[1]['mode']=='fixture'
        for e in events:
            print('\nJSON de entrada:',json.dumps(e,ensure_ascii=False,indent=2))
            for label,sql in [
              ('BRONZE',"SELECT jsonb_agg(to_jsonb(t) ORDER BY kafka_offset) FROM bronze.sales_events_raw t WHERE event_id=%s"),
              ('SILVER',"SELECT jsonb_agg(to_jsonb(t)) FROM silver.sales_lines t WHERE event_id=%s::uuid"),
              ('GOLD',"SELECT jsonb_agg(to_jsonb(t)||jsonb_build_object('product_code',p.product_code,'calendar_date',d.calendar_date)) FROM gold.fct_sales t JOIN gold.dim_product p USING(product_sk) JOIN gold.dim_date d USING(date_key) WHERE event_id=%s::uuid")]:
                rows=c.execute(sql,(e['event_id'],)).fetchone()[0]
                assert rows, f'{label} missing: execute demo first'
                print(label,json.dumps(rows,ensure_ascii=False,indent=2,default=str))
                assert len(rows)==(2 if label=='BRONZE' and e['document_type']=='F' else 1), (label,e['document_number'],len(rows))
    print('PASS: two source events traced through Bronze, Silver and Gold')
if __name__=='__main__':main()
