# Plataforma de inteligencia operacional | Electrical Distribution Data Platform

Prototipo académico de Ingeniería de Datos para evaluar ventas, rentabilidad, devoluciones, clasificación ABC y capital invertido en inventarios de siete sucursales de una distribuidora de material eléctrico. No es un ERP ni un despliegue empresarial.

**Entrega:** [RFC](RFC.md) · [Bitácora](BITACORA.md) · [Guía de estudio](docs/GUIA_ESTUDIO.md) · [Guion de exposición](docs/GUION_EXPOSICION.md) · [Esquema](docs/warehouse_schema.md) · [Contratos](docs/data_contracts.md).

## Inicio rápido (clon limpio, escenario sintético)

Requisitos: Git, Docker Engine/Desktop con Compose v2, acceso a las imágenes y dependencias de Internet. Para los comandos opcionales en WSL: uv y Python compatible con `.python-version` (3.12). Si el repositorio es privado, se necesita permiso para clonarlo.

```bash
# Desde la raíz del repositorio recién clonado:
docker compose up -d --build
docker compose ps -a
```

Abrir http://localhost:8501. PostgreSQL y Kafka deben estar saludables; kafka-init y runner deben terminar con código 0; dashboard debe estar saludable. No se necesita Excel, `.env` ni instalar Python en el host para la ejecución Docker. Las dependencias se instalan dentro de la imagen con `uv sync --locked`. El modo predeterminado es `fixture`. En caso de conflicto de puertos, definir POSTGRES_PORT, KAFKA_PORT y DASHBOARD_PORT antes de levantar un proyecto aislado.

```bash
docker compose run --rm --no-deps -T runner python scripts/verify_warehouse.py --batch initial --save-fingerprint
docker compose exec -T dashboard python scripts/verify_dashboard.py
```

## Arquitectura

```mermaid
flowchart LR
  C[CSV catálogo e inventario] --> B[Bronze PostgreSQL]
  E[JSONL ventas históricas o sintéticas] --> P[Producer Python]
  P --> K[Kafka sales_events]
  K --> L[Consumer Python]
  L --> B
  B --> S[Silver: conformación y deduplicación]
  S --> G[Gold: modelo dimensional]
  G --> D[Streamlit: 4 páginas]
  B -.-> A[Control: checkpoints, run_log, rejected_rows]
  S -.-> A
  G -.-> A
```

Cinco servicios Compose (postgres, kafka, kafka-init, runner, dashboard), 14 tablas (3 Bronze, 3 Silver, 5 Gold, 3 Control), ocho transformaciones SQL ordenadas, doce pruebas SQL y ocho consultas de negocio. `scripts/run.py` coordina el proceso. El modelo Gold incluye dimensiones producto, sucursal y fecha, ventas al grano folio/SKU e inventarios al grano SKU/sucursal/corte. Departamento es atributo local historizado en snapshots. El valor de inventario nunca se suma entre fechas. Los indicadores se consultan en SQL; Streamlit presenta y agrega resultados.

## Demo incremental (ejecutar solo una vez antes de la repetición)

En un almacén fixture que todavía esté en el estado inicial:

```bash
docker compose run --rm --no-deps -T runner python scripts/run.py --batch demo
docker compose run --rm --no-deps -T runner python scripts/verify_demo.py
docker compose run --rm --no-deps -T runner python scripts/verify_warehouse.py --batch demo --save-fingerprint
docker compose run --rm --no-deps -T runner python scripts/run.py --batch demo
docker compose run --rm --no-deps -T runner python scripts/verify_warehouse.py --batch demo --expect-noop --compare-fingerprint
```

| Medida fixture | Inicial | Demo | Repetición |
|---|---:|---:|---:|
| Mensajes Bronze | 1348 | 1363 | 1363 |
| Ventas Gold | 1348 | 1362 | 1362 |
| Inventarios Gold | 168 | 336 | 336 |

Demo: 15 mensajes, 14 operaciones nuevas, una retransmisión y siete cambios de departamento. La repetición conserva huellas de las cinco tablas Gold. Se agregan logs, no hechos. En la interfaz pulsar Actualizar datos y seleccionar el 13 de octubre de 2026.

## Calidad, recuperación y observabilidad

`sql/tests/` contiene pruebas que devuelven filas malas (cero es éxito). Silver/Gold y sus checkpoints de transformación se confirman en una sola transacción. Ante error crítico se revierte esa transacción, se registra el fallo y se reintenta tras corregir su causa. Bronze conserva datos y offsets confirmados. No se garantiza exactamente una entrega en Kafka/PostgreSQL; la deduplicación de negocio evita ventas repetidas.

```bash
docker compose logs --tail=80 runner dashboard
docker compose exec -T postgres psql -U warehouse_admin -d operations_warehouse -c "SELECT run_id,step,started_at,finished_at,rows_read,rows_written,rows_rejected,rows_skipped,status FROM control.run_log ORDER BY log_id DESC LIMIT 28;"
```

Para ensayo aislado desde el código local: `bash scripts/certify_fixture.sh`. Para comprobar además que el remoto contiene todos los archivos: `bash scripts/certify_clean_clone.sh` (desde el repositorio ya publicado; clona origin y usa otros puertos y volúmenes; realiza también prueba de rollback y conciliación). Sus evidencias quedan en `logs/`, fuera de Git.

## Escenario privado opcional

El escenario fixture versionado es completamente sintético. Para reproducir el análisis privado con autorización, copiar los dos Excel de trabajo a `data/private/`, ejecutar `uv sync --locked`, `uv run --locked python scripts/prepare.py --mode private` y `uv run --locked python scripts/verify_sources.py --mode private`. Crear `.env` a partir de `.env.example` con DATA_MODE=private **antes de inicializar volúmenes nuevos e independientes**. No cambiar el modo de un almacén existente. En WSL se puede ejecutar `uv run --locked python scripts/run.py --batch initial`. Para resultados iniciales locales y conciliación: `uv run --locked python scripts/collect_evidence.py`.

Las fechas son simuladas (cortes 12 y 13 de octubre de 2026). Los datos históricos preparados corresponden a Hermosillo; las otras seis sucursales son simuladas. No publicar originales, derivados privados, logs, credenciales, capturas de indicadores privados ni evidencia comercial sin autorización. La sustitución de identificadores no garantiza anonimización. Los márgenes son académicos; no equivalen a utilidad neta o contabilidad fiscal. No se modelan compras, backorders, inventario continuo ni optimización de reposición.

## Organización del repositorio

- `data/fixtures/`: fuentes sintéticas reproducibles y manifiesto SHA-256.
- `scripts/`: preparación, ingesta, transformaciones, pruebas, orquestación y certificación.
- `sql/schema/`, `sql/transforms/`, `sql/tests/`, `sql/metrics/`: DDL, ocho transformaciones, doce pruebas y ocho consultas.
- `dashboard/`: interfaz Streamlit y utilidades de presentación.
- `docs/`: contratos, decisiones y materiales de exposición.
- `pyproject.toml`, `uv.lock`, `Dockerfile`, `docker-compose.yml`: entorno reproducible.

`docker compose stop` detiene servicios y conserva datos. `docker compose down` conserva volúmenes; **no ejecutar `down -v` sobre el entorno privado**. Si se requiere repetir demo desde cero, crear un proyecto fixture independiente. El proyecto es local, de un broker y una partición; no se propone como arquitectura de producción.

## Revisión de presentación — 8 dic 2026

Se conserva el diseño de 14 tablas, 8 consultas SQL, 12 pruebas y el escenario private. El fixture actualizado tiene 72 productos, 504 filas por fotografía, 3,457 eventos iniciales; demo: 15 mensajes, 14 ventas nuevas, 7 cambios de departamento. El nuevo dashboard presenta un resumen más 8 páginas Q01–Q08. El perfil reproducible está en `config/simulation.json`; no regenerar sobre volúmenes fixture anteriores. La configuración del transporte Kafka expone tamaño de lote y linger. Las cifras fixture y número de páginas de secciones históricas anteriores quedan sustituidas por estos valores. Revisar [documentación y demostración](docs/MEJORAS_PRESENTACION.md) y [esquema completo](docs/esquema_postgresql.svg). Resultados de integración de esta revisión pendientes de ejecución en WSL; certificaciones previas corresponden a la versión anterior.

