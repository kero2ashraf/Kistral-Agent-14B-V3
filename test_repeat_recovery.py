import io,json,time,unittest
import urllib.error
from unittest.mock import patch
from chat_core import chat_turn, local_request, friendly_error
from ollama_errors import RepeatLimitError
from streaming import read_stream

def event(content="",done=False,**kw):
    return (json.dumps(dict(message={"content":content},done=done,**kw))+"\n").encode()
class Response:
    def __init__(self,lines):self.lines=lines
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def __iter__(self):return iter(self.lines)
class RecoveryTests(unittest.TestCase):
    def test_stream_abort_retries_once_and_resets_preview(self):
        aborted=Response([event('{"action":"final","answer":"Repeat'),event(error="prediction aborted, token repeat limit reached")])
        succeeded=Response([event('{"action":"final","answer":"A neural network learns patterns."}'),event(done=True,eval_count=9)])
        seen=[];status=[]
        with patch("chat_core.urllib.request.urlopen",side_effect=[aborted,succeeded]) as post:
            r=chat_turn("What is a neural network?",on_preview=seen.append,progress=status.append)
        self.assertEqual(seen,["","Repeat","","","A neural network learns patterns."])
        self.assertEqual(r["answer"],"A neural network learns patterns.")
        self.assertEqual(r["attempted_requests"],2)
        self.assertEqual(r["requests"],1)
        self.assertEqual(post.call_count,2)
        first,second=[json.loads(c.args[0].data) for c in post.call_args_list]
        self.assertEqual(first["options"]["temperature"],0)
        self.assertEqual(second["options"]["temperature"],0.2)
        self.assertEqual(second["options"]["repeat_penalty"],1.15)
        self.assertEqual(first["messages"][-1],second["messages"][-1])
        self.assertTrue(any("recovering" in v for v in status))
    def test_two_abort_no_infinite_loop(self):
        calls=[]
        def fake(*args):
            calls.append(args);raise RepeatLimitError()
        with self.assertRaises(RepeatLimitError):
            chat_turn("What is a neural network?",request=fake)
        self.assertEqual(len(calls),2)
        self.assertIn("Automatic recovery",friendly_error(RepeatLimitError()))
    def test_nonstream_http_error(self):
        exc=urllib.error.HTTPError("http://127.0.0.1:11434/api/chat",500,"error",{},io.BytesIO(b'{"error":"prediction aborted, token repeat limit reached"}'))
        with patch("chat_core.urllib.request.urlopen",side_effect=exc):
            with self.assertRaises(RepeatLimitError):local_request([],192,10)
    def test_unrelated_server_error_not_retried(self):
        with self.assertRaisesRegex(ValueError,"other error"):
            read_stream([event(error="other error")],lambda _:None,time.monotonic()+10)
    def test_failed_review_preserves_draft(self):
        def fake(m,b):
            if m[0]["content"].startswith("Review"):raise RepeatLimitError()
            if "Trusted tool result:" not in m[-1]["content"]:
                return {"action":"tool","name":"calculate","args":{"expression":"6*7"}},1,1
            return {"action":"final","answer":"A neural network is a model."},2,3
        r=chat_turn("Compare two neural network architectures.",request=fake)
        self.assertEqual(r["answer"],"A neural network is a model.")
        self.assertEqual(r["verification"],"review_repeat_limit_draft_preserved")
        self.assertEqual(r["attempted_requests"],4)
if __name__=="__main__":unittest.main()
