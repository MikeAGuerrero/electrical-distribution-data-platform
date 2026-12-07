"""Finite microbatch from Kafka into Bronze; PostgreSQL is the offset authority."""
import base64
import json
import time
from datetime import datetime,timezone
from confluent_kafka import Consumer, TopicPartition, KafkaError
from ingestion_common import TOPIC, PARTITION, KAFKA_CHECKPOINT, broker, checkpoint, save_checkpoint


def make_consumer():
    return Consumer({'bootstrap.servers':broker(),'group.id':'operations-bronze',
        'enable.auto.commit':False,'enable.auto.offset.store':False,
        'auto.offset.reset':'error','enable.partition.eof':True})


def watermarks(consumer):
    metadata = consumer.list_topics(TOPIC,timeout=15)
    topic = metadata.topics.get(TOPIC)
    if topic is None or topic.error or set(topic.partitions) != {PARTITION}:
        raise RuntimeError('Expected one-partition sales_events topic')
    return consumer.get_watermark_offsets(TopicPartition(TOPIC,PARTITION),timeout=15,cached=False)


def safe_text(value):
    if value is None:
        return None
    try:
        text = value.decode('utf-8')
        if '\x00' in text:
            raise ValueError('NUL in text')
        return text
    except (ValueError,UnicodeError):
        # Preserve bytes losslessly inside an invalid-JSON marker (Silver must reject).
        return '!BASE64:' + base64.b64encode(value).decode('ascii')


def message_row(msg):
    text = safe_text(msg.value())
    if text is None:
        text = '!KAFKA_NULL_VALUE'
    event_id = None
    try:
        event = json.loads(text)
        candidate = event.get('event_id') if isinstance(event,dict) else None
        if isinstance(candidate,str) and '\x00' not in candidate:
            candidate.encode('utf-8')
            event_id = candidate
    except (ValueError,UnicodeError):
        pass
    _, ms = msg.timestamp()
    ts = datetime.fromtimestamp(ms/1000,timezone.utc) if ms is not None and ms >= 0 else None
    return (msg.topic(),msg.partition(),msg.offset(),safe_text(msg.key()),event_id,text,ts)


def store_batch(conn, rows, next_offset, stats):
    with conn.transaction():
        with conn.cursor() as cur:
            cur.executemany('''INSERT INTO bronze.sales_events_raw
                (topic,kafka_partition,kafka_offset,message_key,event_id,payload,kafka_timestamp)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT(topic,kafka_partition,kafka_offset) DO NOTHING''',rows)
            written = cur.rowcount
        save_checkpoint(conn,KAFKA_CHECKPOINT,next_offset,{'topic':TOPIC,'partition':PARTITION})
    stats.written += written
    stats.skipped += len(rows)-written


def consume(conn,consumer,stats):
    low, high = watermarks(consumer)
    pos,_ = checkpoint(conn,KAFKA_CHECKPOINT)
    if not low <= pos <= high:
        raise RuntimeError('Kafka checkpoint outside retained offset range; stop and investigate')
    stats.message = f'offset range [{pos},{high})'
    if pos == high:
        return
    consumer.assign([TopicPartition(TOPIC,PARTITION,pos)])
    batch = []
    last_progress = time.monotonic()
    while pos < high:
        msg = consumer.poll(1.0)
        if msg is None or (msg.error() and msg.error().code()==KafkaError._PARTITION_EOF):
            if time.monotonic()-last_progress > 60:
                raise TimeoutError('Kafka did not deliver expected offsets')
            continue
        if msg.error():
            raise RuntimeError(f'Kafka poll failed ({msg.error().code()})')
        if msg.offset() != pos or msg.partition()!=PARTITION or msg.topic()!=TOPIC:
            raise RuntimeError('Unexpected offset gap; do not skip data')
        batch.append(message_row(msg))
        stats.read += 1
        pos += 1
        last_progress = time.monotonic()
        if len(batch)>=2000 or pos==high:
            store_batch(conn,batch,pos,stats)
            batch.clear()
    # No Kafka group commit is needed: DB offset commits atomically with Bronze.
