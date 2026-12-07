import sys,unittest
from pathlib import Path
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
from presentation import total,pct,money,percentage,group_totals
class TestPresentation(unittest.TestCase):
    def test_total(self): self.assertEqual(total([{'x':Decimal('10.05')},{'x':Decimal('-2.02')},{'x':None}],'x'),Decimal('8.03'))
    def test_empty(self): self.assertEqual(total([],'x'),0)
    def test_ratio(self): self.assertEqual(pct(Decimal(3),Decimal(20)),15)
    def test_zero_denominator(self): self.assertIsNone(pct(Decimal(3),Decimal(0)));self.assertIsNone(pct(Decimal(3),Decimal(-1)))
    def test_group(self): self.assertEqual(group_totals([{'k':None,'v':1},{'k':None,'v':2}],['k'],['v']),[{'k':'SIN DATO','v':Decimal(3)}])
    def test_format(self): self.assertEqual(money(Decimal('1000.05')),'$1,000.05');self.assertEqual(percentage(None),'—')
if __name__=='__main__': unittest.main(verbosity=2)
