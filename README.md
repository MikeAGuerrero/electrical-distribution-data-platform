# Plataforma de inteligencia operacional

Proyecto académico de Ingeniería de Datos. PostgreSQL, Kafka y Streamlit serán implementados en los pasos siguientes. El presente paso prepara fuentes, no levanta servicios.

## Paso 1 — ejecución desde la raíz (WSL)

```bash
uv sync --locked
uv run --locked python scripts/prepare.py --mode fixture
uv run --locked python scripts/verify_sources.py --mode fixture
```

Modo privado opcional: copiar los dos Excel originales (nombres exactos) a `data/private/`. Ejecutar:

```bash
uv run --locked python scripts/prepare.py --mode private
uv run --locked python scripts/verify_sources.py --mode private
```

Los modos **no deben mezclarse**. `data/fixtures/` es un escenario 100 % sintético, publicable y autónomo, con 24 SKU; `data/prepared/` contiene el escenario académico basado en los Excel privados, más simulación de seis sucursales. Los derivados privados conservan códigos, marcas e importes comerciales: no son públicos aunque clientes, vendedores, proveedores y folios se hayan sustituido por aliases. No subir originales, derivados ni manifiestos privados a GitHub. Los alias no constituyen garantía de anonimización irreversible.

Archivos de cada escenario: `products.csv`, `branches.csv`, `inventory_initial.csv`, `sales_initial.jsonl`, `inventory_demo.csv`, `sales_demo.jsonl`, `manifest.json`. El manifiesto contiene conteos y SHA-256. El modo privado agrega `preparation_issues.jsonl` con filas de origen y razones. Las fotos demo incluyen un cambio de departamento por sucursal; el lote demo contiene 14 eventos nuevos y una reentrega idéntica. Las fechas son de simulación, no del sistema actual. La preparación es determinista para los mismos archivos y versión del script.

Documentación: [RFC](RFC.md), [Bitácora](BITACORA.md), [contratos](docs/data_contracts.md).
