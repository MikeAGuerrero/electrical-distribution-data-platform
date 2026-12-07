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
