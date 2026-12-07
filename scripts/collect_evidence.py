"""Read-only evidence at initial cutoff, with full reconciliation of initial or demo Gold."""
import argparse, csv, json
from collections import defaultdict, Counter
from datetime import date, datetime, timezone
from decimal import Decimal as D
from pathlib import Path
from ingestion_common import connect, mode_config, checkpoint, MODE_KEY, KAFKA_CHECKPOINT, require_hash
from metrics import query
from verify_warehouse import fingerprint
ROOT=Path(__file__).resolve().parents[1]

def totals(rows, field):
    return sum((D(str(r[field])) for r in rows if r[field] is not None), D(0))
def money(x): return f'${x:,.2f}'
def pct(n,d): return f'{100*n/d:.2f}%' if d>0 else 'N/D'
def add(g,k,values):
    for i,v in enumerate(values): g[k][i]+=v

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--mode',choices=['fixture','private']); a=p.parse_args()
    mode,folder,m=mode_config(a.mode); v=m['validation']; cut=date.fromisoformat(m['initial_cut'])
    initial=(v['sales_initial'],v['inventory_initial'])
    demo=(initial[0]+v['sales_demo_unique'],initial[1]+v['inventory_demo'])
    src=defaultdict(lambda:[0,D(0),D(0),D(0)]); inv=defaultdict(lambda:[0,D(0)])
    seen={}
    def read_sales(name):
        require_hash(folder/name,m['sha256'][name])
        with (folder/name).open() as f:
            for line in f:
                r=json.loads(line); event_id=r['event_id']
                if event_id in seen:
                    if seen[event_id]!=r: raise ValueError(f'Conflicting event_id: {event_id}')
                    continue
                seen[event_id]=r
                k=(r['sale_date'],int(r['branch_id']),r['document_type'],r['data_origin'])
                add(src,k,[1,D(r['sales_amount_mxn']),D(r['total_cost_mxn']),D(r['gross_profit_mxn'])])
    def read_inventory(name):
        require_hash(folder/name,m['sha256'][name])
        with (folder/name).open(newline='') as f:
            for r in csv.DictReader(f):
                add(inv,(r['snapshot_date'],int(r['branch_id']),r['data_origin']),[1,D(r['stock_quantity'])*D(r['last_unit_cost_mxn'])])
    read_sales('sales_initial.jsonl'); read_inventory('inventory_initial.csv')
    with connect() as conn,conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        actual_mode=checkpoint(conn,MODE_KEY)[1].get('mode')
        if actual_mode!=mode: raise ValueError(f'Expected mode {mode}, found {actual_mode}')
        fp=fingerprint(conn)
        observed=(fp['fct_sales']['count'],fp['fct_inventory_snapshot']['count'])
        messages=conn.execute('SELECT count(*) FROM bronze.sales_events_raw').fetchone()[0]
        offset=checkpoint(conn,KAFKA_CHECKPOINT)[0]
        print(f'mode={mode} | Gold sales={observed[0]} inventory={observed[1]} | Bronze messages={messages} next_offset={offset}')
        if observed==initial: state='initial'
        elif observed==demo:
            state='demo'
            read_sales('sales_demo.jsonl'); read_inventory('inventory_demo.csv')
            print('NOTICE: demo is already in Gold; report metrics retain the initial cutoff.')
        else:
            raise ValueError(f'Unexpected Gold counts: {observed}; expected initial={initial} or demo={demo}. Do not reset volumes.')
        if messages!=v['sales_initial'] or offset!=v['sales_initial']:
            print('NOTICE: Bronze is not at its original message/offset counts; verify demo availability before presentation.')
        assert fp['dim_branch']['count']==7 and fp['dim_product']['count']==v['products']
        assert sum(x[0] for x in src.values())==observed[0], 'Unexpected source event count'
        assert sum(x[0] for x in inv.values())==observed[1], 'Unexpected source inventory count'
        actual={(str(d),b,t,o):[n,s,c,p] for d,b,t,o,n,s,c,p in conn.execute('''SELECT d.calendar_date,f.branch_id,f.document_type,f.data_origin,count(*),sum(net_sales_amount),sum(total_cost),sum(gross_profit) FROM gold.fct_sales f JOIN gold.dim_date d USING(date_key) GROUP BY 1,2,3,4''')}
        assert dict(src)==actual, 'Sales reconciliation failed by date/branch/type/origin'
        actual_inv={(str(d),b,o):[n,val] for d,b,o,n,val in conn.execute('''SELECT d.calendar_date,f.branch_id,f.data_origin,count(*),sum(inventory_value) FROM gold.fct_inventory_snapshot f JOIN gold.dim_date d USING(date_key) GROUP BY 1,2,3''')}
        assert dict(inv)==actual_inv, 'Inventory reconciliation failed by date/branch/origin'
        tests={p.name:conn.execute('SELECT count(*) FROM ('+p.read_text().strip().rstrip(';')+') bad').fetchone()[0] for p in sorted((ROOT/'sql/tests').glob('*.sql'))}
        assert len(tests)==12 and not any(tests.values()),tests
        start=conn.execute('SELECT min(calendar_date) FROM gold.fct_sales JOIN gold.dim_date USING(date_key)').fetchone()[0]
        lines=['# Evidencia local — indicadores al corte inicial',f'Generada UTC: {datetime.now(timezone.utc).isoformat()}',f'Modo: {mode}. Ventas: {start} a {cut}. Inventario: {cut}.','Datos de trabajo académico; no publicar resultados private sin autorización.','', '## Verificaciones',f'- Estado real de Gold: {state}. Los indicadores de este informe corresponden al corte inicial {cut}.',f'- 12 pruebas SQL: {sum(tests.values())} filas malas.',f'- Conciliación exacta de ventas: {len(src)} grupos fecha/sucursal/tipo/origen; inventario: {len(inv)} grupos fecha/sucursal/origen (conciliación del estado completo).',f'- Gold: {v["products"]} productos, 7 sucursales, {observed[0]} ventas, {observed[1]} inventarios.',f'- Siguiente offset: {checkpoint(conn,KAFKA_CHECKPOINT)[0]}.','']
        scopes=[('Todas las sucursales — mezcla de procedencias',None,None)]
        if mode=='private': scopes.append(('Hermosillo — histórico preparado',7,'historical_prepared'))
        for label,branch,origin in scopes:
            q={i:query(conn,i,start_date=start,end_date=cut,snapshot_date=cut,branch_id=branch,origin=origin) for i in range(1,9)}
            sales=totals(q[2],'net_sales'); profit=totals(q[2],'gross_profit'); stock=totals(q[4],'inventory_value'); gross=totals(q[7],'gross_sales'); ret=totals(q[7],'return_amount')
            lines += [f'## {label}',f'- Ventas netas: {money(sales)} MXN; utilidad bruta: {money(profit)}; margen: {pct(profit,sales)}.',f'- Inventario al corte: {money(stock)} MXN.',f'- Devoluciones: {money(ret)}; tasa monetaria: {pct(ret,gross)}; impacto en utilidad: {money(totals(q[7],"return_profit_impact"))}.',f'- Posibles faltantes STOCK: {len(q[6])} combinaciones sucursal/SKU.','', '| Sucursal | Ventas netas | Utilidad | Margen |','|---|---:|---:|---:|']
            for r in q[2]: lines.append(f'| {r["branch_name"]} | {money(r["net_sales"])} | {money(r["gross_profit"])} | {pct(r["gross_profit"],r["net_sales"])} |')
            lines+=['','| Rotación | Filas sucursal/SKU | Capital |','|---|---:|---:|']
            for status in sorted({r['rotation'] for r in q[5]}):
                rows=[r for r in q[5] if r['rotation']==status]; lines.append(f'| {status} | {len(rows)} | {money(totals(rows,"inventory_value"))} |')
            lines+=['','ABC (por sucursal; total de combinaciones, no SKU distintos): '+str(dict(Counter(r['abc_class'] for r in q[8]))), 'Filas por consulta: '+', '.join(f'Q{i:02d}={len(q[i])}' for i in q),'']
        lines+=[f'## Huellas de Gold — estado {state}','```json',json.dumps(fp,indent=2),'```']
    dest=ROOT/'logs'/f'evidencia_{mode}_initial.md';dest.parent.mkdir(exist_ok=True);dest.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(f'PASS: exact source-Gold reconciliation, 12 quality tests and 8 business queries | {dest}')
if __name__=='__main__': main()
