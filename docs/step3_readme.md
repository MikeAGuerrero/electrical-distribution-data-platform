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
