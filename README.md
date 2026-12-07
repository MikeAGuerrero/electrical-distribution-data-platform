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



<!-- step4-transformation -->
## Paso 4: Silver, Gold y calidad

Desde la raíz, con el escenario ya vinculado y PostgreSQL/Kafka operativos:

```bash
uv run --locked python scripts/update_step4_docs.py
uv run --locked python scripts/test_transform_validation.py
uv run --locked python scripts/run.py --batch initial
uv run --locked python scripts/verify_warehouse.py --batch initial --save-fingerprint
uv run --locked python scripts/run.py --batch initial
uv run --locked python scripts/verify_warehouse.py --batch initial --expect-noop --compare-fingerprint
```

El primer `run.py` aprovecha Bronze ya cargado; la segunda corrida no cambia Gold. Las huellas se guardan en `logs/` (no versionado). El dashboard consumirá las consultas de `sql/metrics/` mediante `scripts/metrics.py`. No ejecutar `--batch demo` hasta tener el dashboard. Si hay un error, revisar `logs/ingestion.log` y el traceback; repetir tras corregir, no eliminar volúmenes. Para comprobar rollback (opcional), `uv run --locked python scripts/run_transform.py --fail-before-commit` devuelve código distinto de cero intencionalmente; repetir el runner normal para recuperar el estado de auditoría exitoso. No se cambia la configuración existente de Docker Compose ni `uv.lock`.



<!-- step5-dashboard -->
## Paso 5: Dashboard y certificación integral

En el entorno principal existente, conservar `.env` (modo private o fixture) y volúmenes. Desde la raíz:

```bash
uv run --locked python scripts/update_step5_docs.py
uv run --locked python scripts/test_dashboard_helpers.py
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=40 runner
docker compose exec -T dashboard python scripts/verify_dashboard.py
```

Abrir http://localhost:8501. Compose arranca PostgreSQL y Kafka, crea el tópico (kafka-init), ejecuta la carga inicial y las pruebas (runner), y arranca Streamlit solo si el runner termina correctamente. Los servicios kafka-init y runner deben terminar con código 0; no son demonios. El runner usa `data/prepared` solo cuando DATA_MODE=private; el fixture está incluido en la imagen. El dashboard no monta las fuentes privadas y usa Gold exclusivamente para indicadores; también consulta control para estado. Las conexiones se realizan por DNS interno. `app_logs` es un volumen de logs de contenedor, separado de `logs/` de WSL. Para consultar `docker compose logs runner` o `docker compose run --rm --no-deps runner ls logs`.

Certificación integral independiente (no consume el demo privado):

```bash
bash scripts/certify_fixture.sh
```

Usa un proyecto Compose nuevo, puertos 55433/19093/8502, y volúmenes distintos. Si hay colisión, configurar CERT_POSTGRES_PORT, CERT_KAFKA_PORT, CERT_DASHBOARD_PORT. Los datos del proyecto principal no se borran. El script verifica estado inicial, cuatro páginas, demo (15 mensajes, 14 nuevas ventas, siete cambios de departamento) y reejecución sin cambios de Gold. Al terminar detener o eliminar únicamente el proyecto de certificación indicado por el script. No ejecutar `down -v` en el principal.

Para una demostración en vivo sobre el entorno principal, solo cuando se decida consumir el lote:

```bash
uv run --locked python scripts/run.py --batch demo
uv run --locked python scripts/verify_demo.py
uv run --locked python scripts/verify_warehouse.py --batch demo --save-fingerprint
uv run --locked python scripts/run.py --batch demo
uv run --locked python scripts/verify_warehouse.py --batch demo --expect-noop --compare-fingerprint
```

En Streamlit pulsar Actualizar datos y seleccionar el nuevo corte y fecha final de ventas. No hay recarga automática ni programación periódica. El dashboard se puede ejecutar desde WSL con `uv run --locked streamlit run dashboard/app.py` si se detiene antes el contenedor dashboard para liberar 8501. Los comandos de WSL usan `.env` y los puertos publicados; los contenedores usan los puertos internos.

