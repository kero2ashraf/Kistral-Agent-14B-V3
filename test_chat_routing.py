import unittest
from chat_core import chat_turn, _language_matches

class RoutingTests(unittest.TestCase):
    def no_request(self,*args):
        self.fail("Exact quick message must not call the model")
    def test_auto_english_greeting(self):
        r=chat_turn("hello!",request=self.no_request)
        self.assertEqual(r["route"],"quick_template")
        self.assertEqual(r["requests"],0)
        self.assertEqual(r["tool_calls"],0)
        self.assertTrue(_language_matches(r["answer"],"en"))
    def test_auto_arabic_greeting(self):
        r=chat_turn("السلام عليكم",request=self.no_request)
        self.assertTrue(_language_matches(r["answer"],"ar"))
        self.assertEqual(r["requests"],0)
    def test_forced_languages(self):
        for prompt,lang in [("hello","ar"),("مرحبا","en")]:
            r=chat_turn(prompt,request=self.no_request,language_preference=lang)
            self.assertTrue(_language_matches(r["answer"],lang))
    def test_compound_greeting_keeps_agent(self):
        def request(messages,budget):
            if messages[0]["content"].startswith("Review the draft"):
                return {"decision":"keep"},1,1
            return {"action":"final","answer":14},1,1
        r=chat_turn("Hello, calculate 2*7. Return an integer.",request=request)
        self.assertEqual(r["route"],"agentic")
        self.assertEqual(r["answer"],14)
        self.assertGreater(r["requests"],0)
    def test_preferred_language_prose_retry(self):
        calls=[]
        def request(messages,budget):
            calls.append(messages)
            if messages[0]["content"].startswith("Review the draft"):
                return {"decision":"keep"},1,1
            if len(calls)==1:return {"action":"final","answer":"This answer is written in English."},1,1
            return {"action":"final","answer":"هذه إجابة صحيحة باللغة العربية."},1,1
        r=chat_turn("Explain machine learning.",request=request,language_preference="ar")
        self.assertTrue(_language_matches(r["answer"],"ar"))
        self.assertEqual(r["requests"],2)
    def test_structured_output_preserved(self):
        r=chat_turn("Use store lookup. Return the combined inventory value for AX17 and BX24 as an integer.",
                    language_preference="ar",request=lambda *_:({"action":"final","answer":999},1,1))
        self.assertEqual(r["answer"],1212)
        self.assertEqual(r["route"],"agentic")
    def test_invalid_language(self):
        with self.assertRaises(ValueError):chat_turn("hi",language_preference="fr")
    def test_thanks_not_model_inference(self):
        r=chat_turn("thank you",request=self.no_request)
        self.assertEqual(r["verification"],"not_applicable_template")
        self.assertEqual(r["requests"],0)
if __name__=="__main__":unittest.main()
