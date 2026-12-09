# RFC — Plataforma de inteligencia operacional para una distribuidora de material eléctrico

**Estado:** implementación académica funcional; certificación final ejecutada.
**Fecha:** 6 de diciembre de 2026.  
**Autor:** Miguel Ángel Guerrero Espinoza. Maestría en Ciencia de Datos, Ingeniería de Datos.  
**Nombre sugerido del repositorio:** `electrical-distribution-data-platform`.

## 1. Encabezado y referencias (Links)

- Repositorio Git/GitHub: https://github.com/MikeAGuerrero/electrical-distribution-data-platform.
- Este RFC integra la propuesta conceptual de la Tarea 5 y el diseño solicitado en la Tarea 6. No se prepararán entregas independientes ni un plan de cuatro semanas.
- `Proyecto_Final_Criterios.pdf` (1 de diciembre de 2026), pp. 1–2: rúbrica vinculante para la entrega; flujo completo, tres esquemas, incrementalidad, idempotencia, transformaciones versionadas, pruebas, manejo de errores y registro de corridas.
- `Tarea_5_Propuesta_Proyecto_Final.pdf`, pp. 1–2: problema, usuario, fuentes, preguntas y viabilidad.
- `Tarea_6_RFC_Proyecto_Final.pdf`, pp. 1–4: diez secciones, trazabilidad de preguntas a campos, modelo, alternativas, decisiones y métricas.
- `Clase_2026-11-10_Hechos_y_Dimensiones.pdf`, pp. 14–25: granularidad, medidas aditivas y semiaditivas, modelo dimensional; historial de dimensiones.
- `Clase_2026-11-17_RFC.pdf`, pp. 2–7: justificar qué construir y por qué, alternativas y no objetivos.
- `Clase_2026-11-19_Plataforma_de_Datos.pdf`, pp. 5–12, 32–47: arquitectura medallón, orden de dependencias, calidad, reanudación, registro de corridas y orquestación simple.
- `Tarea_3_Implementacion_BD_Spotify.pdf` y `Tarea_4_Reproducciones_Kafka.pdf`: referencia para PostgreSQL, Docker Compose, restricciones, eventos, identificación y reentrega de mensajes.
- Fuentes privadas de trabajo: `CATALOGO HERMOSILLO pruebas.xlsx` y `REPORTE VENTAS HERMOSILLO pruebas.xlsx`. No se publicarán los originales; documentar y verificar el proceso de preparación antes de distribuir datos derivados.

## 2. Objetivo (Objective)

Construir una plataforma de datos académica, reproducible y extensible que integre un catálogo maestro global, fotografías de inventario por sucursal y eventos de operaciones comerciales de siete sucursales simuladas, para que un Director de Operaciones hipotético pueda evaluar ventas, rentabilidad, devoluciones, concentración ABC e inventario de baja y nula rotación mediante un dashboard interactivo. El proyecto utiliza reglas de un negocio idealizado, no pretende describir fielmente el ERP actual ni desplegarse en la empresa.

## 3. Objetivos específicos (Goals)

1. Preparar un catálogo global único por clave, separado del estado operativo por sucursal; cargar Hermosillo como referencia y simular las otras seis sucursales.
2. Reproducir operaciones históricas a través de Kafka y agregar eventos sintéticos deterministas, con identidad estable y duplicados controlados.
3. Construir el almacén PostgreSQL con esquemas `bronze`, `silver`, `gold`, dos hechos y tres dimensiones de negocio en Gold.
4. Procesar nuevas entregas por punto de control y evitar duplicaciones al repetir una corrida o reenviar un evento.
5. Entregar un dashboard Streamlit con las preguntas de negocio de §7.2, filtros por sucursal y periodo, corte de inventario y separación de procedencia.
6. Implementar al menos cinco consultas de calidad que devuelvan cero filas cuando los datos sean correctos; registrar rechazos, conteos, tiempos y estado por etapa.
7. Permitir que otro usuario clone el repositorio, configure variables de entorno, levante el sistema con Docker Compose y reproduzca una demostración usando dependencias bloqueadas con uv.

## 4. No objetivos (Non-Goals)

No se implementará ERP, OLTP físico, CDC de una base real, compras, pedidos pendientes, backorders, inventario en tiempo real derivado de ventas, transferencias, cobranza, contabilidad fiscal, predicción de demanda, optimización de compras, evaluación individual de vendedores/clientes, despliegue en la nube ni operación empresarial. Tampoco se prometerá una rotación financiera histórica exacta sin fotografías históricas suficientes. El análisis de ventas no constituye medición de utilidad neta. No se exige SCD tipo 2 de producto global: el departamento es un atributo operativo por sucursal y se historiza en fotografías.

## 5. Contexto (Background)

### 5.1 Problema

El Director de Operaciones hipotético requiere comparar sucursales, conocer el desempeño comercial, identificar materiales que aportan ventas/utilidad, detectar capital inmovilizado y observar devoluciones. La separación entre datos de producto, movimientos comerciales y estado de inventario permite contestar estas preguntas de manera consistente. La solución es un prototipo de referencia para proyectos futuros, con reglas artificiales justificadas y datos de origen preparados para fines académicos.

### 5.2 Referencias y decisiones

Se parte de las preguntas y del grano (clase Hechos y Dimensiones); no se agrega antes de conservar la partida. Se mantiene Bronze para trazabilidad, Silver para conformación y Gold para consumo (clase Plataforma de Datos). Se eligen pocas tablas dimensionales y una orquestación Python explícita para minimizar servicios y complejidad. Se reutilizan los patrones de Docker/PostgreSQL y Kafka de las tareas de Spotify, pero no su obligación particular de guardar únicamente conteos en OLTP.

### 5.3 Estado actual

Hay dos Excel de trabajo. Ambos tienen encabezados en la fila 6 de Hoja1. El catálogo tiene 4,225 filas con clave antes de depuración, y la divisa observada es MN. Hoja2 es auxiliar y se excluye de la fuente efectiva. El reporte contiene operaciones de Hermosillo, almacén 7, con periodo declarado del 12 de abril de 2025 al 12 de octubre de 2026. La fotografía de inventario tiene corte del 12 de octubre de 2026. Los conteos finales, conciliaciones y distribución de anomalías se recalcularán en la preparación de datos: no se consideran certificados los perfiles preliminares. No existe aún una implementación ni resultados de pruebas.

## 6. Panorama general (Overview)

```mermaid
flowchart LR
  A[Catálogo maestro y fotografías] --> B[Ingesta batch]
  H[Histórico anonimizado] --> P[Producer Python]
  S[Simulación determinista] --> P
  P --> K[Kafka: sales_events]
  K --> C[Consumer / loader]
  B --> R[PostgreSQL Bronze]
  C --> R
  R --> L[Silver: conformación y calidad]
  L --> G[Gold: dimensiones y hechos]
  G --> D[Streamlit: dirección de operaciones]
  M[Control de cargas y registro] -.-> B
  M -.-> C
  M -.-> L
  M -.-> G
```

El producer representa la fuente transaccional, no una base OLTP. El histórico se reproduce de manera controlada y con identificadores deterministas, sin inventar historia de otras sucursales. Un lote inicial y un lote de demostración permiten comprobar incrementalidad. El catálogo y las existencias se reciben en archivos completos, independientemente de Kafka. El almacén conserva estado y procedencia. Streamlit consume Gold y muestra el último estado publicado con éxito. Se emplearán Docker Compose, PostgreSQL, Kafka, Python, SQL, uv y Git; los detalles de versiones se fijarán en la implementación.

## 7. Diseño detallado (Detailed Design)

### 7.1 Fuentes

| Fuente lógica | Formato y origen | Frecuencia / volumen |
|---|---|---|
| Catálogo global de productos | Excel inicial preparado; CSV de intercambio con clave, descripción, marca, modelo, unidad, proveedor | Carga inicial y nuevos snapshots cuando se simulen cambios; hasta aproximadamente 4,220 claves antes de exclusiones definitivas. |
| Inventario por sucursal | Estado operativo del Excel inicial para Hermosillo; fotografías sintéticas para sucursales 1–6 | Una fotografía completa por sucursal y fecha de corte. Si cada sucursal tiene todas las claves, el primer lote tendrá alrededor de 29,540 filas; comprobar tras preparación. |
| Ventas históricas | Excel preparado y convertido en eventos JSON por el producer | Carga inicial, en lotes controlados; volumen real definitivo tras preparación. |
| Eventos nuevos | JSON Kafka generado con semilla y fechas de simulación fijas | Bajo demanda para el proyecto; lote de demo pequeño, determinista, con facturas, notas, devoluciones y reentregas. |

Sucursales: 1 JUAREZ, 2 CASTELLON, 3 NUEVO LEON, 4 ISLAS AGRARIAS, 5 PEÑASCO, 6 OBREGON, 7 HERMOSILLO. No se inferirán correspondencias con almacenes reales distintos de este modelo académico. Cada producto tiene proveedor único. `CLAVE` es global y textual; no convertirla a número ni eliminar ceros iniciales. Se preserva la fuente privada sin modificaciones. Los derivados pueden ser CSV/JSONL, con manifiestos de carga y fecha de corte.

**Contrato de venta (ejemplo sintético):**

```json
{"schema_version":1,"event_id":"F-DEMO-0001:SKU001","document_number":"F-DEMO-0001","document_type":"F","branch_id":1,"product_code":"SKU001","customer_id":"C0001","seller_id":"V001","payment_type":"CONTADO","sale_date":"2026-10-13","quantity":10,"sales_amount_mxn":"1500.00","total_cost_mxn":"1000.00","gross_profit_mxn":"500.00","data_origin":"synthetic","cost_estimated":false}
```

Un evento = una partida única por documento y producto. El identificador se forma con una codificación inequívoca del par folio global + clave (o UUID determinista equivalente). Reentrega conserva el identificador y payload; no generar un UUID aleatorio por envío. La fecha comercial es distinta de la llegada a Kafka. Como los datos solo tienen fecha, no inventar hora histórica. Las cantidades del contrato son positivas; los importes de devoluciones ya son negativos. Las simulaciones respetarán folios globales distintos de los históricos. Clave Kafka preferida: folio o event_id; no confundir offset con identificador de negocio.

**Contrato de fotografía (ejemplo sintético):**

```text
snapshot_date,branch_id,product_code,stock_quantity,last_purchase_date,last_sale_date,last_unit_cost_mxn,currency,department,data_origin
2026-10-12,1,SKU001,50,2026-09-01,2026-10-10,100.00,MXN,STOCK,synthetic
```

Una fotografía representa el estado a cierre de fecha; todas sus filas deben pertenecer a la misma sucursal/corte lógico. Registrar `snapshot_id`, archivo/hash, número de filas y política de completitud; si se corrige un corte existente, tratarlo como revisión explícita y no como adición de unidades. La ausencia de un SKU no implica automáticamente existencia cero. El generador no simulará compras individuales: generará estados coherentes y fechas, no una contabilidad de movimientos. Mantener las fotografías para consultas históricas. No modificar existencias por cada evento de venta.

### 7.2 Preguntas del Director y trazabilidad

| ID | Pregunta | Tablas / campos / resultado esperado |
|---|---|---|
| Q1 | ¿Cuánto vende cada sucursal y cómo evoluciona? | `fct_sales.net_sales_amount`, `dim_branch`, `dim_date`; tabla mensual por sucursal, venta neta y variación contra periodo comparable. |
| Q2 | ¿Qué sucursales tienen mayor utilidad y margen? | `fct_sales.gross_profit`, `net_sales_amount`; suma de utilidad y cociente de sumas por sucursal y periodo. |
| Q3 | ¿Qué artículos y marcas concentran ventas y utilidad? | `fct_sales` + `dim_product.product_code`, `brand`; ranking y contribución porcentual. |
| Q4 | ¿Cuánto capital tenemos en inventario y qué departamentos lo concentran? | `fct_inventory_snapshot.stock_quantity`, `last_unit_cost`, `department` + sucursal/producto; valor al corte por sucursal, marca o departamento. |
| Q5 | ¿Qué materiales con existencia tienen baja o nula rotación? | `fct_inventory_snapshot.last_sale_date`, `last_purchase_date`, `stock_quantity`, `inventory_value`; clasificación al corte y capital inmovilizado. |
| Q6 | ¿Qué artículos STOCK con demanda histórica no tienen existencia? | Agregar `fct_sales` por sucursal/SKU y unir con fotografía elegida; existencia cero y demanda positiva en ventana definida; alerta de posible faltante. |
| Q7 | ¿Qué impacto tienen las devoluciones en ventas y utilidad? | `fct_sales.document_type`, importes y utilidad; importe absoluto DV, tasa de devolución y contribución a utilidad. |
| Q8 | ¿Qué artículos son A, B y C según su contribución a las ventas? | Agregación de `fct_sales.net_sales_amount` por sucursal/SKU en ventana elegida; valor, participación, acumulado, clase. |

Ejemplos ilustrativos (no resultados medidos): Q1: HERMOSILLO / 2026-09 / $100,000; Q2: $20,000 de utilidad / 20%; Q3: SKU001 / MARCA_01 / $30,000; Q4: sucursal 1 / STOCK / $5,000; Q5: SKU002 / NR / $1,000; Q6: SKU003 / existencia 0 / demanda histórica 10; Q7: $2,000 DV / $100,000 ventas brutas / 2%; Q8: SKU001 / participación 60% / A. Los filtros deben identificar datos históricos preparados, sintéticos y escenarios mixtos. Comparaciones de siete sucursales son escenarios simulados, no resultados reales de la empresa.

### 7.3 Modelo de datos

**Cinco tablas Gold de negocio** (decisión de alcance: se omiten dimensiones de clientes/vendedores; se conservan aliases/IDs en Silver y, opcionalmente, en hechos como trazabilidad sin KPI individual).

| Tabla | Grano / llave | Atributos y medidas |
|---|---|---|
| `gold.dim_product` | Un producto; PK `product_sk`, UNIQUE `product_code` | `description`, `brand`, `model`, `unit`, `supplier` (proveedor único); origen de maestro. |
| `gold.dim_branch` | Una sucursal; PK `branch_id` | `branch_name`. |
| `gold.dim_date` | Un día; PK `date_key` (YYYYMMDD), fecha única | Día, mes, trimestre, año, semana ISO y año ISO. |
| `gold.fct_sales` | Una partida por folio + SKU; PK `event_id`, UNIQUE `(document_number,product_sk)` | FK producto, sucursal, fecha; tipo de documento, forma de pago, folio, cantidad original y neta, importe neto, costo total con signo, ganancia, procedencia, costo estimado, referencia de origen. |
| `gold.fct_inventory_snapshot` | Un SKU por sucursal y corte; PK compuesta `(product_sk,branch_id,date_key)` | FK producto, sucursal, fecha; existencia, último costo unitario, divisa, departamento, última venta, última compra, valor de inventario, procedencia. |

```mermaid
erDiagram
  DIM_PRODUCT ||--o{ FCT_SALES : describes
  DIM_BRANCH ||--o{ FCT_SALES : registers
  DIM_DATE ||--o{ FCT_SALES : occurs_on
  DIM_PRODUCT ||--o{ FCT_INVENTORY_SNAPSHOT : describes
  DIM_BRANCH ||--o{ FCT_INVENTORY_SNAPSHOT : holds
  DIM_DATE ||--o{ FCT_INVENTORY_SNAPSHOT : captured_on
```

Dimensiones de producto, sucursal y fecha compartidas. Los folios son dimensiones degeneradas; los tipos documentales y de pago son atributos de dominio pequeño. No crear dimensiones separadas de marca/proveedor/unidad ni una tabla por indicador. Usar vistas/consultas SQL versionadas para KPIs. No unir hechos directamente a grano de partida; primero agregar ventas a sucursal/producto y seleccionar la fotografía correspondiente.

**Historia:** descripción, marca, modelo, unidad y proveedor: Tipo 1 para correcciones, conservando la clave interna estable. Si un cambio futuro exige historia comercial de marca/proveedor se evaluará SCD2; no se reconstruye historia inexistente. Sucursal: atributos Tipo 1; fecha inmutable. Departamento y último costo: se conservan en cada snapshot por sucursal, no en la dimensión global; se puede observar el cambio entre cortes, no su instante exacto. Las fotografías anteriores permanecen intactas. El estado actual se selecciona por fecha; para comparación global se requiere corte común completo o mostrar la fecha de cada sucursal. Una venta no modifica una fotografía ya publicada.

**Inventario mínimo tentativo de tablas:**

| Esquema | Tablas |
|---|---|
| `bronze` | `catalog_raw`, `inventory_raw`, `sales_events_raw` (payload y metadatos de origen). |
| `silver` | `products`, `inventory_snapshots`, `sales_lines` (conformadas). |
| `gold` | Las cinco tablas anteriores. |
| `control` | `checkpoints`, `run_log`, `rejected_rows` (metadatos, manifiestos/puntos de control y rechazos). |

14 tablas físicas propuestas (11 de datos y 3 de control), no una cifra obligatoria. El diseño podrá ajustarse si se justifica y se documenta. Se mantiene un SQL versionado por tabla de transformación; vistas analíticas separadas. La dimensión de sucursales parte de un catálogo fijo de siete filas versionado; `dim_date` se genera para el rango requerido. No requiere repetir estos datos fijos en Bronze.

### 7.4 Reglas de negocio y de calidad de fuente

**Preparación previa a la carga**

- No modificar los dos originales. Extraer solo Hoja1; Hoja2 se elimina del derivado. Retener un informe de cantidad de filas leídas, excluidas, consolidadas, imputadas y aceptadas. Bronze representa lo que efectivamente se entregó a la plataforma, incluyendo datos de prueba defectuosos; no afirmar que reproduce el ERP original.
- Catálogo: normalizar espacios y tipos, deduplicar por clave conservando fila con mayor completitud de campos relevantes (desempate determinista por fechas disponibles y fila original). No sumar existencias de duplicados. Registrar la decisión y sus diferencias. Nulos opcionales permanecen nulos o se muestran como «sin información»; no inventar atributos de identidad.
- Excluir movimientos contables `NC`, `ANTICIPO`, `APLANTICIPO`, `SERVAP` y otros conceptos no inventariables identificados explícitamente; claves restantes no reconocidas se investigan o apartan, no se descartan silenciosamente. Mantener lista de exclusión versionada y razón; no cargar esos conceptos a los KPIs de materiales.
- Facturas y notas son independientes; devoluciones restan; no se modelan cancelaciones. El folio es global. Validar que cabecera implícita (sucursal, fecha, tipo, cliente/vendedor y pago cuando aplica) sea consistente en el mismo folio. Artículo no debe repetirse en un documento del modelo ideal. Deduplicar filas históricas idénticas bajo el supuesto académico; si hay líneas distintas del mismo folio y SKU con cabecera consistente, consolidar sus cantidades e importes para conservar totales; discrepancias irreconciliables se registran/rechazan. No perder partidas por eliminar todas las repetidas por clave. Los reenvíos en Kafka son copias exactas del evento preparado, nunca dos operaciones distintas con el mismo identificador. Payload conflictivo con identidad existente = rechazo o fallo, no sobrescritura silenciosa.
- Todos los importes de ventas y costos del proyecto son MXN. Confirmado en catálogo inicial: 4,225 filas con `MN`; estandarizar a `MXN`. Para futuras divisas no MXN, rechazar o implementar conversión con fuente y fecha de tipo de cambio explícitas; no sumar divisas heterogéneas.
- `SUBTOTAL` se usa como importe académico de venta tal como llega, con convención solicitada de considerarlo después de IVA. No sumar IVA de nuevo ni declarar que se verificó su composición fiscal; la ganancia es diferencia académica, no un indicador contable fiscal certificado.
- Cantidades enteras por unidad. F/N: signo positivo; DV: multiplicar cantidad original positiva por -1. Conservar importes y costos con signos recibidos si son válidos; nunca invertir dos veces las devoluciones. Ganancia puede tener cualquier signo. Usar `NUMERIC` para dinero, no flotantes.
- Costo histórico positivo por unidad; costo total con signo según documento. Si unitario falta/vale cero pero costo total válido, reconstruir `abs(total_cost)/quantity`. Si total es cero y la ganancia es fiable, usar `sales_amount - gross_profit` cuando produce costo válido. Cantidad y subtotal solos solo dan precio unitario de venta, no costo. Si no es recuperable, estimar con mediana de costos unitarios históricos positivos del mismo SKU/sucursal y fecha cercana sin usar información posterior si es posible; respaldo de SKU global y último costo de snapshot identificado como aproximación, si se decide usarlo. Si no hay referencia válida, apartar la fila de publicación hasta resolver; contabilizarla. Marcar método, `cost_estimated`, y recalcular ganancia en datos corregidos. Si costo y utilidad no cuadran, conservar costo histórico válido y registrar/recalcular ganancia según convención; discrepancias graves se revisan. Tolerancia propuesta de 0.01 MXN para importes normalizados; ajustar explícitamente si el redondeo de origen lo exige.
- Identificadores de clientes/vendedores: únicos a escala empresa; aliases deterministas `C000001`, `V001`, no nombres reales. Un vendedor puede operar en distintas sucursales; no inferir sucursal desde su ID. IDs faltantes quedan desconocidos. Anonimizar proveedor, nombres y folios cuando sea necesario. Conservar referencias privadas fuera de Git. Si no existe autorización para publicar cifras/catálogo derivados, publicar solo fixture sintético reproducible y mantener datos preparados en entorno privado; identificar en la exposición los datos de origen autorizado, preparados y simulados.

**Indicadores**

- Ventas brutas: suma de F y N. Ventas netas: suma de F, N y DV con importes firmados. Costo neto: suma de costos firmados. Ganancia: ventas netas menos costo neto. Margen: 100 × suma de ganancias / suma de ventas netas; no promediar márgenes por fila y mostrar N/D si denominador no positivo. Unidades netas por SKU = F+N−DV; no sumar cantidades de unidades incompatibles como si fueran equivalentes.
- Tasa de devolución monetaria = 100 × abs(suma importes DV) / suma importes F/N del mismo periodo; no atribuir a una factura específica sin vínculo. Tasa no definida con denominador cero.
- Valor de inventario = existencia × último costo unitario MXN. Existencia y valor son semiaditivos en el tiempo; nunca sumar fotografías de varios días. Mostrar valoración desconocida si faltan costos válidos; no tratarla como cero. El costo de una fotografía no sustituye normalmente el costo de una venta histórica.
- Rotación comercial al corte: considerar todas las categorías operativas, pero clasificar inventario con existencia positiva. Nula si no hay venta F/N ni compra dentro de los 18 meses anteriores al corte; baja si no hay venta ni compra dentro de 6 meses, sin cumplir nula. Las ventanas son de meses calendario, incluyendo ambos extremos. Una compra reciente impide la categoría correspondiente; si se desconoce historia de venta/compra y no hay cobertura suficiente, etiquetar «sin información» en vez de inferir NR. Las devoluciones no reinician la última venta. `last_sale_date` de fotografía es base de recencia; contrastar con F/N hasta ese corte y registrar diferencias, sin sobreescribir una fotografía de forma silenciosa. Diferenciar inventario sin existencia y materiales recién incorporados/exentos; la regla de compra reciente por cada umbral es una propuesta académica revisable. No llamar a este indicador rotación financiera.
- ABC por sucursal (y consolidado opcional), para todos los departamentos: sumar venta neta por SKU dentro del periodo seleccionado, ordenar de mayor a menor, desempate por clave, dividir por total de ventas netas positivas de SKUs elegibles. Clasificar A si acumulado ANTERIOR <80%, B si anterior ≥80% y <95%, C si anterior ≥95%. Así el SKU que cruza el umbral queda en la clase que está completando. Los SKU con ventas netas cero o negativas se etiquetan «sin venta neta positiva» y quedan fuera del denominador. ABC no mide recencia; puede coexistir con baja/NR. No confundir 80% de valor con 80% de artículos. La opción por defecto utiliza ventana de 18 meses al corte.
- Posible faltante: STOCK en la fotografía, existencia cero, demanda neta positiva por SKU/sucursal en los últimos 18 meses. No afirmar demanda perdida, ruptura histórica, ni recomendación de compra sin más fuentes.

### 7.5 Ingesta, transformación, entrega y fallos

1. **Preparación:** script determinista fuera del flujo recurrente genera fuentes preparadas, reporte de depuración y fixtures. Un seed fijo gobierna la simulación; inventario y ventas de otras sucursales coherentes por fecha, sin pretender reconstruir todos los movimientos. Fechas de demo fijas posteriores a 2026-10-12; evitar comparar periodos parciales o presentar la simulación como fecha actual.
2. **Batch de catálogo/inventario:** detectar entregas nuevas mediante manifiesto/hash y clave lógica de fotografía. Persistir Bronze con identidad de archivo/registro y registrar avance solo después de confirmar la transacción. Un archivo completo nuevo es una nueva entrega, aunque incluya filas sin cambios. Repetir el mismo archivo no agrega filas. Si un corte se corrige, registrar revisión explícita y reemplazar el corte completo solo tras validación; no duplicar hechos.
3. **Kafka:** producer publica el lote histórico y los nuevos eventos a `sales_events`. Consumer/loader lee por partición desde checkpoint persistente y limita cada corrida a un rango de offsets capturado al inicio. Bronze guarda payload y metadatos `topic`, `partition`, `offset`, fecha de ingesta, identificador de evento si se puede extraer. PK/UNIQUE de transporte `(topic,partition,offset)`; dos offsets con mismo evento permanecen visibles en Bronze. Commit del checkpoint de PostgreSQL junto con Bronze; no avanzar offset antes de persistir. Si se usa commit de Kafka, hacerlo después del commit en DB; PostgreSQL será la referencia para retomar. Los mensajes malformados se conservan como texto/payload crudo y pasan a rechazos con razón.
4. **Silver:** procesar nuevos registros de Bronze por IDs/offsets con marca de progreso independiente; hacer upsert de productos por código y snapshots por llave lógica; deduplicar eventos por `event_id`, validar contrato y aplicar signos/reglas. Identidad repetida con mismo contenido no crea ventas; conflicto se aparta. Guardar los rechazos y sus motivos; registrar IDs de eventos/cortes cambiados para Gold. No usar solo fecha de venta como cursor: una operación tardía puede tener fecha anterior.
5. **Gold:** cargar primero sucursales, calendario y productos; luego hechos usando claves estables y solo eventos/cortes nuevos o afectados. Las dimensiones pequeñas admiten actualización idempotente sin regenerar llaves. Los hechos se insertan/upsert por llave natural estable; correcciones/reconstrucciones de cortes se procesan en transacción. No usar `TRUNCATE` de dimensiones referenciadas en cada corrida. Publicar Gold y checkpoint de transformación solo si pasan pruebas críticas en la misma transacción; si falla, rollback y reanudar desde el progreso confirmado de la etapa anterior.
6. **Entrega:** Streamlit consulta Gold con filtros de fecha/sucursal/marca/departamento (departamento solo para inventario, salvo unión temporal explícita), y origen; páginas Resumen, Rentabilidad y ABC, Inventario y rotación, Devoluciones. Mostrar corte/periodo, fuente real preparada o sintética, costos estimados, último run exitoso y advertencia de rechazos. Un filtro de fechas de ventas no debe sumar inventario de varios cortes. El dashboard no escribe en Gold.

**Orquestación:** un `run.py` con orden de dependencias explícito, ejecución manual reproducible y opción de cron/intervalo simple si queda tiempo. No añadir Airflow/dbt como requisitos iniciales. Docker Compose debe levantar PostgreSQL, Kafka, aplicación/runner y Streamlit, con healthchecks, volúmenes persistentes y arranque automatizado de carga inicial; una instrucción de demo adicional publica el lote nuevo y ejecuta la carga. Bloquear ejecuciones concurrentes del pipeline (por ejemplo, advisory lock). Los puntos de control de ingesta y transformación son independientes. No se afirma que todo el flujo sea una sola transacción distribuida.

**Política de fallos:** reintentar errores transitorios de conexión con límite; si falla una etapa, detener dependientes, registrar detalle y no mover el checkpoint pendiente. Errores de fila recuperables van a `control.rejected_rows`, con origen y motivo; no se pierden del crudo. Errores graves de integridad/cuadre de Gold bloquean publicación y mantienen último estado correcto. Evitar exponer payloads sensibles en logs públicos. Permitir reprocesar con identidad estable y procedimiento explícito de recuperación.

### 7.6 Estructura propuesta del repositorio

```text
electrical-distribution-data-platform/
├── README.md                 # instalación, ejecución, demo y resultados
├── RFC.md                     # decisiones y cambios del diseño
├── BITACORA.md                # aprendizaje, decisiones, pruebas y errores
├── docker-compose.yml         # infraestructura, volúmenes y servicios
├── Dockerfile                 # imagen Python con dependencias bloqueadas
├── pyproject.toml             # proyecto y dependencias
├── uv.lock                    # versiones reproducibles (generado con uv)
├── .env.example               # configuración sin secretos
├── .gitignore                 # originales, credenciales y artefactos privados
├── data/
│   ├── fixtures/              # datos sintéticos publicables
│   └── prepared/              # datos derivados autorizados, fuera de Git por defecto
├── scripts/                   # preparación, generación y demostración
├── src/                       # producer, ingesta, orquestación y logging
├── sql/
│   ├── schema/                # DDL de capas y control
│   ├── transforms/            # un SQL por tabla Silver/Gold, en orden de dependencia
│   ├── metrics/               # consultas o vistas de indicadores
│   └── tests/                 # una consulta por prueba de calidad
├── dashboard/                 # aplicación Streamlit y consultas
└── docs/                     # diagramas, contratos y evidencias de demo
```

### 7.7 Observabilidad

`control.run_log` registra `run_id`, paso, inicio, fin, duración, filas leídas, escritas, rechazadas, duplicadas/omitidas, estado, mensaje de error y rango de checkpoint cuando aplique. Los archivos de log reflejan los mismos datos. Diferenciar lecturas de mensajes de operaciones únicas y escrituras de filas nuevas de actualizaciones; definir cuadre por etapa (leídas = aceptadas + duplicadas + rechazadas cuando aplique). El registro no debe desaparecer si falla una transacción de datos: registrar el fallo después de rollback mediante transacción independiente. La segunda corrida legítimamente agrega logs, pero deja Gold inalterado.

## 8. Alternativas de implementación (Proposals)

| Decisión | A: seleccionada | B: alternativa | Justificación |
|---|---|---|---|
| Procesamiento | Consumer Kafka + microbatch, SQL y Python con checkpoints en DB | Consumer continuo y transformaciones streaming | A facilita ejecución controlada, reproducibilidad y demo; B menor latencia pero más coordinación. Dirección no exige latencia de segundos. |
| Transformación/orquestación | SQL por tabla y `run.py` con orden explícito | dbt y Airflow/Dagster | A reutiliza conocimientos y reduce servicios; B facilita linaje y planificación de múltiples flujos, pero añade esfuerzo. |
| Entrega | Streamlit | API REST y frontend separado | A ofrece UI analítica en un solo servicio Python; B beneficia integraciones, pero requiere consumidor adicional. |
| Almacenamiento | PostgreSQL, tres esquemas y control | Almacén separado con formatos columnares/servicios externos | A cumple la rúbrica y escala al volumen académico; B puede ser útil en grandes volúmenes, no se necesita aquí. |

Dos propuestas integrales: A usa Kafka, PostgreSQL, microbatch Python/SQL y Streamlit; B usa las mismas fuentes, grano y preguntas, con procesamiento continuo, dbt/orquestador y API+frontend. A es la decisión para la entrega; sus desventajas son dependencia del runner propio y menor sofisticación operacional. Añadir una métrica en A implica una consulta y visualización; una nueva tabla implica SQL, orden y pruebas. En B habría que configurar modelos, tareas y contratos de API. La comparación no obliga a implementar ambas.

## 9. Consideraciones (Considerations)

- Reproducibilidad: versiones fijadas, `uv.lock` real, Docker Compose, `.env.example`, seed estable, identificadores estables, fixtures pequeños y documentación. Ningún secreto o dato empresarial sensible en Git. La demo debe funcionar con fixture público aun si los datos privados no se incluyen.
- Límites: el histórico observado solo cubre Hermosillo; las demás sucursales son simuladas. Fotografías no reconstruyen inventario entre cortes; recencia fuera de la ventana necesita evidencia previa. Costo imputado y convención IVA son aproximaciones académicas. La publicación pública de datos requiere revisión de confidencialidad, aun después de anonimizar nombres.
- Decisiones propuestas sin nueva entrevista: cinco tablas Gold; política de consolidación de partidas; imputación de costos; ventanas de compra recientes de 6/18 meses; desempates ABC y SKU que cruza umbral; control de revisiones de snapshots. No son reglas actuales de la empresa; se pueden ajustar y registrar antes de codificar o cuando surjan pruebas.
- Riesgos: identificadores ambiguos y datos faltantes, cambios de dimensiones sin historia previa, duplicados de Kafka, fechas tardías, snapshots incompletos, divergencia de métricas por signos, arranque de servicios y tiempo de entrega. Prioridad: circuito completo, pruebas y demo antes de refinamiento visual.
- Metodología compacta por pasos (sin plan de cuatro semanas): (1) preparar fuentes y repo; (2) infraestructura y esquema; (3) producer e ingesta incremental; (4) Silver/Gold, consultas, pruebas y observabilidad; (5) dashboard y certificación integral; (6) cerrar README/RFC/bitácora y evidencia. Agrupar archivos relacionados y ejecutar solo controles esenciales por paso; no saltar las pruebas obligatorias finales. Las explicaciones extensas se registran en `BITACORA.md` para estudio posterior.

## 10. Criterios de éxito (Metrics)

| Criterio | Cómo comprobar | Meta | Obtenido |
|---|---|---|---|
| Flujo reproducible | Clon limpio, configuración y `docker compose up --build` | Dashboard funcional con fixtures | PASS en clon de origin, commit `a93820639d77e6645bba820c44f9eae49d756b0f` (fixture). |
| Capas | Inspección de esquemas y datos | bronze/silver/gold independientes | PASS en WSL según confirmación del autor: 3 esquemas de datos y 1 de control, 14 tablas. |
| Incrementalidad | Carga inicial, publicar lote nuevo, ejecutar nuevamente | Lee solo rango nuevo; checkpoint avanza | PASS en WSL, ensayo fixture: 15 mensajes nuevos; 14 ventas únicas. |
| Idempotencia | Reejecutar sin nuevos datos; comparar conteos y huellas Gold ordenadas por llave; reenviar evento con nuevo offset | Gold igual; reenvío sin nueva venta | PASS en WSL: segunda corrida sin nuevos registros; huellas Gold iguales. |
| Calidad | SQL que busca filas malas | ≥5 pruebas, 0 filas malas publicadas | PASS en WSL: 12 pruebas SQL; 0 filas malas en estado certificado. |
| Conciliación | Comparar totales de fuentes preparadas contra Gold por fecha/tipo/sucursal | Diferencia cero tras reglas/rounding documentado | PASS en fixture por fecha/sucursal/tipo/procedencia y en evidencia inicial local. |
| Historia | Cargar segundo snapshot con cambio de departamento | Ambos estados consultables; corte previo intacto | PASS en ensayo fixture: dos cortes, 7 cambios de departamento conservados. |
| Recuperación | Forzar un fallo controlado antes de commit | No avanza checkpoint de etapa fallida, Gold previo válido, recuperación sin duplicados | PASS en clon fixture: fallo antes de commit, Gold y checkpoints intactos, recuperación posterior. |
| Observabilidad | Revisar registro de dos corridas y falla | Cada paso con tiempos, leídas/escritas/rechazadas y estado | PASS en WSL: log de etapas de ingesta y transformación, tiempos y conteos. |
| Preguntas de negocio | Mostrar cada Q1–Q8 con datos preparados/sintéticos etiquetados | 8/8 respondidas | PASS en WSL: 8 consultas y 4 páginas AppTest. La interpretación ejecutiva se prepara con evidencia local. |

Pruebas SQL propuestas: 1) duplicados por event_id o folio/SKU; 2) FK huérfanas; 3) signo de cantidad/importe/costo incompatible; 4) identidad `net_sales_amount - total_cost = gross_profit` dentro de tolerancia; 5) duplicados de snapshot por grano; 6) existencia negativa o costo no válido publicado; 7) códigos/documentos excluidos; 8) fechas de última compra/venta posteriores al corte; 9) conciliación de registros de carga; 10) identidad de procedencia y cortes completos. Incluir caso de cambio de sucursal de vendedor en Silver si resulta útil, sin ampliar dimensiones.

**Exposición según rúbrica:** 10 min ejecutivos (problema, decisiones y dashboard), 10 min recorrido de RFC (diagrama, objetivos, grano/historia, fallos e idempotencia, métricas), 5 min demo (lote nuevo y repetición sin cambio en Gold con logs), 5 min preguntas. Registrar los cambios entre este diseño inicial y el implementado y su motivo; no declarar resultados antes de comprobarlos.

## Anexo de cambios — Paso 1 (6 de diciembre de 2026)

Diseño aprobado por el autor; se incorporan decisiones de implementación tras perfilar las fuentes. Véase Registro 01 de BITACORA.md para evidencia detallada.

- Las dos entradas quedan materializadas como CSV de maestro/inventario y JSONL de eventos, con manifiesto de hashes. El fixture público es independiente, 100 % sintético; el escenario privado se genera localmente y nunca se versiona.
- Se usa un folio anonimizado de la fuente histórica y UUID5 determinista para cada combinación folio/SKU. Cabeceras compatibles son requisito para consolidar. Se apartan las cantidades vendidas no enteras; las existencias no enteras se redondean. Fechas de última compra posteriores al corte se dejan desconocidas; las de última venta posteriores se reconstruyen del histórico aceptado si existe evidencia. Estas son correcciones académicas, no una reconstrucción certificada del estado de la empresa.
- Se añade `cost_estimated` al contrato de inventario y se registra el método de imputación en el informe privado de preparación. Se permite como último recurso la mediana positiva global del catálogo para costos de inventario, marcada como estimación. Se usa la mediana histórica completa por SKU para costo de ventas faltante, con posible información posterior; no es un modelo de predicción. El reporte registra incidencias sin publicar datos privados.
- Resultados de preparación verificados: escenario privado 4,220 productos, 29,540 filas de inventario por corte y 218,892 eventos iniciales únicos (208,959 históricos preparados + 9,933 sintéticos); fixture público 24 productos, 168 filas de inventario por corte y 1,348 eventos iniciales. Demo: 15 mensajes con 14 eventos nuevos y una retransmisión idéntica, más una segunda fotografía completa. Los criterios del §10 que dependen del almacén siguen pendientes.

## Actualización de implementación — Paso 2

Se conserva el modelo de 14 tablas aprobado. Se fijan PostgreSQL 18 y Apache Kafka 4.0.0 (KRaft, broker único, tópico `sales_events` con una partición). Docker Compose contiene postgres, kafka y kafka-init; el runner y el dashboard se agregan en pasos posteriores. PostgreSQL y Kafka tienen volúmenes persistentes y healthchecks; puertos de host 55432 y 19092, ambos solo localhost. Se agregan psycopg[binary], confluent-kafka y streamlit a pyproject.toml; `uv.lock` se debe actualizar en WSL por falta de acceso a PyPI en el entorno de generación. Dockerfile preparado para instalación bloqueada. Versiones de imágenes etiquetadas, no fijadas por digest. El detalle físico vive en `docs/warehouse_schema.md` y `sql/schema/`. `net_quantity` e `inventory_value` se calculan mediante columnas generadas. No hay cambio en las preguntas de negocio. Pruebas de infraestructura pendientes de ejecución en WSL, sin afirmar que ya se levantaron los servicios.

Referencias técnicas: imagen oficial PostgreSQL (https://hub.docker.com/_/postgres), ejemplos oficiales Kafka (https://github.com/apache/kafka/tree/4.0.0/docker/examples). 


<!-- step3-ingestion -->
## Actualización de implementación — Paso 3

- Se confirma la infraestructura del Paso 2 en WSL, incluida la corrección de ruta persistente Kafka `/var/lib/kafka/data`. Se conserva el Compose local y el esquema físico.
- Ingesta por microbatch controlado: `scripts/run_ingestion.py` ejecuta cinco etapas. Los archivos inmutables tienen checkpoint por SHA-256; el catálogo fijo de sucursales se registra en metadatos de `control.checkpoints`, sin ampliar las 14 tablas. El producer publica lotes JSONL pre-generados y confirma progreso de bytes/líneas después de ACK. Kafka usa la partición 0; el consumidor toma el high watermark exclusivo y confirma el offset siguiente en la misma transacción que Bronze. Se preservan retransmisiones en Bronze y la identidad de evento para Silver. No se garantiza exactly-once entre dos sistemas independientes.
- Cada etapa usa transacciones, logs y checkpoints; los errores bloquean dependientes. Se conserva el último lote confirmado. La conexión inicial a PostgreSQL reintenta hasta tres veces; la recuperación de etapas es mediante repetir el runner. No avanzar automáticamente ante pérdida de offsets. Se utiliza bloqueo advisory para no permitir ejecuciones concurrentes.
- El modo de datos queda vinculado al almacén; el modo público predeterminado es fixture. Private requiere entorno aislado de cualquier fixture, nunca se mezcla ni se publica. No se modifica una entrega inicial congelada. La demostración añade una nueva fotografía y 15 mensajes (14 identidades únicas), y se reserva para verificar el flujo completo.
- Criterios de éxito de este paso: conteos de Bronze iguales al manifiesto en una corrida limpia; siguiente offset igual al total de mensajes de transporte; segundo arranque sin datos nuevos produce cero filas leídas/escritas en cada etapa y no modifica Bronze. El cumplimiento en WSL queda pendiente hasta ejecutar las pruebas; no equivale todavía a idempotencia de Gold.



<!-- step4-transformation -->
## Actualización de implementación — Paso 4

- Paso 3 certificado por el usuario en WSL. Se mantienen los 14 objetos físicos y la configuración de Kafka corregida. Tres índices adicionales en Silver optimizan las lecturas por `source_raw_id`.
- `scripts/run.py` coordina ingesta y transformación con un UUID compartido. Las ocho transformaciones viven en `sql/transforms/`, con orden explícito. Silver valida el contrato v1 y usa COPY en temporal; deduplica por evento y folio/SKU. Gold conserva llaves sustitutas y fotografías. No-op no relee datos de entrada ni cambia hechos; pruebas y certificación sí consultan Gold.
- La publicación de Silver y Gold, incluidos sus checkpoints, es atómica en PostgreSQL y pasa doce pruebas SQL críticas. La auditoría se conserva en conexión independiente. Rechazos recuperables se registran; fotografías incompletas/conflictivas detienen el proceso. Las revisiones de cortes históricos y la evolución del universo de SKU no están automatizadas: se mantienen fuera de alcance de esta versión, sin modificar los cortes previos. Una falla puede reintentarse después de corregir su causa; no se avanza el checkpoint de transformación si hubo rollback. `--fail-before-commit` es una opción de prueba.
- Ocho consultas de negocio implementadas bajo `sql/metrics/`; las discrepancias de recencia se exponen sin alterar la foto, usando evidencia de venta F/N más reciente para evitar falsos NR. ABC por sucursal usa todos los SKU elegibles aun cuando el usuario filtre marca en el resultado. El crecimiento mensual evita meses parciales del filtro. Reglas detalladas en la bitácora.
- Criterios esperados: Gold inicial private = 4,220 productos, 7 sucursales, 218,892 ventas, 29,540 filas de inventario; fixture = 24 productos, 7 sucursales, 1,348 ventas, 168 filas de inventario. Demo aumenta 14 ventas únicas y una fotografía completa; un mensaje duplicado queda en Bronze y se omite en Silver. Doce pruebas con cero filas malas y ocho consultas ejecutables. Segunda corrida sin novedades conserva las cinco huellas y registra cero entradas/escrituras en pasos de datos. Ejecución de integración y evidencia final pendientes de WSL. Dashboard y arranque automático mediante Compose se implementarán en Paso 5.



<!-- step5-dashboard -->
## Actualización de implementación — Paso 5

**Overview / Detailed Design:** se materializa Serving con cuatro páginas Streamlit, filtros parametrizados y consultas de `sql/metrics/`. El dashboard usa transacciones de solo lectura y consistencia repeatable read; no modifica el almacén. Se agregan los servicios Compose `runner` (one-shot) y `dashboard`; la primera carga se ejecuta automáticamente después de PostgreSQL saludable y creación de tópico Kafka. El dashboard se inicia después de publicación de Gold exitosa. El puerto HTTP predeterminado es 8501 local. Se conserva la corrección de ruta Kafka `/var/lib/kafka/data`. No hay nuevas tablas ni cambios de grano. Se reutiliza el lock de dependencias y el Dockerfile del Paso 2.

**Considerations:** el contexto de imagen excluye fuentes y logs privados; solo el runner monta datos preparados, y solo los consume si DATA_MODE=private. El dashboard consulta hechos y dimensiones, y control para observabilidad. El modo fixture permite reconstrucción pública; se ensaya con proyecto y volúmenes separados. No se suman snapshots; departamento afecta exclusivamente inventario. La actualización se solicita manualmente. La plataforma es local y académica: autenticación de usuarios, permisos de mínimo privilegio, publicación remota y escalamiento permanecen no-goals.

**Metrics:** cuatro páginas sin excepciones, reconciliación de KPIs y filtro de sucursal, doce pruebas SQL sin filas malas, ocho consultas ejecutables, y demo con incremento exacto de 14 hechos de ventas por 15 mensajes de transporte y siete cambios de departamento conservados. Tras repetir la demo, cero lecturas/escrituras incrementales y huella Gold idéntica. El escenario fixture debe pasar de 1348 a 1362 ventas únicas y 168 a 336 inventarios; el privado debe pasar de 218892 a 218906 y 29540 a 59080, respectivamente. Certificación real pendiente de ejecutar en WSL; no se presenta como resultado medido todavía.

<!-- step6-final-start -->
## Cierre de implementación — Paso 6

Este apartado y la columna Obtenido de §10 describen el estado final y prevalecen sobre las anotaciones de planificación de §§5–7 y anexos cronológicos que dicen «pendiente». Los Pasos 1–5 fueron ejecutados y aprobados por el autor en WSL. Las cifras de preparación son conteos de manifiesto; las pruebas de ejecución fueron confirmadas por el autor, no observadas directamente en el entorno de generación de documentos.

**Arquitectura realizada:** cinco servicios Compose (postgres, kafka, kafka-init, runner, dashboard); PostgreSQL 18, Kafka 4.0.0 KRaft, Python/uv; 14 tablas (3 Bronze, 3 Silver, 5 Gold, 3 Control); ocho transformaciones, doce pruebas SQL, ocho consultas y cuatro páginas Streamlit. El directorio de Kafka definitivo es `/var/lib/kafka/data`. El código Python operativo está en `scripts/` (no `src/` como se contempló inicialmente). El catálogo fijo de sucursales se registra en metadatos de control. La publicación de Silver/Gold es atómica, el dashboard usa Gold y consulta control para estado. No se requiere OLTP, cloud ni nuevas dimensiones.

**Trazabilidad de cambios:** Paso 1: limpieza y costo estimado, folio/SKU, fixtures deterministas y fotos completas. Paso 2: tipos, restricciones, puertos, corrección de ruta Kafka. Paso 3: checkpoints de archivos, productor, consumidor y vínculo de modo; entrega al menos una vez con deduplicación. Paso 4: índices, rollback, reglas ABC y recencia. Paso 5: cuatro páginas, runner automático, fixture aislado. Paso 6: conciliación exacta de fuentes preparadas contra Gold, ensayo controlado de rollback, clon remoto independiente y documentación ejecutiva. Ver BITACORA.md y anexos anteriores para motivos y limitaciones.

**Resultados técnicos:** escenario privado inicial 4,220 productos, 7 sucursales, 218,892 ventas y 29,540 filas de inventario (conteos de manifiesto y verificaciones aprobadas). Fixture inicial 24 productos, 1,348 ventas y 168 inventarios. Ensayo fixture: 1,363 mensajes Bronze, 1,362 ventas Gold y 336 inventarios; al repetir, Gold permanece igual. Demo privada reservada: valores previstos 218,907 mensajes, 218,906 ventas y 59,080 inventarios. No se declara ejecutada la demo privada antes de la exposición.

**Certificación desde remoto:** PASS en clon de origin, commit `a93820639d77e6645bba820c44f9eae49d756b0f` (fixture).

**Conciliación:** PASS en fixture por fecha/sucursal/tipo/procedencia y en evidencia inicial local.

Los resultados monetarios se extraen de `logs/evidencia_<modo>_initial.md`, no se versionan cuando son privados. Las seis sucursales sintéticas no representan desempeño comercial real; Hermosillo histórico preparado tampoco es un informe contable oficial. La exposición debe identificar procedencia y autorización de uso. No hay garantía de exactly-once entre sistemas, alta disponibilidad ni reconstrucción histórica fuera de las fotografías. La fecha de corte de simulación no es la fecha de ejecución.

<!-- step6-final-end -->

## Revisión de presentación — 8 dic 2026

Se conserva el diseño de 14 tablas, 8 consultas SQL, 12 pruebas y el escenario private. El fixture actualizado tiene 72 productos, 504 filas por fotografía, 3,457 eventos iniciales; demo: 15 mensajes, 14 ventas nuevas, 7 cambios de departamento. El nuevo dashboard presenta un resumen más 8 páginas Q01–Q08. El perfil reproducible está en `config/simulation.json`; no regenerar sobre volúmenes fixture anteriores. La configuración del transporte Kafka expone tamaño de lote y linger. Las cifras fixture y número de páginas de secciones históricas anteriores quedan sustituidas por estos valores. Revisar [documentación y demostración](docs/MEJORAS_PRESENTACION.md) y [esquema completo](docs/esquema_postgresql.svg). Resultados de integración de esta revisión pendientes de ejecución en WSL; certificaciones previas corresponden a la versión anterior.

