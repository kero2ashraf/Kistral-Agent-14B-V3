import io,json,time,unittest
from unittest.mock import patch
from chat_core import chat_turn,local_request,usable_answer
from streaming import read_stream
from kistral import tools

class FinalReleaseTests(unittest.TestCase):
    def test_long_answer_no_pointless_review(self):
        r=chat_turn("Explain neural networks in detail.",request=lambda *_:({"action":"final","answer":"Neural networks learn patterns through weighted layers."},10,12),speed_mode="deep")
        self.assertEqual(r["requests"],1)
        self.assertEqual(r["token_budget"],1152)
        self.assertEqual(r["verification"],"unreviewed_draft")
    def test_auto_detail_routes_deep(self):
        from adaptive import choose
        self.assertEqual(choose("Explain neural networks in detail.").name,"deep")
    def test_finished_json_at_length_limit_still_rejected(self):
        data=lambda **x:(json.dumps(x)+"\n").encode()
        obj,_,_=read_stream([data(message={"content":'{"action":"final","answer":"A valid-looking fragment."}'}),data(done=True,done_reason="length")],lambda _:None,time.monotonic()+5)
        self.assertTrue(obj["truncated"])
        response=io.BytesIO(json.dumps({"done_reason":"length","message":{"content":'{"action":"final","answer":"fragment"}'}}).encode())
        with patch("chat_core.urllib.request.urlopen",return_value=response):
            self.assertTrue(local_request([],192,5)[0]["truncated"])
    def test_truncated_retries_with_larger_budget(self):
        calls=[]
        def fake(m,b):
            calls.append(b)
            return ({"invalid_response":"limit","truncated":True} if len(calls)==1 else {"action":"final","answer":"Networks learn patterns."}),1,1
        r=chat_turn("Explain neural networks in detail.",request=fake)
        self.assertEqual(calls,[1152,2048])
        self.assertEqual(r["invalid_answers_rejected"],1)
    def test_dangling_heading(self):
        self.assertFalse(usable_answer("A description of networks. "*10+"Interpretability:","Explain networks."))
    def test_exact_string_slice(self):
        prompt='What is the output of this Python code?\ns = "Get ready!!!"\nprint(s[4:10])'
        r=chat_turn(prompt,request=lambda *_:self.fail("model not necessary"))
        self.assertEqual(r["answer"],"ready!")
        self.assertEqual(r["tool_calls"],1)
        self.assertEqual(r["requests"],0)
    def test_string_tool_restricted(self):
        self.assertEqual(tools("trace_python_strings",{"code":"s='abc'\nprint(s[::-1])"})["outputs"],["cba"])
        self.assertEqual(tools("trace_python_strings",{"code":"print(len('abc'))"})["outputs"],[3])
        for code in ("print('a'*1000000000000)","import os\nprint(1)","print(open('file'))","print('a'.upper())","print(-'a')"):
            self.assertIn("error",tools("trace_python_strings",{"code":code}))
if __name__=="__main__":unittest.main()
