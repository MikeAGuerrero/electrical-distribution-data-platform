# Bitácora de desarrollo y aprendizaje

Proyecto: Plataforma de inteligencia operacional para distribución de material eléctrico.

## Registro 00 — Cierre del planteamiento conceptual (6 de diciembre de 2026)

**Estado:** diseño propuesto, no implementado ni certificado.

### Acuerdos

El sistema es académico y modela una operación ideal. Las reglas pueden diferir del ERP real; los cambios de fuentes, la anonimización y la simulación se documentan. Se usarán siete sucursales: 1 JUAREZ, 2 CASTELLON, 3 NUEVO LEON, 4 ISLAS AGRARIAS, 5 PEÑASCO, 6 OBREGON y 7 HERMOSILLO. El histórico preparado corresponde a Hermosillo, las demás sucursales se generan sintéticamente. No se implementará OLTP: Kafka simula sus eventos. El almacén se construirá en PostgreSQL y la entrega será Streamlit. El entorno incluye Docker Compose, Python/uv y Git. La rúbrica final requiere RFC y repositorio aunque no se entreguen tareas 5/6 separadas.

### Conceptos para estudiar después

- OLTP registra transacciones; OLAP analiza. El producer reemplaza la fuente OLTP, Kafka desacopla la generación de la carga analítica; Kafka no es el almacén dimensional.
- Grano: ventas = una partida por documento y producto; inventario = un producto en una sucursal en una fecha de corte. Mezclar granos multiplica totales; agregar cada hecho antes de cruzar.
- Dimensión: descripción de una entidad; hecho: observación medible. Gold tiene cinco tablas propuestas (dos hechos, tres dimensiones), mientras Bronze/Silver y control tienen responsabilidades distintas.
- SCD tipo 1 corrige datos maestros sin guardar versiones en la dimensión. El departamento es sucursal-específico y se historiza con fotografías; no es correcto globalizarlo ni afirmar que se conoce el instante exacto del cambio.
- Medida semiaditiva: existencia y valor de inventario se comparan en el tiempo, no se suman entre cortes. Margen y tasa de devolución son cocientes de sumas; no promediar porcentajes por fila.
- Incrementalidad e idempotencia no son lo mismo: una evita releer datos ya procesados, la otra evita cambiar el resultado al repetirlos. Offset de Kafka identifica entrega; event_id identifica operación. Bronze conserva reenvíos, Silver/Gold los deduplican.
- Checkpoint: posición confirmada después de guardar datos. Si se adelanta antes del commit, se pueden perder registros. Mantener progreso separado por etapa facilita recuperar fallos.
- Calidad: buscar filas malas, además de controlar frescura, volumen y cuadre. No considerar pérdida comercial como error. Rollback impide exponer Gold parcialmente actualizado; los logs de fallo deben sobrevivir al rollback.
- Reproducibilidad: versiones fijadas por uv, servicios por Docker Compose, semillas deterministas, configuración sin secretos y Git como registro de cambios.

### Decisiones que requieren revisión antes de una aplicación empresarial

1. Duplicados históricos: se tratarán como anomalías bajo el supuesto académico; no se conoce el identificador de partida real. Se conservan totales de líneas distintas consolidadas cuando son compatibles, y se registran los descartes.
2. Precio de venta no equivale a costo. `SUBTOTAL/CANTIDAD` es precio; un costo cero requiere costo total válido, ganancia fiable o imputación documentada. Marcar estimaciones.
3. Se adopta convención académica de importe posterior a IVA sin validar información fiscal; no presentar utilidad contable certificada.
4. ABC por valor de venta neto positivo, umbrales 80/95% y desempate por clave; SKU que cruza umbral permanece en clase que completa. NR/baja: 18/6 meses, respectivamente, sin venta ni compra en cada ventana, con tratamiento separado de historial insuficiente. Son reglas propuestas para validar.
5. Fotografías: la del 12 de octubre de 2026 es el corte inicial. La historia de departamento empieza en ese corte; no simular historia previa como real. Inventario sintético y eventos sintéticos llevan procedencia explícita.
6. No publicar datos originales, nombres o cifras confidenciales sin autorización. Los fixtures sintéticos permiten ejecutar el repositorio público desde cero.
7. Se reduce Gold de siete a cinco tablas por enfoque de dirección. Clientes y vendedores se conservan como IDs anónimos en Silver, no como dimensiones obligatorias.

### Evidencia inicial

Se verificó que ambas fuentes usan Hoja1 y encabezados en fila 6; el catálogo tiene Hoja2 auxiliar y 4,225 registros con clave, todos con divisa MN. La preparación, consolidación, anonimización, simulación y conciliación completas aún están pendientes. No se ha ejecutado Docker ni Kafka ni creado el esquema.

## Formato de los siguientes registros

Cada paso se documentará con: objetivo, archivos creados/modificados, explicación de responsabilidades, conceptos técnicos, instrucciones/comandos, cambios de diseño, prueba esencial (comando y resultado observado), errores y solución, commit Git y pendientes. No marcar pruebas como aprobadas hasta observar su resultado. Mantener la bitácora junto al RFC, y no sustituir pruebas reproducibles por explicaciones.

## Registro 01 — Preparación de fuentes y repositorio (6 de diciembre de 2026)

**Estado:** scripts y fixtures ejecutados y verificados en entorno de preparación; pendiente repetir en WSL del estudiante y realizar commit. PostgreSQL/Kafka todavía no se ejecutan.

### Archivos

- `pyproject.toml`, `uv.lock`, `.python-version`: uv gestiona el entorno. Python 3.12 recomendado, 3.13 también admitido. La preparación usa biblioteca estándar; las dependencias de infraestructura y dashboard se agregarán en pasos posteriores.
- `scripts/prepare.py`: extrae valores de Hoja1 de los XLSX (ZIP/XML de OOXML), prepara catálogo maestro y estado de inventario, aplica reglas, genera aliases deterministas y eventos de ventas, simula seis sucursales y segundo corte, escribe CSV/JSONL y manifiesto.
- `scripts/verify_sources.py`: comprueba los archivos ya escritos, sus huellas y las reglas esenciales sin depender de PostgreSQL.
- `data/fixtures`: escenario público completamente sintético. `data/private` y `data/prepared`: escenarios privados ignorados por Git. `docs/data_contracts.md`: contratos de nombres, tipos y fechas para las siguientes etapas.
- `README.md`, `.gitignore`: instrucciones iniciales y exclusiones. Directorios reservados para SQL, código y dashboard.

### Decisiones y resultados medidos

La fuente Excel no se modifica. La hoja auxiliar no se importa. Los conteos siguientes provienen de la ejecución sobre los dos Excel entregados, no de la base de datos futura.

| Control | Resultado |
|---|---:|
| Filas de catálogo leídas | 4,225 |
| Filas de catálogo descartadas por clave repetida | 5 |
| Claves maestras únicas | 4,220 |
| Partidas históricas leídas | 212,414 |
| Conceptos contables explícitamente excluidos | 446 |
| Partidas de clave no catalogada, apartadas | 16 |
| Repeticiones exactas eliminadas | 1,340 |
| Filas con cantidad fraccionaria, apartadas | 105 |
| Filas adicionales consolidadas por folio/SKU | 1,548 |
| Partidas históricas aceptadas | 208,959 |
| Ventas sintéticas de seis sucursales | 9,933 |
| Eventos únicos iniciales, escenario privado | 218,892 |
| Inventario inicial y demo (cada corte) | 29,540 |
| Fixture público: productos / inventario por corte / eventos iniciales | 24 / 168 / 1,348 |
| Demo en ambos modos: mensajes / eventos nuevos | 15 / 14 |

Conciliación de conteos de ventas: 212414 = 446 + 16 + 1340 + 105 + 1548 + 208959. Una fila consolidada no se pierde económicamente: sus cantidades y valores se suman a la partida que comparte folio/SKU y cabecera. La salida privada conserva un registro por incidencia con número de fila fuente y motivo. Los 105 registros fraccionarios se apartan por decisión académica; no se redondea una cantidad vendida manteniendo su importe como si nada hubiera cambiado. Los 32 stocks fraccionarios sí se redondean al entero más próximo (mitades hacia arriba), una aproximación explícita al estado operativo. De 178 fechas de última venta posteriores al corte acordado, 177 se reconstruyen desde F/N aceptadas hasta el corte y una queda desconocida; cinco fechas de última compra posteriores al corte quedan nulas. Dos fechas de última venta restantes son más antiguas que el historial de F/N aceptado: se registran, no se sobrescriben automáticamente. No se puede certificar que la existencia original corresponda realmente al corte: se acepta esa convención académica.

Cuatro partidas reciben costo imputado a partir de referencia de SKU, y seis costos de inventario se estiman con la mediana global positiva del catálogo al no encontrar mediana histórica del SKU. Se marcan en `cost_estimated`; no son costos reales. Dinero se redondea a centavos con Decimal y se deriva ganancia de importe menos costo. La estimación usa el histórico disponible completo, no garantiza ausencia de información posterior; el objetivo es preparación académica, no backtest financiero. Los valores opcionales permanecen desconocidos cuando no hay información. Se conservan fechas de compra/venta antiguas cuando son válidas. Las seis sucursales sintéticas tienen ventas dispersas sobre 18 meses y todos los SKU en inventario; no se intenta replicar distribuciones exactas de ventas ni movimientos de compra. En el segundo corte se simula un cambio de departamento por sucursal, y la venta/devolución neta de dos unidades del SKU de demo; no se reconstruyen movimientos históricos del inventario.

### Conceptos

- Un CSV representa filas con columnas fijas; JSONL permite publicar cada línea como un evento JSON. XML del XLSX conserva los valores de texto (incluyendo claves numéricas representadas como texto) y números seriales de fechas. El lector está diseñado para estos dos exportes, no cualquier libro Excel; usa valores almacenados y no calcula fórmulas.
- UUID5 determinista se deriva de folio anonimizado y SKU: reenvío del mismo evento tiene igual identidad, independientemente de offsets. El alias asignado a una fuente fija es reproducible; regenerar desde una fuente histórica modificada puede cambiar aliases, por lo que se debe congelar la entrega inicial y no tratar este script como CDC de nuevos Excel históricos.
- Manifiesto SHA-256: identifica los bytes de una entrega, permite comprobar que los archivos no cambiaron tras su preparación. No reemplaza el checkpoint futuro en PostgreSQL.
- La biblioteca `decimal` evita errores binarios de flotantes para dinero. La convención de signos se valida, pero `quantity` queda positiva en el contrato; Silver aplicará el signo negativo de DV.
- Dos escenarios separados: el fixture público no contiene datos de la empresa; el preparado privado conserva claves, marcas e importes, aunque aliasen nombres/IDs. No subirlo a GitHub. El registro de depuración no sustituye a los logs de corridas de la plataforma.

### Verificaciones ejecutadas

`uv lock --offline` resolvió el proyecto sin dependencias externas en Python 3.13.5. `python scripts/prepare.py --mode fixture`, `python scripts/verify_sources.py --mode fixture`, `python scripts/prepare.py --mode private --catalog ... --sales ...` y `python scripts/verify_sources.py --mode private` terminaron con PASS. Se comprobaron hashes, llaves, siete sucursales, fotografías completas, fechas, cantidades enteras, signos de importe/costo, ecuación de utilidad y una reentrega idéntica. No se ha ejecutado una carga incremental real de Kafka ni creado Gold; estas pruebas solo certifican las fuentes de entrada.

**Commit sugerido:** `feat: prepare reproducible source datasets and project skeleton` (pendiente de ejecución por el estudiante). Próximo paso: infraestructura Docker y DDL, tomando los contratos de entrada como base.

## Paso 2 — Infraestructura Docker y esquema físico

**Estado:** archivos preparados; verificación de ejecución pendiente en WSL. No se modifica ni se recarga el Paso 1. Docker y red PyPI no están disponibles en el entorno que genera este paquete, por lo que se comprobó estructura estática pero no se ejecutó el DDL ni se obtuvo un lock nuevo. El estudiante debe correr `uv lock` y `uv sync --locked`, levantar servicios y ejecutar ambas verificaciones. Registrar resultados reales cuando se obtengan.

**Decisiones:** PostgreSQL 18 conserva el mismo motor que Spotify; su volumen se monta en `/var/lib/postgresql` (convención de la imagen 18). Kafka 4.0.0 usa KRaft, un broker/controlador y una partición; no hace falta ZooKeeper. `kafka-init` crea el tópico de forma idempotente. Listener interno `kafka:29092` y externo `localhost:19092`: el broker anuncia una dirección alcanzable por cada tipo de cliente. PostgreSQL interno `postgres:5432`, host `127.0.0.1:55432`. Puertos de host distintos del ejercicio Spotify para reducir conflictos. Healthchecks esperan disponibilidad real, no solo que el proceso exista. Volúmenes nombrados preservan datos entre reinicios. Los scripts de bootstrap SQL solo se ejecutan cuando el volumen está vacío, no son migraciones recurrentes.

**Python:** psycopg (adaptador PostgreSQL), confluent-kafka (cliente de producer/consumer), Streamlit (entrega). `uv.lock` se regenera al cambiar dependencias y se versiona. El Dockerfile usa uv dentro de Python 3.12, instala con el lock y excluye originales y derivados privados del contexto mediante `.dockerignore`. Todavía no hay runner ni dashboard en Compose. La configuración `.env` se excluye de Git. Se deja DATA_MODE=fixture por defecto; no mezclar modos sobre los mismos volúmenes.

**Diseño:** 14 tablas, 3 Bronze, 3 Silver, 5 Gold y 3 Control. Bronze conserva identidad de transporte por tópico/partición/offset e identidad de archivo por hash/fila. Silver usa llave de negocio para evitar duplicados. Gold usa dimensiones compartidas; la clave sustituta de producto no cambia cuando se corrige descripción/marca. Las FK protegen integridad; CHECK valida dominios y coherencia financiera; UNIQUE previene doble venta por folio/SKU. La cantidad neta y el valor de inventario son columnas generadas, por lo que no se escriben manualmente. El uso de NUMERIC evita errores de precisión monetaria. Las fechas desconocidas permanecen NULL. El departamento histórico permanece en fotografías. Control contiene progreso, ejecución y rechazos; los logs del pipeline se implementarán después. Ver `docs/warehouse_schema.md` para los nombres exactos y las reglas de carga.

**Pruebas esenciales:** `docker compose config --quiet`, healthchecks de PostgreSQL/Kafka, existencia de 14 tablas con PK y tópico con una partición (`verify_infrastructure.sh`), acceso desde Python con psycopg y confluent-kafka e import de Streamlit (`verify_connections.py`). No constituyen aún las cinco pruebas de calidad de datos exigidas: se desarrollarán con la transformación.

### Paso 2 - Corrección del arranque de Kafka

- Incidencia: el contenedor de Kafka terminaba con exit code 1.
- Corrección: utilizar /var/lib/kafka/data como directorio
  de almacenamiento persistente de Kafka.
- Justificación: la imagen oficial prepara ese directorio
  con permisos de escritura para appuser.
- Se ajustaron los permisos del volumen existente.
- No se modificó PostgreSQL ni se eliminaron volúmenes.


<!-- step3-ingestion -->
## Paso 3 — Generación e ingesta incremental (Bronze)

**Estado de entrada:** el estudiante confirmó ambas verificaciones del Paso 2. La corrección de arranque de Kafka utiliza `/var/lib/kafka/data`; se conserva el Compose local corregido. No se modifica el esquema de 14 tablas, el lock de uv ni los volúmenes.

**Cómo funciona:** `scripts/run_ingestion.py` coordina cinco pasos secuenciales: sucursales, catálogo, inventario, producer y consumer. Usa `ingestion_common.py` para configuración, bloqueo de ejecución, checkpoints y observabilidad. Las fuentes preparadas ya contienen eventos deterministas históricos/sintéticos, por lo que `producer.py` los reproduce en vez de regenerar ventas en cada ejecución. `ingest_files.py` conserva campos CSV como texto en JSONB; los siete nombres fijos se conservan en `control.checkpoints` para que Gold pueda poblar su dimensión sin crear una tabla extra. `consumer.py` conserva cada mensaje Kafka en texto más su tópico, partición, offset, clave, timestamp e identificador si puede extraerlo. Los bytes no UTF-8 o con NUL se codifican como `!BASE64:` para preservar su contenido; los mensajes nulos se marcan `!KAFKA_NULL_VALUE`. Silver deberá rechazarlos como JSON inválido. Los mensajes repetidos se conservan en Bronze y se deduplicarán por identidad de negocio en Silver.

**Incrementalidad:** las entregas CSV se identifican por SHA-256 del manifiesto; se valida el hash al ingresar una entrega nueva y se omiten entregas ya confirmadas sin abrirlas. Se considera inmutable una entrega preparada y su manifiesto. Cada archivo se carga en una sola transacción, incluyendo checkpoint. El productor publica lotes de hasta 5,000 mensajes con confirmación de Kafka (`acks=all` y productor idempotente); registra cantidad de líneas y posición de bytes confirmadas. En caso de interrupción entre confirmación Kafka y checkpoint PostgreSQL, se puede retransmitir parte del lote; no hay una transacción distribuida entre Kafka y PostgreSQL. No se promete exactly-once de transporte. El UUID de negocio estable permitirá deduplicar en Silver. El consumidor asigna explícitamente partición 0, captura el high watermark exclusivo y procesa únicamente el intervalo `[checkpoint, high)`, en transacciones de hasta 2,000 filas. El checkpoint es el siguiente offset, no el último leído; no se usa commit del grupo Kafka como autoridad. Si la retención elimina offsets pendientes o el broker se reinicia con datos perdidos, se detiene en lugar de saltarlos silenciosamente. No debe cambiarse ni borrarse el tópico de forma independiente del almacén.

**Fallos:** el bloqueo advisory impide dos runners simultáneos. Los commits parciales de lotes exitosos permanecen; los lotes fallidos no mueven su checkpoint. El runner detiene dependientes y registra el fallo después del rollback; se permite repetir el mismo comando para recuperar. Conexión inicial a PostgreSQL: hasta tres intentos. Un fallo de disponibilidad total de PostgreSQL puede impedir escribir el registro SQL, en cuyo caso queda la salida local y se revisan filas `running` si las hubiera. No se escriben payloads en el log de actividad. Cada paso informa hora inicial/final, filas leídas, escritas, rechazadas y omitidas, estado y puntos de control. En producer las escrituras son ACK de mensajes; en sucursales son siete registros lógicos almacenados en una fila de metadatos; en consumer son inserciones de transporte confirmadas. Los rechazos por contenido corresponden a Silver (Paso 4); un CSV estructuralmente inválido bloquea la entrega completa. `logs/ingestion.log` se excluye de Git.

**Separación de escenarios:** el primer arranque vincula el almacén a `fixture` o `private` y congela hashes iniciales. No cambiar de modo sobre los mismos volúmenes; usar otro proyecto Compose con puertos distintos y los dos volúmenes independientes. El fixture sigue siendo el valor predeterminado para un clon público. El escenario privado nunca debe publicarse. El lote demo permanece sin publicar hasta la validación del flujo completo, salvo que el estudiante elija otro ambiente descartable para ensayarlo.

**Verificación:** los manifiestos de ambos modos y sus archivos fueron comprobados de nuevo. Pruebas unitarias simuladas verifican reanudación de productor, no-op, rango de offsets, retención y bytes inválidos; no sustituyen pruebas reales de integración. En WSL se verificará la carga inicial y su repetición, mediante `verify_ingestion.py --expect-noop`. En una corrida limpia se esperan 1,348 mensajes y 168 filas de inventario en fixture, o 218,892 mensajes y 29,540 filas en private. El lote demo añade 15 mensajes, 14 eventos únicos y una fotografía completa. La igualdad de Gold se certificará en Paso 4, no aquí. `--allow-retransmissions` solo para una recuperación documentada: admite mensajes de transporte adicionales si no hay identidades faltantes ni payloads conflictivos y se conserva el número esperado de eventos únicos.

**Commit sugerido:** `feat: implement incremental Kafka and file ingestion into bronze`.



<!-- step4-transformation -->
## Paso 4 — Transformación y calidad de datos

### Responsabilidades y diseño

El paso 3 quedó aprobado en WSL. Bronze conserva los mensajes de transporte; Silver representa las operaciones únicas y normalizadas. No se cambia Docker Compose, el contrato de las fuentes, las dependencias o las 14 tablas físicas. Se añaden tres índices sobre `silver.*.source_raw_id`, necesarios para localizar las filas nuevas sin recorrer toda la tabla de hechos. Los índices no agregan entidades.

El runner de transformación captura `max(raw_id)+1` en cada tabla Bronze (límite superior exclusivo) bajo el mismo advisory lock de la ingesta. Cada tabla Silver tiene su checkpoint `transform:silver.<tabla>`; Gold usa checkpoints independientes `transform:gold.<tabla>` y dos para el calendario. `raw_id` es identidad técnica de llegada, no fecha de negocio; las ventas tardías pueden entrar sin perderse. El rango `[lower,upper)` puede tener huecos de secuencia válidos. Una corrida sin novedades no relee filas de Bronze ni reprocesa hechos; las consultas de calidad y huellas sí verifican el almacén completo, por diseño.

Python convierte de forma estricta JSON/CSV a tipos de SQL (UUID, fechas ISO, enteros, `Decimal`, booleanos). Valida campos exactos del contrato v1, moneda MXN, origen, claves contables excluidas, signo y ecuación de ganancias. No vuelve a imputar costos: respeta `cost_estimated` de la preparación. Para evitar un INSERT por fila, lee bloques de 5,000 y usa COPY a una tabla temporal tipada. Esta tabla solo vive en la sesión/transacción. Las reglas de identidad y upsert se ejecutan en archivos SQL versionados, uno por cada tabla de destino. `ANALYZE` de la temporal ayuda al optimizador con los lotes grandes.

### Orden de dependencias

1. `silver.products`: actualización tipo 1 por clave; prevalece la última entrega válida. La identidad natural no cambia.
2. `silver.inventory_snapshots`: grano fecha/sucursal/producto; valida referencias. Un reenvío igual se omite, una fotografía conflictiva o inválida detiene la publicación.
3. `silver.sales_lines`: valida producto y cabecera implícita de folio; la cabecera existente prevalece, o la primera fila válida por raw_id. Se conserva la primera identidad válida por UUID y folio/SKU; un reenvío equivalente se omite y los conflictos se registran. Si identidades contradictorias cruzadas compiten en un mismo lote, se conserva el candidato determinista y se rechazan los demás, sin sobrescritura. No se pretende reparar los datos ambiguos de origen.
4. `gold.dim_branch`: siete sucursales desde metadatos de control.
5. `gold.dim_product`: upsert preservando `product_sk` (SCD1 para atributos descriptivos).
6. `gold.dim_date`: calendario continuo entre el mínimo y máximo observados, se amplía con fechas nuevas por ambos extremos. No se suman fechas de inventario.
7. `gold.fct_sales`: inserta únicamente operaciones nuevas aceptadas. Los importes de DV ya son negativos; `net_quantity` es columna generada.
8. `gold.fct_inventory_snapshot`: inserta fotografías nuevas; `inventory_value` se calcula en PostgreSQL, preservando departamentos históricos.

### Atomicidad, errores y observabilidad

Una sola transacción publica Silver, Gold y checkpoints, tras doce consultas que buscan filas malas. Si una prueba falla, ROLLBACK preserva la versión anterior y los checkpoints. Bronze no se deshace: es el registro de entradas. Para los rechazos recuperables de ventas/productos se conservan sus motivos en `control.rejected_rows` dentro de la transacción que publica el resto. Los rechazos de una fotografía que bloquea la publicación se registran después del rollback con una conexión de auditoría. Un fallo de SQL puede dejar sin persistir rechazos intermedios de otras etapas; se volverán a evaluar en el siguiente intento. No avanzar automáticamente si se requiere corregir un conflicto de snapshot. Las revisiones explícitas de un corte ya publicado y la evolución del universo de productos a través de cortes quedan fuera de esta versión: se bloquean, no se sobrescriben silenciosamente.

La conexión de auditoría autocommit conserva `control.run_log` independiente de la transacción de datos. En fallo registra status failed, cero escrituras confirmadas y escrituras intentadas en el mensaje. Si hay caída abrupta antes de actualizar auditoría puede quedar estado running, que indica corrida no cerrada; el checkpoint confirmado es autoridad. Cada etapa registra leídas, escritas, rechazadas, omitidas, horas y checkpoints. Los conteos del calendario tienen grano distinto (filas fuente vs días), y `quality_tests.rows_read` cuenta pruebas, no filas. `scripts/run.py` comparte UUID de corrida entre ingesta y transformación; cada fase adquiere el mismo bloqueo de sesión, aunque no hay un bloqueo distribuido entre ambas fases. En este prototipo se ejecuta un runner por vez.

### Indicadores y decisiones

Ocho consultas en `sql/metrics/` entregan resultados al futuro dashboard, mediante `scripts/metrics.py`. Ventas y utilidad son sumas; margen y tasa de devolución son cocientes de sumas, con denominador no positivo/cero como N/D. Crecimiento mensual solo si dos meses consecutivos tienen filas y ambos están completos dentro del filtro de fechas (no prueba que cada sucursal tenga cobertura perfecta). Los importes se calculan en MXN según la convención académica aprobada. El filtro de departamento solo se aplica a inventario. El corte de inventario es una fecha exacta: jamás se suman dos cortes. Origen se filtra sobre los hechos, no por el origen del maestro de productos. En faltantes, el filtro de origen se aplica a ventas e inventario; una combinación que no exista puede arrojar cero resultados, no un error. No sumar unidades de SKU heterogéneos como KPI global.

Rotación: ventana calendario de 6 y 18 meses inclusivas; compra o venta reciente protege de la alerta. Se consulta la última venta F/N observada hasta el corte, nunca DV. Si hay una venta observada posterior a la última venta declarada, se señala `recency_discrepancy` y se usa la fecha más reciente como evidencia para evitar una falsa alerta; la fotografía original no se modifica. Si faltan fechas y no existe evidencia de recencia, se clasifica SIN INFORMACION de manera conservadora. No es rotación financiera. Posible faltante: STOCK, existencia 0 y demanda neta positiva de 18 meses. ABC por sucursal, orden descendente y desempate por código, total de valores positivos; el SKU que cruza el límite completa su clase. Marca filtra la presentación tras calcular la clasificación de la sucursal, no redefine el denominador ABC. Si se seleccionan todas las sucursales se muestran siete clasificaciones, no un ABC consolidado.

### Verificación y recuperación

`test_transform_validation.py` prueba sin DB los contratos; se validaron también los archivos completos de ambos escenarios en el entorno de generación. `verify_warehouse.py` ejecuta doce pruebas SQL y ocho consultas, compara conteos con el manifiesto y registra una huella de cada tabla Gold (MD5 de los registros JSON ordenados por su llave; sirve para detectar cambios accidentales, no para seguridad). El segundo run debe leer/escribir cero en etapas de datos y conservar las cinco huellas. `--fail-before-commit` permite forzar un rollback controlado de las transformaciones, sin publicar cambios. No usar el lote demo antes de la certificación final. Las pruebas en PostgreSQL y Kafka se deben ejecutar en WSL; no hay Docker ni servidor PostgreSQL en el entorno de generación.



<!-- step5-dashboard -->
## Paso 5 — Dashboard y ejecución integral

### Capa de servicio
Streamlit consume `scripts/metrics.py`, que lee las ocho consultas SQL versionadas. No consulta Excel, Kafka ni Bronze para calcular indicadores. Gold representa una versión validada del negocio. Cada interacción abre una conexión y una transacción REPEATABLE READ READ ONLY: todos los resultados de esa pantalla comparten una fotografía consistente, aun si el pipeline confirma nuevos datos durante la consulta. No se usa caché de datos para evitar resultados obsoletos; pulsar Actualizar datos ejecuta otra consulta. No hay actualización automática. No se exponen trazas al usuario; los errores se reportan de forma genérica. Este entorno local no implementa autenticación de usuarios ni roles SQL de mínimo privilegio; el modo de solo lectura protege las consultas del dashboard, no sustituye autorización empresarial.

### Presentación
Cuatro páginas: Resumen ejecutivo (Q01-Q02, valor Q04), Ventas y rentabilidad (Q03-Q08), Inventarios (Q04-Q06) y Devoluciones (Q07). Los filtros de sucursal, marca, procedencia y fechas se parametrizan en SQL. Departamento solo afecta inventario; periodo de ventas y fecha de fotografía son independientes. Rotación y demanda usan la ventana propia del indicador. La interfaz agrega medidas aditivas con Decimal para KPIs, y calcula ratios de sumas, no promedios de porcentajes. Pandas, dependencia transitiva de Streamlit, se usa para gráficos y tablas; los números se convierten a float únicamente para presentación. No se suma la existencia entre fotografías ni cantidades de unidades diferentes; no se interpreta un faltante potencial como pedido pendiente. ABC por sucursal se calcula antes del filtro de marca. Se mantienen las reglas de Paso 4 y se señalan costos estimados y procedencia. Los indicadores no son contabilidad fiscal ni medición real de las sucursales sintéticas.

### Compose y reproducibilidad
Se añade `runner`, servicio de una ejecución, y `dashboard`, servicio HTTP. Dependencias: PostgreSQL y Kafka saludables, kafka-init terminado con éxito, runner terminado con éxito y finalmente dashboard. `docker compose up -d --build` reconstruye la imagen de Python con `uv.lock`; la imagen no incluye archivos privados. La corrección del Paso 2 para Kafka (`/var/lib/kafka/data`) queda incorporada. Los puertos del host se vinculan a loopback. Dentro de Docker se usan `postgres:5432` y `kafka:29092`, no localhost. El runner monta `data/prepared` solo lectura para permitir el escenario privado; dashboard no lo monta. El archivo `.env` no se reemplaza. `app_logs` persiste los logs de ejecuciones Docker y es distinto de los logs WSL. El fixture es predeterminado en un clon limpio. No se agrega ninguna tabla ni dependencia directa a pyproject.toml; se utiliza pandas resuelto por Streamlit y el lock existente.

### Certificación
`test_dashboard_helpers.py`: seis pruebas unitarias (sumas, vacíos, razones, agrupación y formatos). `verify_dashboard.py`: AppTest ejecuta cuatro páginas contra el PostgreSQL real, concilia KPIs con SQL y comprueba filtro Hermosillo. `verify_demo.py`: verifica offsets, conteos, retransmisión idéntica y siete cambios de departamento. `certify_fixture.sh` crea un proyecto Docker Compose aislado y usa fixture para demostrar desde cero ingesta-transformación-dashboard, demo incremental y huella Gold invariable. La ejecución de prueba no toca volúmenes principales. Los valores esperados son 1348 a 1362 ventas únicas, 1348 a 1363 mensajes y 168 a 336 inventarios. El escenario privado conserva su demo para la exposición. No se implementa reset automático de datos históricos. Si se desea repetir una demo en vivo debe utilizarse un entorno nuevo y cargar primero el lote inicial.

### Estado de validación
En el entorno de generación se verificaron sintaxis, YAML y pruebas unitarias; ejecución real de Docker, Streamlit AppTest y consultas PostgreSQL pendiente de validación en WSL. No se ha comprobado visualmente el dashboard renderizado en navegador. El diseño se mantiene deliberadamente simple para la entrega académica.

<!-- step6-final-start -->
## Registro 06 — Cierre y defensa

Se preserva la documentación cronológica y las anotaciones locales. `README.md` se reorganiza para que un evaluador arranque desde el repositorio sin recorrer seis paquetes. `collect_evidence.py` verifica hashes, concilia conteos e importes preparados con Gold agrupados por fecha/sucursal/tipo/origen (inventarios por sucursal/origen), ejecuta 12 pruebas y obtiene los ocho indicadores en una transacción de solo lectura. El informe queda en logs/ ignorado por Git.

`certify_clean_clone.sh` clona origin en directorio temporal, usa un proyecto Compose y puertos independientes, verifica el estado inicial, dashboard y conciliación; publica demo solo en fixture, fuerza fallo antes del commit de Silver/Gold y compara huellas y checkpoints de transformación; reintenta, valida 14 ventas nuevas y repite para demostrar idempotencia. La ingesta de Bronze sí permanece tras el rollback: esa es la razón por la que puede recuperarse. No borrar volúmenes privados. Los logs de fallo sobreviven porque la auditoría se realiza con conexión independiente.

Estado del clon: PASS en clon de origin, commit `a93820639d77e6645bba820c44f9eae49d756b0f` (fixture).

La guía de estudio y el guion de exposición explican el sistema sin exigir memorizar código. El paquete no cambia reglas de negocio ni servicios; añade comprobaciones y documentación. La revisión de confidencialidad y autorización de exhibición siguen a cargo del autor.
<!-- step6-final-end -->

## Revisión de presentación — 8 dic 2026

Se conserva el diseño de 14 tablas, 8 consultas SQL, 12 pruebas y el escenario private. El fixture actualizado tiene 72 productos, 504 filas por fotografía, 3,457 eventos iniciales; demo: 15 mensajes, 14 ventas nuevas, 7 cambios de departamento. El nuevo dashboard presenta un resumen más 8 páginas Q01–Q08. El perfil reproducible está en `config/simulation.json`; no regenerar sobre volúmenes fixture anteriores. La configuración del transporte Kafka expone tamaño de lote y linger. Las cifras fixture y número de páginas de secciones históricas anteriores quedan sustituidas por estos valores. Revisar [documentación y demostración](docs/MEJORAS_PRESENTACION.md) y [esquema completo](docs/esquema_postgresql.svg). Resultados de integración de esta revisión pendientes de ejecución en WSL; certificaciones previas corresponden a la versión anterior.

