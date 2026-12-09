"""Parameterized public synthetic scenario. Kafka transports these events; it does not generate them."""
import json,random,calendar
from datetime import date
from decimal import Decimal as D
from prepare import ROOT, BRANCHES, CUT, NEXT, START, event, money, fmt

def load_profile(path):
    p=json.loads(path.read_text())
    assert type(p['seed']) is int and 12<=p['product_count']<=500
    assert set(p['branch_activity_multiplier'])==set(map(str,BRANCHES))
    assert len(p['seasonality_jan_dec'])==12 and all(0<x<=3 for x in p['seasonality_jan_dec'])
    assert set(p['demand_tiers'])=={'high','medium','low'}
    assert all(0<x<=3 for x in [*p['branch_activity_multiplier'].values(),*p['demand_tiers'].values()])
    assert all(0<=p[k]<=1 for k in ('monthly_activity_probability','return_probability','invoice_probability','credit_probability'))
    assert p['monthly_activity_probability']>0
    for k in ('quantity_range','unit_cost_range_mxn','stock_range','markup_range'):
        a,b=p[k]; assert 0<a<=b
        if k!='markup_range': assert type(a) is int and type(b) is int
    assert p['stock_range'][0]>=3
    return p

def generate(p):
    rng=random.Random(p['seed']); products=[]; base={}; inv=[]; sales=[]; demo=[]; n=0
    for i in range(1,p['product_count']+1):
        sku=f'SKU{i:03}'; products.append(dict(product_code=sku,description=f'Material sintético {i:03}',brand=f'MARCA_{(i-1)%8+1:02}',model=f'MOD{i:03}',unit='PIEZA',supplier=f'P{(i-1)%6+1:03}',data_origin='synthetic'))
        base[sku]=D(rng.randint(*p['unit_cost_range_mxn']))
    skus=list(base); dormant,low=skus[-1],skus[-2]
    for b in BRANCHES:
        latest={}; costs={s:money(base[s]*D(str(rng.uniform(.92,1.08)))) for s in skus}
        def append(s,dt,q,typ,cost,amount,payment):
            nonlocal n
            n+=1; sales.append(event(f'S-{n:09}',typ,b,s,dt,q,amount,cost,'synthetic',False,f'SC{rng.randint(1,200):04}',f'SV{b:02}',payment))
        def sale(s,dt):
            q=rng.randint(*p['quantity_range']); c=money(costs[s]*q); a=money(c*(1+D(str(rng.uniform(*p['markup_range']))))); pay='CREDITO' if rng.random()<p['credit_probability'] else 'CONTADO'
            append(s,dt,q,'F' if rng.random()<p['invoice_probability'] else 'N',c,a,pay); latest[s]=max(latest.get(s,dt),dt)
            if rng.random()<p['return_probability']:
                append(s,dt,1,'DV',-money(c/q),-money(a/q),pay)
        for month in range(18):
            y=2025+(3+month)//12; m=(3+month)%12+1
            for i,s in enumerate(skus[:-2]):
                tier='high' if i<len(skus)*.2 else 'medium' if i<len(skus)*.6 else 'low'
                prob=min(.98,p['monthly_activity_probability']*p['branch_activity_multiplier'][str(b)]*p['seasonality_jan_dec'][m-1]*p['demand_tiers'][tier])
                if rng.random()<prob: sale(s,date(y,m,rng.randint(12 if month==0 else 1,calendar.monthrange(y,m)[1])))
        # Guaranteed coverage of all eight questions: at least one STOCK stockout,
        # dormant and low-turnover SKU per branch. Not estimated from the company.
        sale(skus[0],date(2026,9,15)); sale(low,date(2025,12,15))
        for s in skus:
            last=latest.get(s); qty=rng.randint(*p['stock_range']); dept=rng.choice(['STOCK','STOCK','INACTIVO','NO COMPRAR','ESPECIAL'])
            purchase=date(2026,8,1) if last else date(2024,1,1)
            if s==dormant: qty=12;dept='INACTIVO'
            if s==low: qty=15;purchase=date(2025,10,1)
            if s==skus[0]: qty=0;dept='STOCK'
            inv.append(dict(snapshot_date=str(CUT),branch_id=b,product_code=s,stock_quantity=qty,last_purchase_date=str(purchase),last_sale_date=str(last or date(2024,1,1)),last_unit_cost_mxn=fmt(costs[s]),currency='MXN',department=dept,data_origin='synthetic',cost_estimated=False))
        s=skus[1]; c=money(costs[s]*3); a=money(c*D('1.30'))
        demo.extend([event(f'DEMO-F-{b}','F',b,s,NEXT,3,a,c,'synthetic'),event(f'DEMO-DV-{b}','DV',b,s,NEXT,1,-money(a/3),-money(c/3),'synthetic')])
    sales.sort(key=lambda r:(r['sale_date'],r['document_number']))
    demo.append(demo[0].copy()); next_inv=[]
    for row in inv:
        x=row.copy(); x['snapshot_date']=str(NEXT)
        if x['product_code']==skus[1]:
            x['department']='INACTIVO' if x['department']!='INACTIVO' else 'STOCK'; x['last_sale_date']=str(NEXT); x['stock_quantity']-=2
        next_inv.append(x)
    return products,inv,sales,next_inv,demo
