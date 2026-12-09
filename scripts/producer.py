"""Publish immutable JSONL deliveries, checkpointing acknowledged batches."""
import json
import os
from confluent_kafka import Producer
from ingestion_common import TOPIC, broker, checkpoint, save_checkpoint, require_hash


def producer_key(digest):
    return f'producer:{TOPIC}:{digest}'


def publish(conn,path,digest,expected,stats):
    key = producer_key(digest)
    pos, meta = checkpoint(conn,key)
    if pos == expected and meta.get('complete'):
        stats.message = 'delivery already published'
        return
    if pos > expected:
        raise ValueError('Producer checkpoint exceeds delivery size')
    require_hash(path,digest)
    batch_size = int(os.getenv('KAFKA_PUBLISH_BATCH_SIZE','5000'))
    linger_ms = int(os.getenv('KAFKA_LINGER_MS','10'))
    if not 1 <= batch_size <= 50000 or not 0 <= linger_ms <= 1000:
        raise ValueError('Invalid Kafka producer batch size or linger')
    producer = Producer({'bootstrap.servers':broker(), 'enable.idempotence':True,
        'acks':'all','message.timeout.ms':60000,'linger.ms':linger_ms,
        'compression.type':'lz4','client.id':'operations-producer'})
    with path.open('rb') as f:
        f.seek(meta.get('byte_position',0))
        while pos < expected:
            batch = []
            for _ in range(min(batch_size,expected-pos)):
                line = f.readline()
                if not line:
                    raise ValueError('JSONL shorter than manifest')
                payload = line.rstrip(b'\r\n')
                # Prepared data have JSON UUID keys; malformed data can still be ingested.
                try:
                    event = json.loads(payload)
                    event_id = event.get('event_id') if isinstance(event,dict) else None
                except (ValueError,UnicodeError):
                    event_id = None
                batch.append((str(event_id).encode() if event_id else None,payload))
            stats.read += len(batch)
            acked = 0
            failures = []
            def delivered(err,msg):
                nonlocal acked
                if err is not None:
                    failures.append(err.code())
                else:
                    acked += 1
            for msg_key,payload in batch:
                while True:
                    try:
                        producer.produce(TOPIC,key=msg_key,value=payload,on_delivery=delivered)
                        break
                    except BufferError:
                        producer.poll(0.1)
                producer.poll(0)
            remaining = producer.flush(90)
            stats.written += acked  # acknowledgments, not unique business events
            if remaining or failures or acked != len(batch):
                raise RuntimeError('Kafka publish incomplete; retry may retransmit already acknowledged events')
            pos += len(batch)
            if pos == expected and f.read(1):
                raise ValueError('JSONL longer than manifest')
            with conn.transaction():
                save_checkpoint(conn,key,pos,{'file':path.name,'sha256':digest,
                    'byte_position':f.tell(),'complete':pos==expected})
    stats.message = 'messages acknowledged by Kafka'
