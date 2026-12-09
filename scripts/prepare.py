"""Build deterministic public fixtures or private prepared inputs. No third-party deps."""
import argparse, csv, hashlib, json, random, re, statistics, uuid
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CUT = date(2026, 10, 12)
NEXT = date(2026, 10, 13)
START = date(2025, 4, 12)
SEED = 20261206
BRANCHES = {1:'JUAREZ',2:'CASTELLON',3:'NUEVO LEON',4:'ISLAS AGRARIAS',5:'PEÑASCO',6:'OBREGON',7:'HERMOSILLO'}
EXCLUDED = {'NC','ANTICIPO','APLANTICIPO','SERVAP'}
CAT = ['CLAVE','DESCRIPCION','MARCA','Modelo','Proveedor','Nombre Depto','Ultimo Costo','Divisa','Existencia','Ultima compra','Ultima Venta','Unidad']
SALE = ['ALMACEN','FORMAPAGO','TIPODOC','DOCUMENTO','CLIENTE','VENDEDOR','CLAVE','DESCRIPCION','MARCA','COSTO','IDVENDEDOR','IDCLIENTE','CANTIDAD','LAFECHA','SUBTOTAL','COSTO TOTAL','GANANCIA']
PF = ['product_code','description','brand','model','unit','supplier','data_origin']
IF = ['snapshot_date','branch_id','product_code','stock_quantity','last_purchase_date','last_sale_date','last_unit_cost_mxn','currency','department','data_origin','cost_estimated']
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
D = Decimal

def money(v): return D(str(v)).quantize(D('.01'), rounding=ROUND_HALF_UP)
def fmt(v): return str(money(v))
def num(v):
    if v == '': raise ValueError('missing_number')
    n=D(v)
    if not n.is_finite(): raise ValueError('nonfinite_number')
    return n

def integer(v):
    n=num(v)
    if n != n.to_integral_value(): raise ValueError('fractional_quantity')
    return int(n)

def day(v):
    if not v: return None
    if re.fullmatch(r'\d+(\.0+)?',v): return date(1899,12,30)+timedelta(days=int(D(v)))
    try: return date.fromisoformat(v[:10])
    except ValueError: pass
    a,b,c=v.split('-'); months='ene feb mar abr may jun jul ago sep oct nov dic'.split()
    eng={'jan':'ene','apr':'abr','aug':'ago','dec':'dic'}; b=eng.get(b.lower()[:3],b.lower()[:3]); return date(int(c),months.index(b)+1,int(a))

def rows(path, headers):
    """Read cached cell values from the supplied OOXML Hoja1, not formulas or Hoja2."""
    with ZipFile(path) as z:
        ss=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            ss=[''.join(t.text or '' for t in s.iter(NS+'t')) for s in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        with z.open('xl/worksheets/sheet1.xml') as f:
            sheetdata=None
            for event, row in ET.iterparse(f,events=('start','end')):
                if event=='start' and row.tag==NS+'sheetData': sheetdata=row
                if event!='end' or row.tag!=NS+'row': continue
                rn=int(row.get('r')); cells={}
                for c in row.findall(NS+'c'):
                    col=re.match(r'[A-Z]+',c.get('r')).group(); v=c.findtext(NS+'v',''); typ=c.get('t')
                    if typ=='s': v=ss[int(v)]
                    elif typ=='inlineStr': v=''.join(t.text or '' for t in c.iter(NS+'t'))
                    cells[col]=v.strip()
                vals=[cells.get(chr(65+i),'') for i in range(len(headers))]
                if rn==6 and vals!=headers: raise ValueError(f'Unexpected header: {path.name}: {vals}')
                if rn>6 and any(vals): yield rn, dict(zip(headers,vals))
                row.clear()
                if sheetdata is not None: sheetdata.remove(row)

def alias(mapping,key,prefix,width=6):
    if not key: return None
    if key not in mapping: mapping[key]=f'{prefix}{len(mapping)+1:0{width}d}'
    return mapping[key]

def event(doc,typ,branch,sku,dt,q,amt,cost,origin,estimated=False,customer=None,seller=None,payment='CONTADO'):
    return dict(schema_version=1,event_id=str(uuid.uuid5(uuid.NAMESPACE_URL,json.dumps([doc,sku],separators=(',',':')))),document_number=doc,document_type=typ,branch_id=branch,product_code=sku,customer_id=customer,seller_id=seller,payment_type=payment,sale_date=str(dt),quantity=q,sales_amount_mxn=fmt(amt),total_cost_mxn=fmt(cost),gross_profit_mxn=fmt(amt-cost),data_origin=origin,cost_estimated=estimated)

def write_csv(path,fields,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
def write_jsonl(path,rows):
    with path.open('w',encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
def make_private(catpath,salepath):
    counts=Counter(); candidates={}; issues=[]; supplier={}; clients={}; sellers={}; docs={}; future_sales=set()
    for rn,r in rows(catpath,CAT):
        counts['catalog_read']+=1; sku=r['CLAVE']
        if not sku or sku in EXCLUDED: counts['catalog_excluded']+=1; continue
        score=sum(bool(v) for v in r.values()); dates=[]
        for field in ('Ultima compra','Ultima Venta'):
            try: dates.append(day(r[field]) or date.min)
            except ValueError: dates.append(date.min)
        rank=(score,max(dates),-rn)
        if sku in candidates:
            counts['catalog_duplicate']+=1
            old=candidates[sku]
            issues.append({'source':'catalog','row':rn if rank<=old[0] else old[2],'reason':'duplicate_product','kept_row':old[2] if rank<=old[0] else rn})
            if rank<=old[0]: continue
        candidates[sku]=(rank,r,rn)
    products=[]; inventory=[]; basecost={}
    for sku,(_,r,rn) in sorted(candidates.items()):
        products.append(dict(product_code=sku,description=r['DESCRIPCION'] or None,brand=r['MARCA'] or None,model=r['Modelo'] or None,unit=r['Unidad'] or None,supplier=alias(supplier,r['Proveedor'],'P',3),data_origin='historical_prepared'))
        try:
            raw_qty=num(r['Existencia']); qty=int(raw_qty.to_integral_value(rounding=ROUND_HALF_UP)); cost=num(r['Ultimo Costo']); purchase=day(r['Ultima compra']); sold=day(r['Ultima Venta'])
            if raw_qty<0 or cost<0 or r['Divisa']!='MN': raise ValueError('inventory_invalid')
            if raw_qty!=qty:
                counts['inventory_quantity_rounded']+=1; issues.append({'source':'catalog','row':rn,'reason':'fractional_stock_rounded'})
            if purchase and purchase>CUT:
                purchase=None; counts['inventory_future_purchase']+=1; issues.append({'source':'catalog','row':rn,'reason':'future_purchase_set_null'})
            if sold and sold>CUT:
                sold=None; future_sales.add(sku); counts['inventory_future_sale']+=1; issues.append({'source':'catalog','row':rn,'reason':'future_sale_rebuild_or_null'})
        except (ValueError,ArithmeticError) as e:
            counts['inventory_rejected']+=1; issues.append({'source':'catalog','row':rn,'reason':str(e)}); continue
        basecost[sku]=cost
        inventory.append(dict(snapshot_date=str(CUT),branch_id=7,product_code=sku,stock_quantity=qty,last_purchase_date=str(purchase) if purchase else None,last_sale_date=str(sold) if sold else None,last_unit_cost_mxn=fmt(cost),currency='MXN',department=r['Nombre Depto'] or 'SIN INFORMACION',data_origin='historical_prepared',cost_estimated=False))
    groups={}; seen=set(); costs=defaultdict(list); pending=[]; headers={}
    for rn,r in rows(salepath,SALE):
        counts['sales_read']+=1; sku=r['CLAVE']; typ=r['TIPODOC']; doc=r['DOCUMENTO']
        if sku in EXCLUDED: counts['sales_excluded_accounting']+=1; issues.append({'source':'sales','row':rn,'reason':'accounting_excluded'}); continue
        if sku not in candidates: counts['sales_unknown_product']+=1; issues.append({'source':'sales','row':rn,'reason':'unknown_product'}); continue
        fingerprint=tuple(r.values())
        if fingerprint in seen: counts['sales_exact_duplicate']+=1; issues.append({'source':'sales','row':rn,'reason':'exact_duplicate'}); continue
        seen.add(fingerprint)
        try:
            dt=day(r['LAFECHA']); q=integer(r['CANTIDAD']); amt=money(num(r['SUBTOTAL'])); cost=money(num(r['COSTO TOTAL'])); gain=money(num(r['GANANCIA']))
            if not doc or r['ALMACEN']!='7' or typ not in ('F','N','DV') or not dt or not START<=dt<=CUT or q<=0: raise ValueError('invalid_document_date_quantity')
            sign=-1 if typ=='DV' else 1
            if amt*sign<0 or cost*sign<0: raise ValueError('invalid_amount_sign')
            estimated=False
            if cost==0:
                recovered=amt-gain
                if recovered*sign>0:
                    cost=recovered; estimated=True; counts['sales_cost_recovered']+=1; issues.append({'source':'sales','row':rn,'reason':'cost_recovered_from_profit'})
                else: cost=None
            if cost is not None:
                costs[sku].append(abs(cost)/q)
                if abs(amt-cost-gain)>D('.01'):
                    counts['sales_profit_recomputed']+=1; issues.append({'source':'sales','row':rn,'reason':'profit_recomputed'})
        except (ValueError,ArithmeticError) as e:
            counts['sales_invalid']+=1; issues.append({'source':'sales','row':rn,'reason':str(e)}); continue
        pending.append((rn,sku,typ,doc,dt,q,amt,cost,estimated,r['IDCLIENTE'],r['IDVENDEDOR'],r['FORMAPAGO']))
    typical={k:statistics.median(v) for k,v in costs.items()}
    for rn,sku,typ,doc,dt,q,amt,cost,estimated,client,seller,payment in pending:
        if cost is None:
            unit=typical.get(sku) or basecost.get(sku)
            if not unit or unit<=0:
                counts['sales_invalid']+=1; issues.append({'source':'sales','row':rn,'reason':'unrecoverable_cost'}); continue
            cost=money(unit*q)*(-1 if typ=='DV' else 1); estimated=True; counts['sales_cost_imputed']+=1; issues.append({'source':'sales','row':rn,'reason':'cost_imputed_sku_median' if typical.get(sku) else 'cost_imputed_catalog'})
        if cost==0:
            counts['sales_invalid']+=1; issues.append({'source':'sales','row':rn,'reason':'zero_cost_after_rounding'}); continue
        key=(doc,sku); meta=(typ,dt,client,seller,payment)
        if doc in headers and headers[doc]!=meta:
            counts['sales_conflict']+=1; issues.append({'source':'sales','row':rn,'reason':'incompatible_document_header'}); continue
        headers[doc]=meta
        if key in groups:
            g=groups[key]
            if g[0]!=meta:
                counts['sales_conflict']+=1; issues.append({'source':'sales','row':rn,'reason':'incompatible_duplicate_line'}); continue
            g[1]+=q; g[2]+=amt; g[3]+=cost; g[4]|=estimated; counts['sales_consolidated']+=1; issues.append({'source':'sales','row':rn,'reason':'line_consolidated'})
        else: groups[key]=[meta,q,amt,cost,estimated]
    sales=[]
    for (doc,sku),(meta,q,amt,cost,estimated) in sorted(groups.items()):
        typ,dt,client,seller,payment=meta
        sales.append(event(alias(docs,doc,'H-'),typ,7,sku,dt,q,amt,cost,'historical_prepared',estimated,alias(clients,client,'C'),alias(sellers,seller,'V',3),payment or 'SIN INFORMACION'))
    latest_real={}
    for e in sales:
        if e['document_type']!='DV': latest_real[e['product_code']]=max(e['sale_date'],latest_real.get(e['product_code'],''))
    for r in inventory:
        if r['product_code'] in future_sales:
            r['last_sale_date']=latest_real.get(r['product_code'])
            if r['last_sale_date']: counts['inventory_future_sale_rebuilt']+=1
        elif latest_real.get(r['product_code'],'') > (r['last_sale_date'] or ''):
            counts['inventory_sale_date_mismatch']+=1; issues.append({'source':'catalog','row':candidates[r['product_code']][2],'reason':'snapshot_sale_date_older_than_sales'})
        if D(r['last_unit_cost_mxn'])==0:
            unit=typical.get(r['product_code'])
            if unit and money(unit)>0: r['last_unit_cost_mxn']=fmt(unit); r['cost_estimated']=True; counts['inventory_cost_imputed']+=1; issues.append({'source':'catalog','row':candidates[r['product_code']][2],'reason':'inventory_cost_imputed_sku_median'})
            else:
                # Academic fallback from positive catalogue costs, explicitly marked.
                unit=statistics.median(v for v in basecost.values() if v>0)
                r['last_unit_cost_mxn']=fmt(unit); r['cost_estimated']=True; counts['inventory_cost_imputed_fallback']+=1; issues.append({'source':'catalog','row':candidates[r['product_code']][2],'reason':'inventory_cost_imputed_global_median'})
    counts['catalog_accepted']=len(products); counts['sales_accepted']=len(sales); counts['inventory_accepted']=len(inventory)
    assert counts['sales_read']==sum(counts[k] for k in ['sales_excluded_accounting','sales_unknown_product','sales_exact_duplicate','sales_invalid','sales_conflict','sales_consolidated','sales_accepted'])
    assert counts['catalog_read']==counts['catalog_accepted']+counts['catalog_duplicate']+counts['catalog_excluded']
    return products,inventory,sales,dict(counts),issues

def fixture():
    products=[dict(product_code=f'SKU{i:03}',description=f'Material sintético {i:03}',brand=f'MARCA_{i%5+1}',model=f'MOD{i:03}',unit='PIEZA',supplier=f'P{i%4+1:03}',data_origin='synthetic') for i in range(1,25)]
    return products,[],[],{},[]

def simulate(products, inventory, sales, public):
    rng=random.Random(SEED); costref={r['product_code']:D(r['last_unit_cost_mxn']) for r in inventory}
    allsku=[p['product_code'] for p in products]; sku_index={s:i for i,s in enumerate(allsku)}; inv_by={(r['branch_id'],r['product_code']):r for r in inventory}; initial=list(sales); demo=[]
    n=0
    for b in BRANCHES:
        if not public and b==7: continue
        # For each branch, reserve SKUs for dormant stock, low turnover and stockout examples.
        active=allsku[:-3] if len(allsku)>3 else allsku
        selected=active if public else rng.sample(active,min(180,len(active)))
        latest={}
        for month in range(18):
            # 2025-04 through 2026-09; valid dates including initial partial month.
            y=2025+(3+month)//12; m=(3+month)%12+1
            dt=date(y,m,15)
            for sku in selected:
                if rng.random()>.48: continue
                n+=1; q=rng.randint(1,12); unit=costref.get(sku,D(20+sku_index[sku]%80))*D(str(rng.choice([.9,1,1.1]))); unit=max(unit,D('.10')); cost=money(unit*q); amt=money(cost*D(str(rng.choice([1.08,1.2,1.35,1.55])))); typ=rng.choice(['F','F','F','N']); initial.append(event(f'S-{n:09}',typ,b,sku,dt,q,amt,cost,'synthetic',False,f'SC{rng.randint(1,80):04}',f'SV{b:02}',rng.choice(['CONTADO','CREDITO']))); latest[sku]=dt
                if n%17==0:
                    n+=1; initial.append(event(f'S-{n:09}','DV',b,sku,dt,1,-money(amt/q),-money(cost/q),'synthetic'))
        low=allsku[-2]; n+=1; initial.append(event(f'S-{n:09}','F',b,low,date(2025,12,15),2,D('200'),D('150'),'synthetic')); latest[low]=date(2025,12,15)
        for i,sku in enumerate(allsku):
            unit=max(D('.10'),costref.get(sku,D(20+i%80))*D(str(rng.choice([.9,1,1.1])))); last=latest.get(sku)
            purchase=date(2026,8,1) if last else date(2024,1,1)
            qty=rng.randint(0,80); dept=rng.choice(['STOCK','STOCK','INACTIVO','NO COMPRAR','ESPECIAL'])
            if sku==allsku[-1]: qty=12; dept='INACTIVO'; purchase=date(2024,1,1)
            if sku==low: qty=15; purchase=date(2025,10,1)
            if sku in latest and sku==next(iter(latest)): qty=0; dept='STOCK'
            inv_by[b,sku]=dict(snapshot_date=str(CUT),branch_id=b,product_code=sku,stock_quantity=qty,last_purchase_date=str(purchase),last_sale_date=str(last) if last else '2024-01-01',last_unit_cost_mxn=fmt(unit),currency='MXN',department=dept,data_origin='synthetic',cost_estimated=False)
    # Demo events are distinct from initial. Same payload twice illustrates Kafka re-delivery.
    demo_skus={}
    for b in BRANCHES:
        available=[s for s in allsku if (b,s) in inv_by and inv_by[b,s]['stock_quantity']>=3]; sku=available[0]; demo_skus[b]=sku; unit=max(D('.10'),D(inv_by[b,sku]['last_unit_cost_mxn'])); c=money(unit*3); a=money(c*D('1.30'))
        demo.append(event(f'DEMO-F-{b}','F',b,sku,NEXT,3,a,c,'synthetic'))
        demo.append(event(f'DEMO-DV-{b}','DV',b,sku,NEXT,1,-money(a/3),-money(c/3),'synthetic'))
    demo.append(demo[0].copy())
    inv=list(inv_by.values()); next_inv=[]
    for r in inv:
        x=r.copy(); x['snapshot_date']=str(NEXT); x['data_origin']='synthetic';
        if x['product_code']==demo_skus[x['branch_id']]:
            x['department']='INACTIVO' if x['department']!='INACTIVO' else 'STOCK'; x['last_sale_date']=str(NEXT); x['stock_quantity']=max(0,x['stock_quantity']-2)
        next_inv.append(x)
    return inv,initial,next_inv,demo

def validate(products,inv,sales,next_inv,demo):
    skus={r['product_code'] for r in products}; assert len(skus)==len(products)
    for batch in (inv,next_inv):
        keys={(r['snapshot_date'],r['branch_id'],r['product_code']) for r in batch}; assert len(keys)==len(batch)
        assert all(r['product_code'] in skus and r['branch_id'] in BRANCHES and r['stock_quantity']>=0 and D(r['last_unit_cost_mxn'])>0 and r['currency']=='MXN' for r in batch)
        assert set(r['branch_id'] for r in batch)==set(BRANCHES)
        assert len(batch)==len(skus)*len(BRANCHES), 'Incomplete inventory snapshot'
        assert all(not r[k] or r[k]<=r['snapshot_date'] for r in batch for k in ('last_purchase_date','last_sale_date'))
    assert len({r['event_id'] for r in sales})==len(sales)
    assert len({(r['document_number'],r['product_code']) for r in sales})==len(sales)
    assert len({r['event_id'] for r in demo})==len(demo)-1
    assert not {r['event_id'] for r in sales}&{r['event_id'] for r in demo}
    for r in sales+demo:
        sign=-1 if r['document_type']=='DV' else 1; a,c,g=map(D,[r['sales_amount_mxn'],r['total_cost_mxn'],r['gross_profit_mxn']]); assert r['product_code'] in skus and r['branch_id'] in BRANCHES and r['quantity']>0 and a*sign>=0 and c*sign>0 and a-c==g
    return {'products':len(products),'inventory_initial':len(inv),'sales_initial':len(sales),'inventory_demo':len(next_inv),'sales_demo_messages':len(demo),'sales_demo_unique':len({r['event_id'] for r in demo}),'sales_by_origin':dict(Counter(r['data_origin'] for r in sales)),'inventory_by_branch':dict(Counter(r['branch_id'] for r in inv)),'sales_by_branch':dict(Counter(r['branch_id'] for r in sales))}

def main():
    p=argparse.ArgumentParser(); p.add_argument('--mode',choices=['fixture','private'],default='fixture'); p.add_argument('--catalog',type=Path,default=ROOT/'data/private/CATALOGO HERMOSILLO pruebas.xlsx'); p.add_argument('--sales',type=Path,default=ROOT/'data/private/REPORTE VENTAS HERMOSILLO pruebas.xlsx'); p.add_argument('--profile',type=Path,default=ROOT/'config/simulation.json'); a=p.parse_args()
    public=a.mode=='fixture'; out=ROOT/'data'/('fixtures' if public else 'prepared'); out.mkdir(parents=True,exist_ok=True)
    if public:
        from simulation_profile import load_profile,generate
        profile=load_profile(a.profile); products,inv,initial,next_inv,demo=generate(profile); audit={}; issues=[]
    else:
        products,inventory,sales,audit,issues=make_private(a.catalog,a.sales)
        inv,initial,next_inv,demo=simulate(products,inventory,sales,False); profile=None
    stats=validate(products,inv,initial,next_inv,demo)
    write_csv(out/'products.csv',PF,products); write_csv(out/'branches.csv',['branch_id','branch_name'],[dict(branch_id=k,branch_name=v) for k,v in BRANCHES.items()]); write_csv(out/'inventory_initial.csv',IF,inv); write_csv(out/'inventory_demo.csv',IF,next_inv); write_jsonl(out/'sales_initial.jsonl',initial); write_jsonl(out/'sales_demo.jsonl',demo)
    if not public: write_jsonl(out/'preparation_issues.jsonl',issues)
    hashes={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ('products.csv','branches.csv','inventory_initial.csv','inventory_demo.csv','sales_initial.jsonl','sales_demo.jsonl')}
    report=dict(mode=a.mode,seed=profile['seed'] if public else SEED,simulation_profile=profile,initial_cut=str(CUT),demo_cut=str(NEXT),audit=audit,validation=stats,sha256=hashes); (out/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); print(json.dumps(report,ensure_ascii=False,indent=2)); print('PASS: source preparation and essential checks')
if __name__=='__main__': main()
