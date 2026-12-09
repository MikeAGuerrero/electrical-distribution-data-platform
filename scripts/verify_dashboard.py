"""Exercise the real Streamlit app and compare headline calculations with Gold."""
import sys
from pathlib import Path
from decimal import Decimal
from ingestion_common import connect, checkpoint, MODE_KEY
from metrics import query
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'dashboard'))
from presentation import PAGES,total,pct,money,percentage
from streamlit.testing.v1 import AppTest

def main():
    with connect() as conn, conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        mode=checkpoint(conn,MODE_KEY)[1]['mode']
        start,end=conn.execute('SELECT min(calendar_date),max(calendar_date) FROM gold.fct_sales JOIN gold.dim_date USING(date_key)').fetchone()
        cut=conn.execute('SELECT max(calendar_date) FROM gold.fct_inventory_snapshot JOIN gold.dim_date USING(date_key)').fetchone()[0]
        sales,profit=conn.execute('SELECT sum(net_sales_amount),sum(gross_profit) FROM gold.fct_sales').fetchone()
        stock=conn.execute('SELECT sum(inventory_value) FROM gold.fct_inventory_snapshot JOIN gold.dim_date USING(date_key) WHERE calendar_date=%s',(cut,)).fetchone()[0]
        rows=query(conn,2,start_date=start,end_date=end,snapshot_date=cut)
        assert total(rows,'net_sales')==sales and total(rows,'gross_profit')==profit
    at=AppTest.from_file(str(ROOT/'dashboard'/'app.py'),default_timeout=180).run()
    def good(page):
        assert not at.exception, f'Unhandled exception on {page}'
        assert not at.error, f'Dashboard error on {page}'
        assert at.title[0].value==page, f'Wrong page: {page}'
        assert len(at.metric)>0, f'Missing KPIs: {page}'
        print('PASS: page',page)
    good(PAGES[0])
    actual={m.label:m.value for m in at.metric}
    assert actual['Ventas netas']==money(sales) and actual['Utilidad bruta']==money(profit)
    assert actual['Margen bruto']==percentage(pct(profit,sales)) and actual['Inventario al corte']==money(stock)
    for page in PAGES[1:]:
        at.sidebar.radio(key='page').set_value(page).run();good(page)
    at.sidebar.radio(key='page').set_value(PAGES[0]).run()
    at.sidebar.selectbox(key='branch').set_value(7).run();good(PAGES[0])
    with connect() as conn:
        expected=conn.execute('SELECT coalesce(sum(net_sales_amount),0) FROM gold.fct_sales WHERE branch_id=7').fetchone()[0]
    assert {m.label:m.value for m in at.metric}['Ventas netas']==money(expected)
    print(f'PASS: dashboard summary and eight business pages, headline reconciliation and branch filter | mode={mode}')

if __name__=='__main__': main()
