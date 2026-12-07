"""Read-only Streamlit dashboard for operational intelligence."""
from pathlib import Path
import sys
import logging
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'dashboard'))
import pandas as pd
import streamlit as st
from ingestion_common import connect, checkpoint, MODE_KEY
from metrics import query
from presentation import PAGES, ORIGINS, total, pct, money, percentage, group_totals

st.set_page_config(page_title='Inteligencia operacional', page_icon='📊', layout='wide')
LABELS = dict(branch_id='ID sucursal', branch_name='Sucursal', month='Mes', net_sales='Ventas netas',
    gross_profit='Utilidad bruta', total_cost='Costo de venta', margin_pct='Margen (%)', growth_pct='Crecimiento (%)',
    lines='Partidas', estimated_cost_lines='Costos estimados (partidas)', product_code='Clave', description='Descripción',
    brand='Marca', unit='Unidad', net_quantity='Cantidad neta', department='Departamento', products='Registros SKU-sucursal',
    inventory_value='Valor de inventario', estimated_cost_products='Costos estimados (SKU-sucursal)', stock_quantity='Existencia',
    last_purchase_date='Última compra', last_sale_date='Última venta (foto)', last_observed_sale='Última venta (histórico)',
    recency_discrepancy='Discrepancia de fecha', rotation='Rotación', demand_quantity='Demanda neta', gross_sales='Ventas brutas',
    return_amount='Devoluciones', return_profit_impact='Impacto en utilidad', return_rate_pct='Tasa de devolución (%)',
    share_pct='Participación (%)', cumulative_pct='Acumulado (%)', abc_class='Clase ABC', full_month='Mes completo')
MONEY_FIELDS = {'net_sales','gross_profit','total_cost','inventory_value','gross_sales','return_amount','return_profit_impact'}
PERCENT_FIELDS = {'margin_pct','growth_pct','return_rate_pct','share_pct','cumulative_pct'}

def frame(rows):
    return pd.DataFrame([{k: float(v) if isinstance(v, Decimal) else v for k,v in r.items()} for r in rows])

def table(rows, fields=None):
    if not rows:
        st.info('No hay registros para estos filtros.'); return
    df = frame(rows)
    if fields is not None: df = df[fields]
    config = {k: st.column_config.NumberColumn(LABELS.get(k,k), format='$%.2f') for k in df if k in MONEY_FIELDS}
    config.update({k: st.column_config.NumberColumn(LABELS.get(k,k), format='%.2f%%') for k in df if k in PERCENT_FIELDS})
    config.update({k: LABELS.get(k,k) for k in df if k not in config})
    st.dataframe(df, column_config=config, hide_index=True, use_container_width=True)

def bars(rows, x, y):
    if rows:
        st.bar_chart(frame(rows).rename(columns=LABELS), x=LABELS.get(x,x), y=LABELS.get(y,y))
    else: st.info('Sin datos para graficar.')

def indicators(items):
    for col,(label,value) in zip(st.columns(len(items)),items): col.metric(label,value)

def sales_summary(rows):
    sales,profit=total(rows,'net_sales'),total(rows,'gross_profit')
    return sales,profit,pct(profit,sales)

def main(conn):
    with conn.transaction():
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        mode=checkpoint(conn,MODE_KEY)[1].get('mode')
        bounds=conn.execute('SELECT min(d.calendar_date), max(d.calendar_date) FROM gold.fct_sales f JOIN gold.dim_date d USING(date_key)').fetchone()
        cuts=[r[0] for r in conn.execute('SELECT DISTINCT d.calendar_date FROM gold.fct_inventory_snapshot f JOIN gold.dim_date d USING(date_key) ORDER BY 1 DESC')]
        branches=dict(conn.execute('SELECT branch_id,branch_name FROM gold.dim_branch ORDER BY branch_id').fetchall())
        brands=[r[0] for r in conn.execute('SELECT DISTINCT brand FROM gold.dim_product WHERE brand IS NOT NULL ORDER BY brand')]
        departments=[r[0] for r in conn.execute('SELECT DISTINCT department FROM gold.fct_inventory_snapshot ORDER BY department')]
        quality=conn.execute("SELECT status,finished_at FROM control.run_log WHERE step='quality_tests' ORDER BY log_id DESC LIMIT 1").fetchone()
        latest=conn.execute('SELECT status,step FROM control.run_log ORDER BY log_id DESC LIMIT 1').fetchone()
        if not bounds[0] or not cuts or not branches:
            st.info('Gold todavía no contiene una carga completa. Ejecuta el pipeline inicial.'); return
        st.sidebar.header('Navegación')
        page=st.sidebar.radio('Página',PAGES,key='page')
        st.sidebar.header('Filtros')
        branch=st.sidebar.selectbox('Sucursal',[None,*branches],format_func=lambda k: 'Todas' if k is None else branches[k],key='branch')
        origin=ORIGINS[st.sidebar.selectbox('Procedencia',list(ORIGINS),key='origin')]
        brand=st.sidebar.selectbox('Marca',[None,*brands],format_func=lambda x:'Todas' if x is None else x,key='brand')
        start=st.sidebar.date_input('Ventas desde',bounds[0],min_value=bounds[0],max_value=bounds[1],key='start')
        end=st.sidebar.date_input('Ventas hasta',bounds[1],min_value=bounds[0],max_value=bounds[1],key='end')
        cut=st.sidebar.selectbox('Corte de inventario',cuts,format_func=lambda x:x.strftime('%d/%m/%Y'),key='cut')
        dept=st.sidebar.selectbox('Departamento (solo inventario)',[None,*departments],format_func=lambda x:'Todos' if x is None else x,key='dept')
        st.sidebar.button('Actualizar datos',key='refresh')
        st.sidebar.caption('El corte de inventario es independiente del periodo de ventas.')
        st.title(page)
        st.caption(f'Inteligencia operacional | {"Escenario privado" if mode=="private" else "Escenario sintético publicable"} | MXN | Corte: {cut:%d/%m/%Y}')
        st.info('Prototipo académico. Las operaciones sintéticas no representan desempeño real. Los importes siguen la convención académica del RFC.')
        if quality and quality[0]=='ok': st.caption(f'Última verificación de calidad: {quality[1]} (hora del servidor)')
        else: st.warning('No se encontró una verificación de calidad exitosa reciente.')
        if latest and latest[0]!='ok': st.warning(f'Última etapa registrada: {latest[1]} ({latest[0]}). Se muestra Gold confirmado.')
        if start>end:
            st.warning('La fecha inicial de ventas no puede ser posterior a la final.'); return
        if origin: st.caption('La procedencia filtra cada tabla de hechos; las ventas y el inventario pueden tener orígenes distintos.')
        def q(n):
            return query(conn,n,start_date=start,end_date=end,snapshot_date=cut,branch_id=branch,origin=origin,brand=brand,department=dept)
        if page==PAGES[0]: executive(q)
        elif page==PAGES[1]: commercial(q)
        elif page==PAGES[2]: inventory(q)
        else: returns(q)

def executive(q):
    monthly,branches,stock=q(1),q(2),q(4)
    sales,profit,margin=sales_summary(branches)
    indicators([('Ventas netas',money(sales)),('Utilidad bruta',money(profit)),('Margen bruto',percentage(margin)),('Inventario al corte',money(total(stock,'inventory_value')))])
    st.caption('Margen = utilidad total / ventas netas totales (si son positivas). El inventario se valora al último costo; el departamento no filtra ventas.')
    if not branches: st.info('Sin partidas de ventas para la selección.')
    st.subheader('Evolución mensual (Q01)')
    series=group_totals(monthly,['month'],['net_sales','gross_profit'])
    if series: st.line_chart(frame(series).sort_values('month').rename(columns=LABELS),x='Mes',y=['Ventas netas','Utilidad bruta'])
    st.caption('El crecimiento mensual por sucursal se calcula únicamente entre meses consecutivos completos con base positiva.')
    table(monthly,['branch_name','month','net_sales','gross_profit','margin_pct','growth_pct','full_month'])
    st.subheader('Comparación entre sucursales (Q02)')
    left,right=st.columns(2)
    with left: bars(branches,'branch_name','net_sales')
    with right: bars(branches,'branch_name','gross_profit')
    table(branches)
    st.caption(f'Partidas con costos estimados: {int(total(branches,"estimated_cost_lines")):,}.')

def commercial(q):
    rows,abc=q(3),q(8)
    sales,profit,margin=sales_summary(rows)
    indicators([('Ventas netas',money(sales)),('Utilidad bruta',money(profit)),('Margen bruto',percentage(margin))])
    st.subheader('Productos y marcas (Q03)')
    brands=group_totals(rows,['brand'],['net_sales','gross_profit'])
    for r in brands: r['margin_pct']=pct(r['gross_profit'],r['net_sales'])
    brands.sort(key=lambda r:r['net_sales'],reverse=True)
    bars(brands[:15],'brand','net_sales'); table(brands)
    st.write('Detalle por producto, agregado sobre las sucursales seleccionadas')
    table(rows)
    st.subheader('Clasificación ABC (Q08)')
    st.caption('Clasificación por sucursal y periodo sobre ventas netas positivas; el producto que cruza un umbral completa esa clase. El filtro de marca se aplica después de clasificar.')
    if abc:
        summary=frame(abc).groupby(['branch_name','abc_class'],as_index=False).agg(products=('product_code','size'),net_sales=('net_sales','sum'))
        st.bar_chart(summary.rename(columns=LABELS),x='Sucursal',y=LABELS['products'],color='Clase ABC',stack=True)
        table(summary.to_dict('records'))
    table(abc)

def inventory(q):
    value,rotation,stockouts=q(4),q(5),q(6)
    low=[r for r in rotation if r['rotation']=='BAJA']; dead=[r for r in rotation if r['rotation']=='NULA']
    indicators([('Valor de inventario',money(total(value,'inventory_value'))),('Baja rotación',money(total(low,'inventory_value'))),('Nula rotación',money(total(dead,'inventory_value'))),('Posibles faltantes',f'{len(stockouts):,}')])
    st.caption('Fotografía de un único día. Nunca se suman existencias de distintos cortes. Los conteos representan combinaciones SKU-sucursal.')
    st.subheader('Capital por sucursal, marca y departamento (Q04)')
    branches=group_totals(value,['branch_name'],['inventory_value']); departments=group_totals(value,['department'],['inventory_value']); brands=group_totals(value,['brand'],['inventory_value'])
    a,b=st.columns(2)
    with a: bars(branches,'branch_name','inventory_value')
    with b: bars(departments,'department','inventory_value')
    st.write('Marcas con mayor capital invertido'); bars(sorted(brands,key=lambda r:r['inventory_value'],reverse=True)[:15],'brand','inventory_value')
    table(value)
    st.caption(f'Registros con costos estimados: {int(total(value,"estimated_cost_products")):,}.')
    st.subheader('Rotación y capital comprometido (Q05)')
    st.caption('Baja: sin venta ni compra reciente durante 6 meses. Nula: 18 meses. Las fechas desconocidas se identifican sin inferir inactividad; ventas observadas pueden actualizar la referencia de última venta.')
    grouped=group_totals(rotation,['rotation'],['inventory_value']); bars(grouped,'rotation','inventory_value'); table(grouped)
    statuses=sorted({r['rotation'] for r in rotation}); selected=st.multiselect('Mostrar estados de rotación',statuses,default=statuses,key='rotation')
    st.caption(f'Discrepancias de última venta: {sum(bool(r["recency_discrepancy"]) for r in rotation):,}.')
    table([r for r in rotation if r['rotation'] in selected])
    st.subheader('Materiales STOCK sin existencia con demanda histórica (Q06)')
    st.caption('Demanda neta de los 18 meses anteriores al corte, incluyendo devoluciones. No equivale a un backorder; cantidades de distintas unidades no se suman.')
    table(stockouts)

def returns(q):
    rows=q(7); gross=total(rows,'gross_sales'); amount=total(rows,'return_amount'); impact=total(rows,'return_profit_impact')
    indicators([('Ventas brutas F/N',money(gross)),('Importe devuelto',money(amount)),('Tasa monetaria',percentage(pct(amount,gross))),('Impacto en utilidad',money(impact))])
    st.caption('Tasa = importe de devoluciones / ventas brutas F y N. El impacto en utilidad conserva su signo; no implica conocer la factura original ni el motivo de devolución.')
    st.subheader('Devoluciones por sucursal (Q07)')
    a,b=st.columns(2)
    with a: bars(rows,'branch_name','return_amount')
    with b: bars([r for r in rows if r['return_rate_pct'] is not None],'branch_name','return_rate_pct')
    table(rows)

try:
    with connect() as conn: main(conn)
except Exception as exc:
    logging.error('Dashboard query failed (%s)', type(exc).__name__)
    st.error('No se pudo consultar el almacén. Revisa PostgreSQL, el pipeline y los registros locales.')
