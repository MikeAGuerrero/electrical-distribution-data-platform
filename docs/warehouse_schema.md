# Contrato físico del almacén — Paso 2

El DDL se ejecuta en orden 01–05 una sola vez al inicializar PostgreSQL 18. DDL no es transformación: cada tabla conformada se poblará con su propia transformación versionada en pasos 3–4. No hay semillas operativas todavía.

| Tabla | Identidad y origen |
|---|---|
| bronze.catalog_raw | raw_id; UNIQUE (file_sha256,row_number); payload JSONB de una fila CSV |
| bronze.inventory_raw | igual, separado por fuente |
| bronze.sales_events_raw | raw_id; UNIQUE (topic,kafka_partition,kafka_offset); payload textual original, event_id textual opcional |
| silver.products | product_code; referencia source_raw_id a Bronze |
| silver.inventory_snapshots | snapshot_date,branch_id,product_code; referencia Bronze |
| silver.sales_lines | event_id UUID; UNIQUE(document_number,product_code); referencia Bronze |
| gold.dim_product | product_sk estable; product_code UNIQUE |
| gold.dim_branch | branch_id natural, 1–7 |
| gold.dim_date | date_key YYYYMMDD; calendar_date UNIQUE |
| gold.fct_sales | event_id; UNIQUE(document_number,product_sk); referencias a las tres dimensiones |
| gold.fct_inventory_snapshot | product_sk,branch_id,date_key; referencias a las tres dimensiones |
| control.checkpoints | checkpoint_key; next_position; metadata JSONB |
| control.run_log | log_id; run_id agrupador UUID; paso, estado, inicio/fin y conteos |
| control.rejected_rows | rejection_id; UNIQUE(source_table,source_raw_id,reason_code) |

## Convenciones para los próximos pasos

- Bronze CSV conserva todas las columnas de origen como JSONB (valores de texto o nulos según contrato del loader), y número de registro desde 1 sin encabezado. El archivo original queda fuera del almacén; JSONB no garantiza preservar su representación byte a byte. El hash identifica la entrega. Bronze Kafka preserva payload textual, incluso si no se puede parsear como JSON. El ID de evento no es único aquí.
- `next_position` es el primer offset/ID aún no procesado (cursor exclusivo del último confirmado). Kafka: `kafka:sales_events:0`, iniciar con 0, avanzar a offset+1. Transformaciones: `silver:catalog_raw`, `silver:inventory_raw`, `silver:sales_events_raw`, etc.; leer raw_id >= next_position (IDs desde 1, pueden tener saltos). Checkpoint de archivo: `file:<tipo>:<sha256>`, next_position=1 tras confirmación; metadata con filas, corte, modo. Confirmar junto con los datos; usar bloqueo de ejecución y no mezclar escenarios. El runner guardará modo en `control.checkpoints` con clave `dataset_mode`.
- `rows_skipped` cuenta duplicados u omitidos; `rows_written` cuenta filas insertadas/actualizadas según la etapa; registrar detalle y checkpoints. Duración se obtiene de finished_at-started_at. Rechazos referencian tabla Bronze e ID, no guardan copia del payload privado.
- `quantity` es original positiva. `net_quantity` es columna generada en Silver y Gold: no incluirla en INSERT/UPDATE. `inventory_value` se genera en Gold; no insertarlo. Fechas y montos no se reinterpretan. `numeric(20,2)` evita errores de coma flotante. `last_unit_cost` nullable para representar desconocido (los datos preparados actuales tienen valores positivos).
- Fechas de compra/venta pueden ser NULL, nunca cero ni fecha artificial para reemplazar ausentes. Silver valida que no superen el corte. Marca/modelo/unidad/proveedor y alias de cliente/vendedor pueden ser NULL. Se preserva el código como texto (ceros iniciales).
- `data_origin` se mantiene por fila; `cost_estimated` en ventas e inventario. En Gold no se publican aliases de cliente/vendedor. El departamento queda en el snapshot, con historia por corte. Correcciones de producto son Tipo 1.
- `source_raw_id` conserva trazabilidad. Gold ventas referencia también Silver por event_id. No borrar Bronze/Silver con Gold dependiente; reconstruir de arriba hacia abajo en orden de dependencias o usar otro almacén. No modificar las llaves naturales.
- Se admite importe de venta cero (por contrato preparado) pero costo debe tener signo estricto según tipo; ganancia puede ser negativa. No deducir IVA nuevamente. Validación de cabecera por folio, completitud de fotografía y conflictos de identidad se implementará en el pipeline, no solo con CHECK.
- Entorno académico de un broker, una partición, réplica 1 y PLAINTEXT restringido a localhost/red interna. No hay alta disponibilidad ni seguridad productiva. Kafka retiene mensajes siete días: preservar Bronze para relecturas largas y no perder mensajes pendientes por retención. Las imágenes están etiquetadas, no fijadas por digest.
