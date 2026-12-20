import unittest
from chat_core import chat_turn, recent_context, answer_text, MAX_PROMPT
class ChatTests(unittest.TestCase):
    def test_conversation_injected(self):
        calls=[]
        def fake(messages,budget):
            calls.append(messages)
            if messages[0]["content"].startswith("Review the draft"):
                return {"action":"review","decision":"keep","answer":"Kero","evidence_index":-1},2,3
            return {"action":"final","answer":"Kero"},10,2
        history=[{"role":"user","content":"My name is Kero."},{"role":"assistant","content":"Hello Kero."}]
        r=chat_turn("What is my name?",history,request=fake,speed_mode="legacy")
        self.assertEqual(r["answer"],"Kero")
        self.assertEqual([m["role"] for m in calls[0]],["system","user","assistant","user"])
        self.assertEqual(calls[0][-1]["content"],"What is my name?")
        self.assertNotIn("My name is Kero",str(calls[1]))
    def test_controller_preserved(self):
        def fake(messages,budget):
            return {"action":"final","answer":999},2,3
        r=chat_turn("Use store lookup. Return the combined inventory value for AX17 and BX24 as an integer.",[],request=fake)
        self.assertEqual(r["answer"],1212)
        self.assertEqual(r["trace"][0]["call"]["name"],"inventory_value")
    def test_tool_loop(self):
        calls=[]
        def fake(messages,budget):
            calls.append(messages)
            if len(calls)==1:return {"action":"tool","name":"calculate","args":{"expression":"2*7"}},5,3
            if len(calls)==2:return {"action":"final","answer":14},5,3
            return {"action":"review","decision":"keep","answer":14,"evidence_index":-1},5,3
        r=chat_turn("Calculate 2*7",[],request=fake)
        self.assertEqual(r["answer"],14)
        self.assertEqual(r["tool_calls"],1)
        self.assertEqual(r["trace"][0]["result"]["value"],14)
    def test_history_limit(self):
        h=[{"role":"user","content":"x"*3000},{"role":"assistant","content":"y"},{"role":"user","content":"new"},{"role":"assistant","content":"reply"}]
        self.assertEqual(recent_context(h),h[-2:])
    def test_invalid_question(self):
        for p in ("", "x"*(MAX_PROMPT+1)):
            with self.assertRaises(ValueError):chat_turn(p)
    def test_answer_rendering(self):
        self.assertEqual(answer_text("مرحبا"),"مرحبا")
        self.assertEqual(answer_text(42),"42")
        self.assertIn("valid answer",answer_text(None))
if __name__=="__main__":unittest.main()
