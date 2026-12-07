# Plataforma de inteligencia operacional

Proyecto académico de Ingeniería de Datos. PostgreSQL y Kafka constituyen la infraestructura del Paso 2; Streamlit se incorporará en el Paso 5.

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

## Paso 2 — infraestructura (WSL)

Superponer el paquete de Paso 2 al repositorio, sin borrar los archivos del Paso 1.

```bash
cp -n .env.example .env
uv lock
uv sync --locked
docker compose config --quiet
docker compose up -d --wait postgres kafka
docker compose run --rm --no-deps kafka-init
bash scripts/verify_infrastructure.sh
uv run --locked python scripts/verify_connections.py
```

El lock anterior queda desactualizado por las nuevas dependencias. Regenerarlo localmente con acceso a PyPI y versionarlo. No distribuir `.env`. Los puertos de host son 55432 y 19092, configurables antes de levantar servicios. Dentro de Compose se usan `postgres:5432` y `kafka:29092`. El `Dockerfile` se deja preparado para los próximos servicios de Python. Todavía no se carga ninguna venta ni catálogo en el almacén. `docker compose down` conserva los volúmenes; **no usar `down -v`** en un almacén con datos. Los scripts de inicialización solo se ejecutan con el volumen PostgreSQL vacío. No cambiar de modo fixture a private sobre la misma base/tópico; la separación de escenarios se formalizará con el runner.

Diagnóstico: `docker compose ps -a`, `docker compose logs --tail=80 postgres kafka`. Si falla el init de una base completamente nueva, revisar el error antes de decidir reconstruir el volumen; nunca borrar volúmenes de otros proyectos.

Contrato técnico: [esquema del almacén](docs/warehouse_schema.md).


<!-- step3-ingestion -->
## Paso 3 — ingesta inicial y checkpoints (WSL)

No sobrescribir el Compose corregido del Paso 2 ni borrar volúmenes. Elegir **un solo modo** sobre este almacén vacío. Los comandos sin `--mode` usan `DATA_MODE` en `.env` (por defecto fixture); si se quiere el escenario completo privado, configurar `DATA_MODE=private` antes de la primera ingesta. No mezclar modos. Para un segundo escenario usar otro proyecto Compose y puertos independientes para PostgreSQL y Kafka.

```bash
uv run --locked python scripts/test_ingestion_logic.py
uv run --locked python scripts/run_ingestion.py --batch initial
uv run --locked python scripts/verify_ingestion.py --batch initial
uv run --locked python scripts/run_ingestion.py --batch initial
uv run --locked python scripts/verify_ingestion.py --batch initial --expect-noop
```

Se reserva `--batch demo` para la prueba final, después de implementar Silver/Gold. En caso de error ejecutar nuevamente el mismo comando sin borrar datos, revisar `logs/ingestion.log` y `control.run_log`. Si hubo fallo entre publicación y checkpoint y se verificó que solo existen retransmisiones idénticas, el verificador admite `--allow-retransmissions`. No omitir offsets perdidos. El código no requiere nuevas dependencias ni un cambio de lock. Ver [bitácora](BITACORA.md) y [RFC](RFC.md).

