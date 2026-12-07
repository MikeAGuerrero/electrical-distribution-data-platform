# Guía de estudio y defensa

Lectura recomendada: RFC → este documento → BITACORA.md → recorrer scripts en el orden indicado. La meta es poder explicar qué problema resuelve cada pieza y qué ocurre al fallar, no memorizar sintaxis.

## 1. Recorrido de punta a punta

| Componente | Archivo para estudiar | Qué explicar |
|---|---|---|
| Preparación | scripts/prepare.py, verify_sources.py | Excel → CSV/JSONL, limpieza, semilla fija, UUID5 y SHA-256. El fixture no contiene históricos privados. |
| Infraestructura | docker-compose.yml, Dockerfile, pyproject.toml, uv.lock | Contenedor vs imagen vs volumen; puertos internos/externos; healthcheck y dependencias. uv fija versiones Python; Docker reproduce servicios. |
| Entrada batch | scripts/ingest_files.py | Archivos inmutables por hash; sucursales en metadatos de control. |
| Streaming simulado | scripts/producer.py, consumer.py | Topic, partición, offset, ACK, watermark, checkpoint. Kafka no es la base analítica ni hay OLTP real. |
| Control | scripts/ingestion_common.py, run_ingestion.py | Transacciones, advisory lock, run_id, estado y checkpoint; no se confirma progreso antes de durabilidad. |
| Silver y Gold | scripts/run_transform.py, transform_validation.py, sql/transforms/ | Tipos, reglas, deduplicación, grano, claves y publicación atómica. |
| Calidad | sql/tests/, verify_warehouse.py | Buscar filas malas; conciliación; huella ordenada por llave. |
| Serving | scripts/metrics.py, sql/metrics/, dashboard/app.py | Consultas parametrizadas, solo lectura, visualización, filtros. |
| Orquestación | scripts/run.py, docker-compose.yml | Flujo ordenado; si falla runner, no se inicia dashboard en una instalación nueva. |

## 2. Conceptos que debes defender

**¿Por qué Kafka si los archivos son Excel?** Para simular el origen transaccional y la entrega de eventos nuevos sin necesitar un ERP. CSV sigue siendo apropiado para fotografías completas. Se reproducen eventos desde archivos preparados; no se afirma streaming continuo.

**¿Por qué Bronze, Silver y Gold?** Bronze conserva lo recibido y permite auditar/reprocesar. Silver valida contratos, tipifica y deduplica. Gold ofrece un grano dimensional estable y medidas de negocio. Control conserva progreso y auditoría.

**¿Cuál es el grano?** Una operación comercial por combinación folio/SKU, identificada por evento. Una fotografía por producto/sucursal/fecha. No se unen hechos directamente a grano distinto: se agregan o relacionan por dimensiones y corte. El valor inventario es semiaditivo respecto del tiempo.

**¿Qué es una dimensión lentamente cambiante?** Tipo 1 reemplaza atributos descriptivos del producto sin reconstruir su historia; tipo 2 conserva versiones con vigencias. El departamento no pertenece a producto global: aquí se conserva por snapshot local. Solo se conoce el estado en los cortes capturados; no se conoce el instante exacto entre cortes.

**¿Incremental vs idempotente?** Incremental lee novedades, no vuelve a procesar todo. Idempotente conserva el resultado al repetir la misma entrada. Offset y raw_id siguiente permiten incrementalidad; identidad estable, unicidad, transacciones y upserts permiten idempotencia. Las pruebas leen el almacén y generan auditoría aun cuando no haya novedades.

**¿Exactamente una vez?** No hay transacción distribuida entre Kafka y PostgreSQL. Un ACK seguido de un fallo antes de guardar progreso puede causar reenvío. Bronze conserva reentregas; Silver deduplica por identidad y folio/SKU. No confundir offset con event_id: el primero identifica posición de transporte, el segundo la operación de negocio.

**¿Qué falla y qué se recupera?** La conexión a PostgreSQL se reintenta de forma acotada. Cada lote confirmado en Bronze queda persistente. Silver/Gold y checkpoints se revierten juntos ante fallo crítico; el registro de fallo usa otra conexión. Reejecutar tras corregir la causa recupera lo pendiente. Si hay pérdida de offsets se detiene en vez de saltarse información. No hay recuperación mágica de un volumen destruido.

**¿Cómo se prueban los resultados?** Las 12 consultas buscan filas inválidas. Verificación de conteos contra manifiesto, conciliación financiera por fecha/sucursal/tipo/procedencia, pruebas de dashboard y huella de las cinco tablas Gold. Huella igual comprueba contenido igual bajo el método implementado, no solo número de filas. El ensayo de rollback comprueba Gold y checkpoints previos, además de logs de fallo.

**¿Por qué no Airflow/Spark/dbt?** Volumen y alcance permiten un orquestador Python explícito y SQL de PostgreSQL. Minimiza servicios, simplifica la reproducción. Si hubiera necesidad de mayor escala, concurrencia u operación continua, se reevaluaría la arquitectura.

## 3. Indicadores y trampas

- Ventas netas = F + N + DV con signo; utilidad bruta = ventas netas − costo total con signo; margen = utilidad total / ventas netas positivas agregadas. No promediar márgenes por partida.
- Tasa monetaria devolución = importe devuelto absoluto / ventas brutas F y N. No conocemos causa ni factura original.
- Inventario = existencia × último costo; una estimación a la fecha, no valor contable oficial. No sumar cortes. Costos imputados identificados.
- Rotación: baja ≥6 meses, nula ≥18 según límites SQL, con protección de compras recientes y evidencia de ventas. Fechas desconocidas no prueban inactividad. No es rotación financiera exacta.
- STOCK sin existencia y demanda neta positiva en 18 meses: señal para investigar, no backorder real ni recomendación de cantidad de compra.
- ABC: ordenar ventas netas positivas por sucursal, calcular participación acumulada; artículo que cruza el umbral pertenece a la clase que completa; sin venta positiva queda fuera. Filtrar marca después de clasificar.
- Crecimiento mensual: comparar meses consecutivos completos; no comparar mes parcial con completo.

## 4. Preguntas probables

| Pregunta | Respuesta breve |
|---|---|
| ¿Cómo iniciar sin Excel? | Fixture versionado, `docker compose up -d --build`, runner inicial y dashboard. |
| ¿Dónde se registran las corridas? | `control.run_log`: UUID, paso, tiempos, leídas, escritas, rechazadas, omitidas, estado y checkpoints. |
| ¿Por qué 15 mensajes y 14 ventas? | Un evento tiene dos recepciones Kafka, conserva event_id; Bronze 15, Silver/Gold 14. |
| ¿Por qué conservar clientes y vendedores en Silver? | Trazabilidad y posible extensión; fuera del alcance de los indicadores Gold. |
| ¿Puede calcular demanda de todas las sucursales reales? | No. Solo Hermosillo histórico preparado; seis sucursales sintéticas. |
| ¿Por qué no se puede reproducir exactamente el ERP? | Modelo idealizado y fuentes depuradas; se explicitan reglas artificiales y limitaciones. |
| ¿Qué pasa si se ejecuta dos veces? | Checkpoints saltan entradas ya procesadas; Gold igual, logs nuevos. |
| ¿Qué cambiarías para producción? | Autorización y privacidad, roles mínimos, TLS, backups, observabilidad externa, contratos evolutivos, CDC real, orquestación y alta disponibilidad según necesidad. |

## 5. Orden sugerido de estudio antes de exponer

1. Problema, ocho preguntas de negocio y límites del dato (RFC y dashboard).
2. Arquitectura y cinco servicios (dibujar de memoria).
3. Grano, llaves y medidas (dibujar cinco tablas Gold).
4. Recorrido de un evento y un snapshot; checkpoints, rollback y logs.
5. Ensayo verbal con el guion cronometrado, sin consumir demo privado.
