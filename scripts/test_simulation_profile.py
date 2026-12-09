"""Offline checks for the public profile; no dependencies or services."""
import unittest
from collections import Counter
from datetime import date
from decimal import Decimal
from simulation_profile import load_profile,generate
from prepare import ROOT,BRANCHES,validate

class TestProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile=load_profile(ROOT/'config/simulation.json')
        cls.data=generate(cls.profile)
    def test_deterministic(self): self.assertEqual(self.data,generate(self.profile))
    def test_manifest_contract(self):
        p,i,s,n,d=self.data; v=validate(p,i,s,n,d)
        self.assertEqual(v['products'],self.profile['product_count'])
        self.assertEqual(v['inventory_initial'],7*v['products'])
        self.assertEqual(v['sales_demo_unique'],14)
        self.assertEqual(v['sales_demo_messages'],15)
        self.assertEqual(set(v['sales_by_branch']),set(BRANCHES))
    def test_demo_duplicate(self):
        p,i,s,n,d=self.data
        self.assertEqual(d[0],d[-1]); self.assertEqual(sum(a['department']!=b['department'] for a,b in zip(i,n)),7)
    def test_rotation_and_stockout_cases(self):
        p,i,s,n,d=self.data; demand=Counter()
        for r in s: demand[r['branch_id'],r['product_code']]+=r['quantity']*(-1 if r['document_type']=='DV' else 1)
        for b in BRANCHES:
            rows=[r for r in i if r['branch_id']==b]
            self.assertTrue(any(r['stock_quantity']==0 and r['department']=='STOCK' and demand[b,r['product_code']]>0 for r in rows))
            self.assertTrue(any(r['stock_quantity']>0 and r['last_sale_date']=='2024-01-01' and r['last_purchase_date']=='2024-01-01' for r in rows))
            self.assertTrue(any(r['stock_quantity']>0 and r['last_sale_date']=='2025-12-15' and r['last_purchase_date']=='2025-10-01' for r in rows))
    def test_documents_and_amounts(self):
        p,i,s,n,d=self.data
        self.assertEqual(set(r['document_type'] for r in s),{'F','N','DV'})
        self.assertTrue(all(Decimal(r['sales_amount_mxn'])-Decimal(r['total_cost_mxn'])==Decimal(r['gross_profit_mxn']) for r in s+d))
if __name__=='__main__':unittest.main(verbosity=2)
