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
