import unittest
from decimal import Decimal
from unittest.mock import patch
import external_benchmark as e

class ExternalTests(unittest.TestCase):
    def test_numeric(self):
        for val in [1200,"1,200","1200.00",1200.0]:
            self.assertEqual(e.numeric(val),Decimal("1200"))
        for val in [True,None,[],"answer: 1200","12,00","1e3","NaN"]:
            self.assertIsNone(e.numeric(val))
    def test_reference(self):
        self.assertEqual(e.expected("explanation\n#### -1,234"),Decimal("-1234"))
        with self.assertRaises(ValueError):e.expected("missing")
    def test_sample(self):
        self.assertEqual(len(set(e.selection(50))),50)
        self.assertEqual(e.selection(50),e.selection(50))
        self.assertEqual(e.selection(1319),list(range(1319)))
        self.assertEqual(e.selection(10),e.selection(50)[:10])
    def test_score(self):
        self.assertTrue(e.score("42.0",Decimal(42)))
        self.assertFalse(e.score("42 dollars",Decimal(42)))
        self.assertFalse(e.score(41,Decimal(42)))
    def test_question_only(self):
        with patch.object(e.v1,"run",return_value={"answer":42}) as f:
            e.execute("How many items?", "direct")
            self.assertEqual(f.call_args.args,(e.prompt("How many items?"),"Direct"))
        with patch.object(e.v3,"run",return_value={"answer":42}) as f:
            e.execute("How many items?","v3")
            self.assertEqual(f.call_args.args,(e.prompt("How many items?"),))
    def test_summary(self):
        rows=[dict(mode="direct",correct=i,seconds=i+1,input_tokens=2,output_tokens=3,requests=1,tool_calls=0) for i in (0,1)]
        s=e.summarize(rows,["direct"])["direct"]
        self.assertEqual(s["accuracy_pct"],50)
        self.assertEqual(s["median_seconds"],1.5)
if __name__=="__main__":unittest.main()
