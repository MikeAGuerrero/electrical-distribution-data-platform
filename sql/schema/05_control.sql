BEGIN;
-- next_position: primer offset pendiente (Kafka), o primer raw_id pendiente (transformaciones).
-- Para archivo completo, position=1 y clave específica del hash; metadata guarda manifiesto.
CREATE TABLE control.checkpoints (
    checkpoint_key text PRIMARY KEY,
    next_position bigint NOT NULL DEFAULT 0 CHECK (next_position >= 0),
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE control.run_log (
    log_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL,
    step text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    rows_read bigint NOT NULL DEFAULT 0 CHECK (rows_read >= 0),
    rows_written bigint NOT NULL DEFAULT 0 CHECK (rows_written >= 0),
    rows_rejected bigint NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
    rows_skipped bigint NOT NULL DEFAULT 0 CHECK (rows_skipped >= 0),
    status text NOT NULL CHECK (status IN ('running','ok','failed')),
    message text,
    checkpoint_before jsonb,
    checkpoint_after jsonb,
    CHECK (finished_at IS NULL OR finished_at >= started_at)
);
CREATE INDEX run_log_run_idx ON control.run_log(run_id, log_id);
CREATE TABLE control.rejected_rows (
    rejection_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id uuid NOT NULL,
    source_table text NOT NULL,
    source_raw_id bigint NOT NULL,
    reason_code text NOT NULL,
    detail text,
    rejected_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (source_table, source_raw_id, reason_code)
);
COMMIT;
