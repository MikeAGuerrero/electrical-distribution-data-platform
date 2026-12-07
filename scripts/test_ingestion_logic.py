"""Offline unit checks with mocked Kafka/DB; no service or data mutation."""
import json
import unittest
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, MagicMock
from ingestion_common import Stats, sha256
from ingest_files import read_csv,CATALOG_FIELDS,INVENTORY_FIELDS
import producer
import consumer

class FakeProducer:
    sent = []
    def __init__(self,config): self.callbacks=[]
    def produce(self,topic,key,value,on_delivery):
        self.sent.append((topic,key,value)); self.callbacks.append(on_delivery)
    def poll(self,seconds): pass
    def flush(self,seconds):
        for cb in self.callbacks: cb(None,None)
        self.callbacks.clear(); return 0

class TestLogic(unittest.TestCase):
    def test_producer_resume_and_noop(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/'events.jsonl'
            lines=[json.dumps({'event_id':str(i)}).encode()+b'\n' for i in range(7)]
            p.write_bytes(b''.join(lines)); digest=sha256(p)
            state={producer.producer_key(digest):(3,{'byte_position':len(b''.join(lines[:3]))})}
            conn=MagicMock();conn.transaction.side_effect=lambda:nullcontext()
            FakeProducer.sent=[]
            def save(c,k,pos,meta): state[k]=(pos,meta)
            with patch.object(producer,'Producer',FakeProducer),patch.object(producer,'checkpoint',lambda c,k:state.get(k,(0,{}))),patch.object(producer,'save_checkpoint',save):
                s=Stats(); producer.publish(conn,p,digest,7,s)
                self.assertEqual((s.read,s.written),(4,4))
                self.assertEqual([x[2] for x in FakeProducer.sent],[l.rstrip(b'\n') for l in lines[3:]])
                self.assertTrue(state[producer.producer_key(digest)][1]['complete'])
                s=Stats();producer.publish(conn,p,digest,7,s)
                self.assertEqual((s.read,s.written),(0,0))
    def test_consumer_bounds(self):
        c=MagicMock(); db=MagicMock(); messages=[]
        for i in range(5,8):
            m=MagicMock();m.error.return_value=None;m.offset.return_value=i;m.topic.return_value='sales_events';m.partition.return_value=0
            m.value.return_value=b'{"event_id":"a"}';m.key.return_value=b'a';m.timestamp.return_value=(0,0);messages.append(m)
        c.poll.side_effect=messages
        committed=[]
        def store(conn,rows,pos,s): committed.append((list(rows),pos));s.written+=len(rows)
        with patch.object(consumer,'watermarks',return_value=(0,8)),patch.object(consumer,'checkpoint',return_value=(5,{})),patch.object(consumer,'store_batch',store):
            s=Stats();consumer.consume(db,c,s)
            self.assertEqual((s.read,s.written),(3,3));self.assertEqual(committed[0][1],8)
            self.assertEqual([r[2] for r in committed[0][0]],[5,6,7])
        with patch.object(consumer,'watermarks',return_value=(0,8)),patch.object(consumer,'checkpoint',return_value=(8,{})):
            s=Stats();consumer.consume(db,c,s);self.assertEqual(s.read,0)
        with patch.object(consumer,'watermarks',return_value=(9,10)),patch.object(consumer,'checkpoint',return_value=(8,{})):
            with self.assertRaises(RuntimeError): consumer.consume(db,c,Stats())
    def test_lossless_bad_bytes(self):
        self.assertEqual(consumer.safe_text(b'abc'),'abc')
        self.assertEqual(consumer.safe_text(b'\xff'),'!BASE64:/w==')
        self.assertEqual(consumer.safe_text(b'\x00'),'!BASE64:AA==')
    def test_csv_contracts(self):
        base=Path(__file__).resolve().parents[1]/'data'/'fixtures'
        self.assertTrue(list(read_csv(base/'products.csv',CATALOG_FIELDS)))
        self.assertTrue(list(read_csv(base/'inventory_initial.csv',INVENTORY_FIELDS)))

if __name__=='__main__': unittest.main(verbosity=2)
