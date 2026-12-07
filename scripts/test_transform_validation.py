"""Offline tests for the new contracts, runnable before connecting to PostgreSQL."""
import csv,json,unittest
from pathlib import Path
from transform_validation import parse,InvalidRow
ROOT=Path(__file__).resolve().parents[1]
class ContractTests(unittest.TestCase):
    def setUp(self):
        with (ROOT/'data/fixtures/sales_initial.jsonl').open() as f: self.event=json.loads(next(f))
        with (ROOT/'data/fixtures/inventory_initial.csv').open() as f: self.inventory=next(csv.DictReader(f))
    def sale(self,**updates):
        e=self.event|updates;return parse('sales_lines',1,json.dumps(e),e['event_id'])
    def test_valid(self): self.assertEqual(self.sale()[4],self.event['branch_id'])
    def test_invalid_json(self):
        with self.assertRaises(InvalidRow): parse('sales_lines',1,'{broken',None)
    def test_negative_quantity(self):
        with self.assertRaises(InvalidRow): self.sale(quantity=-1)
    def test_profit_mismatch(self):
        with self.assertRaises(InvalidRow): self.sale(gross_profit_mxn='99999999.99')
    def test_invalid_branch(self):
        with self.assertRaises(InvalidRow): self.sale(branch_id=8)
    def test_return(self):
        self.sale(document_type='DV',sales_amount_mxn='-100.00',total_cost_mxn='-80.00',gross_profit_mxn='-20.00')
    def test_inventory_date(self):
        with self.assertRaises(InvalidRow): parse('inventory_snapshots',1,self.inventory|{'last_purchase_date':'2026-12-01'})
    def test_inventory_cost(self):
        with self.assertRaises(InvalidRow): parse('inventory_snapshots',1,self.inventory|{'last_unit_cost_mxn':'0.00'})
    def test_event_id_mismatch(self):
        with self.assertRaises(InvalidRow): parse('sales_lines',1,json.dumps(self.event),'other')
    def test_demo_duplicate(self):
        with (ROOT/'data/fixtures/sales_demo.jsonl').open() as f: rows=[json.loads(line) for line in f]
        self.assertEqual(len(rows),15);self.assertEqual(len({r['event_id'] for r in rows}),14)
        for i,r in enumerate(rows): parse('sales_lines',i+1,json.dumps(r),r['event_id'])
if __name__=='__main__': unittest.main(verbosity=2)
