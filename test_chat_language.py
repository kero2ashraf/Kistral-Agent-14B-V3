import unittest
from chat_core import chat_turn,prose_language
class LanguageTests(unittest.TestCase):
    def test_language_map_english(self):
        def request(messages,budget):
            if messages[0]["content"].startswith("Review the draft"):
                return {"action":"review","decision":"keep","evidence_index":-1},2,3
            return {"answer":{"ar":"تعلم الآلة","en":"Machine learning uses data; deep learning uses layered neural networks."}},5,10
        r=chat_turn("Explain machine learning in English.",request=request)
        self.assertEqual(r["answer"],"Machine learning uses data; deep learning uses layered neural networks.")
        self.assertIn("ar",r["raw_chat_responses"][0]["answer"])
        self.assertEqual(r["requests"],1)
    def test_language_map_arabic(self):
        def request(messages,budget):
            if messages[0]["content"].startswith("Review the draft"):
                return {"action":"review","decision":"keep","evidence_index":-1},2,3
            return {"answer":{"ar":["التعلم العميق فرع من تعلم الآلة.","يستخدم شبكات عصبية متعددة الطبقات."]}},5,10
        r=chat_turn("اشرح بالعربية الفرق بين تعلم الآلة والتعلم العميق.",request=request)
        self.assertIsInstance(r["answer"],str)
        self.assertIn("شبكات عصبية",r["answer"])
    def test_wrong_language_retries(self):
        calls=[]
        def request(messages,budget):
            calls.append(messages)
            if messages[0]["content"].startswith("Review the draft"):
                return {"action":"review","decision":"keep","evidence_index":-1},2,3
            if len(calls)==1:return {"action":"final","answer":{"text":"هذا نص عربي طويل لا يوافق طلب المستخدم باللغة الإنجليزية."}},5,10
            return {"action":"final","answer":"This is the answer in English."},5,10
        r=chat_turn("Explain the concept in English.",request=request)
        self.assertEqual(r["answer"],"This is the answer in English.")
        self.assertEqual(r["requests"],2)
    def test_strict_outputs_untouched(self):
        for q in ["Return a JSON array of the even integers from 2 to 10 inclusive in descending order.","Explain this Python code","Translate this to Arabic","What is my project label? Reply with only the exact label."]:
            # Project-label recall is an exact-token test and should not be prose routed.
            self.assertIsNone(prose_language(q))
        self.assertIsNone(prose_language("احسب حاصل ضرب 12 في 7. Return an integer."))
if __name__=="__main__":unittest.main()
