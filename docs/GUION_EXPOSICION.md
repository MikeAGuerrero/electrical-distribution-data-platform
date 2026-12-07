# Guion de exposición | máximo 30 minutos

Basado en Proyecto_Final_Criterios.pdf, pp. 1–2: 10 min ejecutivos, 10 min recorrido RFC (sin código), 5 min demostración y 5 min preguntas. No presentar cifras sintéticas como hechos empresariales. Usar resultados de `logs/evidencia_private_initial.md` si se cuenta con autorización para exhibirlos; de otro modo, fixture y explicación explícita de la limitación respecto al requisito de datos reales.

## 0–10 min: audiencia de negocio

| Tiempo | Diapositiva / recurso | Mensaje a comunicar |
|---|---|---|
| 0:00–1:00 | 1. Título y problema | «Los datos comerciales e inventarios por sucursal están dispersos; un Director de Operaciones necesita una lectura integrada y consistente.» |
| 1:00–2:00 | 2. Decisiones | Comparar rentabilidad, detectar capital inmovilizado, priorizar artículos y entender devoluciones; no prometer pronósticos ni compras óptimas. |
| 2:00–3:00 | 3. Alcance y fuentes | Dos Excel preparados, siete sucursales, solo Hermosillo histórico; otras seis sintéticas; dos cortes. Mostrar la procedencia, sin nombres de clientes. |
| 3:00–5:00 | 4. Resumen ejecutivo (dashboard) | Filtrar Hermosillo e histórica preparada. Leer ventas, utilidad, margen y tendencia; interpretar meses completos. |
| 5:00–6:30 | 5. Ventas y rentabilidad (dashboard) | Mostrar marcas/productos y ABC. Identificar contribución; alto volumen no implica alto margen. |
| 6:30–8:30 | 6. Inventarios (dashboard) | Valor a un corte, baja/nula rotación y posibles faltantes. Explicar protección compras recientes e información desconocida. |
| 8:30–10:00 | 7. Devoluciones y decisiones | Importe, tasa monetaria y efecto en utilidad. Cerrar con tres decisiones hipotéticas sustentadas en los datos: revisar capital inmovilizado, estudiar STOCK sin existencia, revisar productos/marcas con devoluciones o margen desfavorable. |

## 10–20 min: recorrido por RFC, sin mostrar código

| Tiempo | Diapositiva / sección | Mensaje |
|---|---|---|
| 10:00–12:00 | 8. Overview | Diagrama CSV → Bronze, JSONL → Kafka → Bronze → Silver → Gold → Streamlit; Control transversal. Docker reproduce infraestructura y uv fija dependencias. |
| 12:00–13:30 | 9. Goals | Relacionar los siete objetivos del RFC con preparación, Kafka, PostgreSQL, checkpoints, dashboard, calidad/logs y Compose. |
| 13:30–15:30 | 10. Detailed Design: grano | Ventas: folio/SKU (un evento único); inventario: SKU/sucursal/fecha. Dimensiones producto, sucursal, fecha. Departamento local queda en fotografía, no se sobrescribe. Producto global mantiene clave estable y actualización tipo 1. |
| 15:30–17:30 | 11. Incrementalidad y fallos | Offset siguiente, raw_id siguiente, hash de entrega, transacción Silver/Gold, rollback y auditoría duradera. Retransmisión Kafka no es nueva venta; no es exactly-once distribuido. |
| 17:30–18:30 | 12. Cambios al RFC | Imputaciones y limpieza; ruta Kafka corregida; sucursales en control; índices; protección de rotación; runner one-shot y fixture aislado. No mostrar código. |
| 18:30–20:00 | 13. Metrics | Mostrar metas y valores obtenidos del RFC y evidencias: 12 pruebas, 8 consultas, 14 ventas nuevas de 15 mensajes, 7 cambios de departamento, huella igual, clon y recuperación si se certificaron. |

## 20–25 min: demo en vivo

Antes de exponer: entorno privado inicial intacto, Docker listo, terminal en raíz, navegador abierto, fuentes y manifiesto disponibles. No ensayar el lote demo privado. Usar una terminal con fuente grande; tener evidencia del ensayo fixture como respaldo, no como sustituto de una ejecución real. Si no se autoriza exhibir datos privados, preparar un fixture NUEVO en volúmenes independientes para la demo.

- 20:00–20:30: mostrar conteo inicial y corte en dashboard. Mostrar que el almacén no está en estado demo.
- 20:30–22:00: ejecutar `uv run --locked python scripts/run.py --batch demo`; después `uv run --locked python scripts/verify_demo.py`.
- 22:00–23:00: `uv run --locked python scripts/verify_warehouse.py --batch demo --save-fingerprint` (12 tests, 8 consultas, huellas).
- 23:00–24:15: repetir `uv run --locked python scripts/run.py --batch demo` y `uv run --locked python scripts/verify_warehouse.py --batch demo --expect-noop --compare-fingerprint`.
- 24:15–25:00: mostrar logs de ambas corridas (comando abajo), pulsar Actualizar datos y seleccionar nuevo corte/fecha final. Si la máquina es lenta, priorizar terminal y logs sobre volver a navegar por todas las páginas.

```bash
docker compose exec -T postgres psql -U warehouse_admin -d operations_warehouse -c "WITH last_runs AS (SELECT run_id FROM control.run_log GROUP BY run_id ORDER BY max(log_id) DESC LIMIT 2) SELECT l.run_id,l.step,l.started_at,l.finished_at,l.rows_read,l.rows_written,l.rows_rejected,l.rows_skipped,l.status FROM control.run_log l JOIN last_runs USING(run_id) ORDER BY l.log_id;"
```

Esperados private: Bronze 218892 → 218907; Gold 218892 → 218906; inventario 29540 → 59080. Segunda corrida: mismos conteos, huellas iguales y cero lecturas/escrituras incrementales; las pruebas de calidad sí se ejecutan. El ensayo fixture usa 1348 → 1363 mensajes, 1348 → 1362 ventas, 168 → 336 inventarios.

## 25–30 min: preguntas

Consultar `GUIA_ESTUDIO.md`. Evitar afirmar datos reales de seis sucursales, recuperación automática infinita, exactamente una entrega, stock en tiempo real o calificación garantizada. Si un indicador no permite responder una pregunta, explicar por qué y qué fuente adicional se necesitaría.

## Diseño visual de diapositivas

13 diapositivas máximo sugerido; formato 16:9, fondo claro, azul petróleo, gris y verde discreto. Una idea por diapositiva, títulos de 30–36 pt, cuerpo de 20–24 pt, diagramas con flechas, KPIs grandes. Preferir capturas del dashboard propio autorizadas o mostrarlo en vivo; no usar cifras de ejemplo como resultados. Usar un gráfico mensual (Q01), uno de contribución ABC (Q08) y otro de capital por rotación (Q05); no llenar láminas de tablas. En la mitad técnica usar diagramas, no capturas de código. Los resultados numéricos exactos se extraen de la evidencia local antes de exponer.
