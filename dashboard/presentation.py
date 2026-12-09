"""Presentation-only helpers; business formulas are shared with Gold SQL."""
from decimal import Decimal
from collections import defaultdict

PAGES = ('Resumen ejecutivo', 'Q01 · Evolución de ventas', 'Q02 · Rentabilidad por sucursal', 'Q03 · Productos y marcas', 'Q04 · Valor de inventario', 'Q05 · Rotación de inventario', 'Q06 · Posibles faltantes', 'Q07 · Devoluciones', 'Q08 · Clasificación ABC')
ORIGINS = {'Todas': None, 'Histórica preparada': 'historical_prepared', 'Sintética': 'synthetic'}

def total(rows, field):
    return sum((Decimal(str(r[field])) for r in rows if r.get(field) is not None), Decimal(0))

def pct(numerator, denominator):
    return Decimal(100)*numerator/denominator if denominator > 0 else None

def money(value):
    return '—' if value is None else f'${value:,.2f}'

def percentage(value):
    return '—' if value is None else f'{value:,.2f}%'

def group_totals(rows, keys, fields):
    groups = defaultdict(lambda: {field: Decimal(0) for field in fields})
    for row in rows:
        k = tuple(row.get(key) if row.get(key) is not None else 'SIN DATO' for key in keys)
        for field in fields:
            if row.get(field) is not None:
                groups[k][field] += Decimal(str(row[field]))
    return [dict(zip(keys, k), **values) for k, values in groups.items()]
