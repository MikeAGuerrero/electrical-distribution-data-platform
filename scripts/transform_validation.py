"""Strict v1 contracts. Convert raw values to typed SQL inputs; no silent repairs."""
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID

COLUMNS = {
 'products': 'product_code description brand model unit supplier data_origin source_raw_id'.split(),
 'inventory_snapshots': 'snapshot_date branch_id product_code stock_quantity last_purchase_date last_sale_date last_unit_cost_mxn currency department data_origin cost_estimated source_raw_id'.split(),
 'sales_lines': 'event_id schema_version document_number document_type branch_id product_code customer_id seller_id payment_type sale_date quantity sales_amount_mxn total_cost_mxn gross_profit_mxn data_origin cost_estimated source_raw_id'.split(),
}
class InvalidRow(ValueError): pass

def text(v, optional=False):
    if optional and v in (None, ''): return None
    if not isinstance(v,str) or not v.strip() or '\x00' in v: raise InvalidRow('invalid_text')
    try: v.encode('utf-8')
    except UnicodeError: raise InvalidRow('invalid_text') from None
    return v.strip()

def integer(v, lo, hi=9223372036854775807, csv=False):
    if csv and isinstance(v,str) and re.fullmatch(r'[0-9]+',v):
        try: v=int(v)
        except ValueError: raise InvalidRow('invalid_integer') from None
    if type(v) is not int or not lo<=v<=hi: raise InvalidRow('invalid_integer')
    return v

def day(v, optional=False):
    if optional and v in (None,''): return None
    if not isinstance(v,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',v): raise InvalidRow('invalid_date')
    try: d=date.fromisoformat(v)
    except ValueError: raise InvalidRow('invalid_date') from None
    if not 1900<=d.year<=2100: raise InvalidRow('invalid_date_range')
    return d

def money(v):
    if not isinstance(v,str) or not re.fullmatch(r'-?\d+(?:\.\d{1,2})?',v): raise InvalidRow('invalid_money')
    try: d=Decimal(v)
    except InvalidOperation: raise InvalidRow('invalid_money') from None
    if abs(d)>=Decimal('1000000000000000000'): raise InvalidRow('money_overflow')
    return d

def boolean(v,csv=False):
    if csv and v in ('True','False'): return v=='True'
    if type(v) is not bool: raise InvalidRow('invalid_boolean')
    return v

def enum(v, options):
    if v not in options: raise InvalidRow('invalid_enum')
    return v

def parse(table,raw_id,payload,transport_id=None):
    if table=='sales_lines':
        try: p=json.loads(payload)
        except (ValueError,RecursionError): raise InvalidRow('malformed_json') from None
    else: p=payload
    if not isinstance(p,dict) or set(p)!=set(COLUMNS[table][:-1]): raise InvalidRow('invalid_contract_fields')
    origin=enum(p['data_origin'],('historical_prepared','synthetic'))
    sku=text(p['product_code'])
    if sku.upper() in ('NC','ANTICIPO','APLANTICIPO','SERVAP'): raise InvalidRow('excluded_accounting_code')
    if table=='products':
        return (sku,text(p['description']),*(text(p[k],True) for k in ('brand','model','unit','supplier')),origin,raw_id)
    if table=='inventory_snapshots':
        cut=day(p['snapshot_date']); purchase=day(p['last_purchase_date'],True); sale=day(p['last_sale_date'],True)
        if any(d and d>cut for d in (purchase,sale)): raise InvalidRow('date_after_snapshot')
        cost=money(p['last_unit_cost_mxn'])
        if cost<=0: raise InvalidRow('invalid_inventory_cost')
        return (cut,integer(p['branch_id'],1,7,True),sku,integer(p['stock_quantity'],0,csv=True),purchase,sale,cost,enum(p['currency'],('MXN',)),text(p['department']),origin,boolean(p['cost_estimated'],True),raw_id)
    try: eid=UUID(text(p['event_id']))
    except (ValueError,AttributeError): raise InvalidRow('invalid_event_id') from None
    if transport_id!=p['event_id']: raise InvalidRow('event_id_mismatch')
    typ=enum(p['document_type'],('F','N','DV')); amt,cost,profit=(money(p[k]) for k in ('sales_amount_mxn','total_cost_mxn','gross_profit_mxn'))
    if (typ=='DV' and (amt>0 or cost>=0)) or (typ!='DV' and (amt<0 or cost<=0)): raise InvalidRow('invalid_financial_sign')
    if amt-cost!=profit: raise InvalidRow('profit_mismatch')
    return (eid,integer(p['schema_version'],1,1),text(p['document_number']),typ,integer(p['branch_id'],1,7),sku,text(p['customer_id'],True),text(p['seller_id'],True),enum(p['payment_type'],('CONTADO','CREDITO')),day(p['sale_date']),integer(p['quantity'],1),amt,cost,profit,origin,boolean(p['cost_estimated']),raw_id)
