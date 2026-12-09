# Revisión de plataforma y demostración (8 dic 2026)

## Qué cambia
- Dashboard: resumen ejecutivo y ocho vistas independientes Q01–Q08. Cada una conserva la consulta SQL original, filtros, indicadores, gráfica(s), lectura de negocio y detalle. Q06 cuenta SKU-sucursal, no suma unidades heterogéneas. No cambian las 14 tablas ni las transformaciones.
- Escenario público `fixture`: `config/simulation.json` parametriza semilla, 72 productos, intensidad de cada sucursal, estacionalidad mensual, tres niveles de demanda, rango de cantidades, costos, markup, probabilidad de devoluciones, facturas y crédito, y existencias. Son supuestos académicos, no ajustes estadísticos a la empresa. Se asegura un caso de faltante, baja y nula rotación por sucursal. Se produce un retorno de una unidad si se activa su probabilidad por venta; el demo conserva 7 facturas, 7 devoluciones y una copia exacta.
- `scripts/prepare.py --mode fixture --profile config/simulation.json` genera los archivos CSV/JSONL, UUID5 estables y manifiesto con parámetros y SHA-256. Con la misma semilla y versión se reproduce byte a byte. El productor **no inventa** datos: lee JSONL y publica en Kafka con `event_id` como clave. `KAFKA_PUBLISH_BATCH_SIZE` (5000 por defecto) y `KAFKA_LINGER_MS` (10) parametrizan el transporte; `acks=all`, idempotencia habilitada, LZ4, 1 partición, 1 réplica. No es una garantía de exactly-once end-to-end. Consumer usa offset en PostgreSQL; Silver deduplica.
- No regenerar `private`: se mantiene su preparación y su almacén. No mezclar fixture nuevo con antiguos volúmenes fixture: IDs y hashes de archivos cambian. Usar un proyecto Compose nuevo.
- Esquema: `docs/esquema_postgresql.svg` (14 tablas, columnas y tipos, PK/FK, 14 relaciones); PNG alternativo. Flechas FK → tabla referenciada. `control` no declara FKs físicas; sus enlaces son lógicos. La vista de claves reduce detalle para exponer. `trace_demo.py` consulta los registros reales de las dos primeras entradas demo tras ejecutarlo.

## Nuevo manifiesto público (reemplaza cifras fixture anteriores)
| Indicador | Inicial | Demo | Repetición |
|---|---:|---:|---:|
| Productos |72|72|72|
| Bronze mensajes |3457|3472|3472|
| Silver / Gold ventas únicas |3457|3471|3471|
| Gold inventario |504|1008|1008|
| Cortes |1|2|2|

14 nuevas ventas, 1 retransmisión idéntica, 7 cambios de departamento. 12 pruebas SQL y 5 huellas de Gold siguen siendo el criterio; los resultados de esta revisión se deberán certificar en WSL antes de exponerlos como obtenidos. El escenario privado conserva las cifras anteriores.

## Elección tecnológica y estrategias
PostgreSQL: SQL, restricciones y transacciones en un motor; evita operar un lake y un motor distribuido para este volumen. Kafka: desacopla productor/consumidor, persiste eventos y permite reproducir offsets; no se necesita CDC real de un ERP ni streaming continuo. CSV completo para fotografías y JSONL para eventos; batch delimitado para ejecución predecible. Medallón conserva recibidos, valida y publica un modelo analítico. Python + SQL versionado sustituye Airflow/dbt para un flujo pequeño; uv + Docker Compose fijan dependencias y servicios. Streamlit permite servir las ocho consultas sin desarrollar front-end separado. No afirmar que las alternativas no sirven: serían opciones si aumentara el alcance. Dimensión producto tipo 1; departamento local en hechos de fotografía, conserva historia por corte. FKs entre hechos y dimensiones; una venta y una fotografía no se cruzan directamente sin agregar al mismo grano.

## Instalación y ensayo
Desde el repositorio actual, superponer los archivos del ZIP. No tocar .env, data/private, data/prepared ni uv.lock. `uv run --locked python scripts/verify_sources.py --mode fixture`, `uv run --locked python scripts/test_transform_validation.py`, `uv run --locked python scripts/test_dashboard_helpers.py`, `uv run --locked python scripts/test_ingestion_logic.py`, `uv run --locked python scripts/update_revision_docs.py`. Para ver el dashboard privado actualizado, `docker compose up -d --build` y `docker compose exec -T dashboard python scripts/verify_dashboard.py`. Si la base privada ya recibió demo, conserva ese estado. El ensayo aislado `bash scripts/certify_fixture.sh` requiere puertos 55433/19093/8502 libres; detener entorno de ensayo usando su nombre impreso, no borrar entorno principal. Después publicar cambios y certificar clon nuevo.

## Demostración en vivo: clon separado
Antes de exponer: verificar autorización del profesor para repo privado, Docker activo, imágenes base descargadas y construcción ensayada; dejar libres 55434, 19094 y 8503 (certificación anterior debe estar detenida). No consumir demo del clon de exposición antes de mostrarlo. Preparar las instrucciones en un archivo de texto. La construcción inicial puede tomar más de 5 minutos: ensayar y preparar el clon y estado inicial antes del bloque si es preciso; explicar los comandos de arranque, no sacrificar las dos corridas. No reiniciar ni eliminar volúmenes del proyecto principal.

```bash
URL=$(git -C ~/proyectos/ingenieria-datos/proyecto-final remote get-url origin)
mkdir -p ~/proyectos/ingenieria-datos/demos
cd ~/proyectos/ingenieria-datos/demos
DIR=$(mktemp -d demo-edp-XXXXXX)
git clone "$URL" "$DIR"
cd "$DIR"
export DATA_MODE=fixture POSTGRES_PORT=55434 KAFKA_PORT=19094 DASHBOARD_PORT=8503
P="proyecto-final-demo-$(date +%s)"
docker compose -p "$P" config --quiet
docker compose -p "$P" up -d --build
docker compose -p "$P" ps -a
docker compose -p "$P" logs --tail=20 runner
```
Clona código/fixtures versionados; los puertos y nombre del proyecto separan las redes/volúmenes. Compose arranca PostgreSQL/Kafka, crea tópico, runner carga inicial y dashboard arranca después de runner. Abrir http://localhost:8503 y mostrar fecha inicial. Definir función (misma terminal):

```bash
run() { docker compose -p "$P" run --rm --no-deps -T runner python "$@"; }
run scripts/verify_warehouse.py --batch initial --save-fingerprint
```

Primera corrida: publica 15 mensajes, carga una foto, acepta 14 eventos únicos y guarda las cinco huellas de Gold.

```bash
run scripts/run.py --batch demo
run scripts/verify_demo.py
run scripts/verify_warehouse.py --batch demo --save-fingerprint
```

Segunda corrida: repite la misma entrega; checkpoints evitan relectura de datos nuevos, las pruebas de calidad siguen leyendo el almacén para comprobarlo; compara huellas contra la primera corrida demo.

```bash
run scripts/run.py --batch demo
run scripts/verify_warehouse.py --batch demo --expect-noop --compare-fingerprint
```

Mostrar registros de las dos últimas corridas completas, incluyendo inicio/fin, filas, estado:

```bash
docker compose -p "$P" exec -T postgres psql -U warehouse_admin -d operations_warehouse -P pager=off -c "WITH r AS (SELECT run_id,max(log_id) AS last_id FROM control.run_log GROUP BY run_id ORDER BY last_id DESC LIMIT 2) SELECT l.run_id,l.step,l.started_at,l.finished_at,l.rows_read,l.rows_written,l.rows_rejected,l.rows_skipped,l.status FROM control.run_log l JOIN r USING(run_id) ORDER BY l.log_id;"
```

Actualizar dashboard y elegir corte 13/10/2026, fin de ventas 13/10/2026. Si queda tiempo: `run scripts/trace_demo.py` imprime JSON original y filas persistidas para factura y devolución (factura 2 filas Bronze, 1 Silver, 1 Gold). Después: `docker compose -p "$P" stop` conserva volúmenes.

## Preguntas de defensa
**¿Cómo simularon Kafka?** Generamos eventos reproducibles con perfil JSON y semilla. Cada fila de JSONL contiene una operación validable; el productor publica el mensaje, Kafka asigna offset y consumer registra el mensaje. Parametrizamos el transporte sin cambiar el tópico de una partición. El duplicado se incluye deliberadamente en el demo, no es una garantía de que Kafka genere duplicados por sí mismo.

**¿Cuántas tablas de hechos?** Dos: `gold.fct_sales` grano folio-producto, PK event_id, FKs producto/sucursal/fecha, cantidades, importes, costo y utilidad con signo; `gold.fct_inventory_snapshot` grano producto-sucursal-fecha, PK compuesta, existencia, costo unitario, valor estimado, departamento y fechas de última compra/venta. Ambas comparten tres dimensiones. Las fotografías son semiaditivas en el tiempo; evitar sumar cortes. La tabla de ventas conserva cantidad absoluta y neta; DV resta en neta.
