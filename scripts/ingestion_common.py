"""Shared configuration, checkpoints and durable execution log for Bronze ingestion."""
from __future__ import annotations
import json
import logging
import os
import hashlib
import time
from pathlib import Path
from dataclasses import dataclass
import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
TOPIC = 'sales_events'
PARTITION = 0
KAFKA_CHECKPOINT = f'kafka:{TOPIC}:{PARTITION}'
MODE_KEY = 'warehouse:mode'
BRANCH_KEY = 'file:branches'
LOCK_ID = 38061203


def load_env():
    path = ROOT / '.env'
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.lstrip().startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"\''))


def connect():
    load_env()
    for attempt in range(3):
        try:
            return psycopg.connect(host=os.getenv('POSTGRES_HOST', '127.0.0.1'),
                port=int(os.getenv('POSTGRES_PORT', '55432')),
                user=os.getenv('POSTGRES_USER', 'warehouse_admin'),
                password=os.getenv('POSTGRES_PASSWORD', 'local_dev_change_me'),
                dbname=os.getenv('POSTGRES_DB', 'operations_warehouse'),
                connect_timeout=10, autocommit=True)
        except psycopg.OperationalError:
            if attempt == 2:
                raise
            logging.warning('PostgreSQL connection unavailable; retry %d/2',attempt+1)
            time.sleep(2)


def broker():
    return os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:' + os.getenv('KAFKA_PORT', '19092'))


def mode_config(mode=None):
    load_env()
    mode = mode or os.getenv('DATA_MODE', 'fixture')
    if mode not in ('fixture', 'private'):
        raise ValueError('DATA_MODE must be fixture or private')
    directory = ROOT / 'data' / ('fixtures' if mode == 'fixture' else 'prepared')
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['mode'] != mode:
        raise ValueError('Manifest mode mismatch')
    return mode, directory, manifest


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def require_hash(path, digest):
    if sha256(path) != digest:
        raise ValueError(f'Hash mismatch: {path.name}; rerun source verification')


def checkpoint(conn, key):
    row = conn.execute('SELECT next_position, metadata FROM control.checkpoints WHERE checkpoint_key=%s', (key,)).fetchone()
    return (int(row[0]), row[1]) if row else (0, {})


def save_checkpoint(conn, key, position, metadata):
    conn.execute('''INSERT INTO control.checkpoints(checkpoint_key,next_position,metadata)
        VALUES (%s,%s,%s) ON CONFLICT(checkpoint_key) DO UPDATE SET
        next_position=EXCLUDED.next_position, metadata=EXCLUDED.metadata, updated_at=clock_timestamp()''',
        (key, position, Jsonb(metadata)))


def snapshot(conn, keys):
    return {k: {'next_position': checkpoint(conn, k)[0]} for k in keys}


def lock(conn):
    if not conn.execute('SELECT pg_try_advisory_lock(%s)', (LOCK_ID,)).fetchone()[0]:
        raise RuntimeError('Another ingestion/warehouse process holds the lock')


def bind_mode(conn, mode, manifest, low, high):
    pos, metadata = checkpoint(conn, MODE_KEY)
    if pos:
        if metadata.get('mode') != mode:
            raise RuntimeError('Warehouse already belongs to another mode. Use isolated PostgreSQL AND Kafka volumes.')
        if metadata.get('initial_hashes') != {k: manifest['sha256'][k] for k in ('products.csv','branches.csv','inventory_initial.csv','sales_initial.jsonl')}:
            raise RuntimeError('Initial delivery changed; do not regenerate historical identities in this warehouse')
        return
    if high != 0 or low != 0:
        raise RuntimeError('Unbound warehouse but Kafka is not empty. Use an isolated fresh topic/broker.')
    if any(conn.execute(f'SELECT EXISTS (SELECT 1 FROM {t})').fetchone()[0] for t in ('bronze.catalog_raw','bronze.inventory_raw','bronze.sales_events_raw')):
        raise RuntimeError('Unbound warehouse already has Bronze rows')
    with conn.transaction():
        save_checkpoint(conn, MODE_KEY, 1, {'mode': mode, 'initial_hashes': {k: manifest['sha256'][k] for k in ('products.csv','branches.csv','inventory_initial.csv','sales_initial.jsonl')}})


def setup_logging():
    directory = ROOT / 'logs'
    directory.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s',
        handlers=[logging.StreamHandler(), logging.FileHandler(directory / 'ingestion.log', encoding='utf-8')])


@dataclass
class Stats:
    read: int = 0
    written: int = 0
    rejected: int = 0
    skipped: int = 0
    message: str = ''


def run_step(conn, run_id, name, keys, action):
    before = snapshot(conn, keys)
    log_id = conn.execute('''INSERT INTO control.run_log(run_id,step,status,checkpoint_before)
        VALUES (%s,%s,'running',%s) RETURNING log_id''', (run_id,name,Jsonb(before))).fetchone()[0]
    stats = Stats()
    try:
        action(stats)
    except Exception as exc:
        # Do not log payloads or database error details that might contain private data.
        message = f'{type(exc).__name__}: step failed; inspect local cause'
        logging.error('run=%s step=%s failed (%s)', run_id, name, type(exc).__name__)
        try:
            finish(conn, log_id, 'failed', stats, message, keys)
        except Exception:
            # Reconnect only to record the failed run; never advance data checkpoints here.
            try:
                with connect() as audit_conn:
                    finish(audit_conn, log_id, 'failed', stats, message, keys)
            except Exception:
                logging.error('Unable to finalize DB run_log; inspect running row and file log')
        raise
    finish(conn, log_id, 'ok', stats, stats.message, keys)
    logging.info('run=%s step=%s read=%d written=%d rejected=%d skipped=%d %s',run_id,name,stats.read,stats.written,stats.rejected,stats.skipped,stats.message)
    return stats


def finish(conn, log_id, status, stats, message, keys):
    conn.execute('''UPDATE control.run_log SET finished_at=clock_timestamp(),rows_read=%s,
        rows_written=%s,rows_rejected=%s,rows_skipped=%s,status=%s,message=%s,checkpoint_after=%s
        WHERE log_id=%s''',(stats.read,stats.written,stats.rejected,stats.skipped,status,message,Jsonb(snapshot(conn,keys)),log_id))
