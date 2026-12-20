import unittest
from chat_core import chat_turn,usable_answer
from file_context import extract
class GuardTests(unittest.TestCase):
    def test_lone_brace_is_rejected_then_valid_choice(self):
        calls=[]
        def fake(m,b):
            calls.append(m)
            return {"action":"final","answer":"{" if len(calls)==1 else "B"},1,1
        doc=extract("exam.txt",b"1. Select one: A or B.")
        result=chat_turn("answer the choose question?",document=doc,request=fake)
        self.assertEqual(result["answer"],"B")
        self.assertEqual(result["invalid_answers_rejected"],1)
        self.assertEqual(result["requests"],2)
        self.assertIn("previous answer field was empty",calls[1][0]["content"])
    def test_exhausted_bad_outputs_return_no_answer(self):
        r=chat_turn("answer the choose question?",request=lambda *_:({"action":"final","answer":"{"},1,1))
        self.assertIsNone(r["answer"])
        self.assertEqual(r["verification"],"no_valid_answer")
        self.assertEqual(r["invalid_answers_rejected"],5)
    def test_empty_and_incomplete(self):
        for value in ("","  ","{","[","{}",'{"answer":',{},[],None):
            self.assertFalse(usable_answer(value,"Answer the question."))
    def test_valid_short_answers_and_structured_output(self):
        for value in ("B","1","(A)","Yes","نعم",42,False):
            self.assertTrue(usable_answer(value,"Answer the question."))
        self.assertTrue(usable_answer([],"Return a JSON array."))
        self.assertTrue(usable_answer("{","Return exactly the character {."))
if __name__=="__main__":unittest.main()
