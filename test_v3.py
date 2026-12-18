import unittest
import kistral as v3
import kistral_v2 as v2
class Tests(unittest.TestCase):
    def test_inventory_regression(self):
        for cat,id,q,expected,fn in v2.holdout():
            if cat=="Tool retrieval":
                r=v3.run(q,lambda m,b:({"action":"final","answer":-1},1,1))
                self.assertEqual(r["answer"],expected)
    def test_three_inventory_items(self):
        r=v3.inventory_value(["AX17","BX24","CX31"])
        self.assertEqual(r["value"],1647)
        with self.assertRaises(ValueError):v3.inventory_value(["AX17","XX00"])
        with self.assertRaises(ValueError):v3.inventory_value(["AX17","AX17"])
    def test_bounded_power(self):
        self.assertTrue(v3.grade("(x-y)**2",None,lambda x,y:(x-y)**2))
        self.assertFalse(v3.grade("(x-y)**99999",None,lambda x,y:(x-y)**2))
        self.assertEqual(v3.trace_python("print(3**2)")["outputs"],[9])
    def test_new_contracts(self):
        self.assertEqual(len(v3.new_tasks()),30)
        for cat,id,q,expected,fn in v3.new_tasks():
            if cat in ("Code tracing","Instructions","Tool retrieval"):self.assertEqual(v3.contract(q)["answer"],expected)
    def test_previous_contracts(self):
        for cat,id,q,expected,fn in v2.holdout():
            if cat in ("Code tracing","Instructions"):self.assertEqual(v3.contract(q)["answer"],expected)
    def test_v2_unchanged(self):
        self.assertEqual(v2.contract("Use store lookup. Return the combined inventory value for AX17 and BX24 as an integer."),None)
if __name__=="__main__":unittest.main()
