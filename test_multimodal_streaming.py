import base64
import io
import json
import time
import unittest
from unittest.mock import patch
from streaming import preview_answer, read_stream
from attachments import prepare_image, ImageCache
from file_context import extract
from chat_core import chat_turn

def event(content="",done=False,**extra):
    return (json.dumps({"message":{"content":content,"thinking":"PRIVATE INTERNAL"}, "done":done,**extra})+"\n").encode()

class StreamTests(unittest.TestCase):
    def test_previews_arrive_before_done(self):
        seen=[]
        def response():
            yield event('{"action":"final","answer":"Hel')
            self.assertEqual(seen,["Hel"])
            yield event('lo ')
            self.assertEqual(seen,["Hel","Hello "])
            yield event('world"}')
            yield event(done=True,prompt_eval_count=11,eval_count=6)
        r=read_stream(response(),seen.append,time.monotonic()+10)
        self.assertEqual(seen[-1],"Hello world")
        self.assertEqual(r,({"action":"final","answer":"Hello world"},11,6))
    def test_unicode_and_escapes(self):
        prefix='{"action":"final","answer":"'
        self.assertEqual(preview_answer(prefix+'مرحبا\\nعالم'),"مرحبا\nعالم")
        self.assertEqual(preview_answer(prefix+'x\\u26'),"x")
        self.assertEqual(preview_answer(prefix+'x\\ud83d\\ude00'),"x😀")
        self.assertEqual(preview_answer(prefix+'say \\"hi\\"'), 'say "hi"')
    def test_tool_payload_not_displayed(self):
        self.assertIsNone(preview_answer('{"action":"tool","args":{"answer":"secret"}'))
        self.assertIsNone(preview_answer('{"answer":"not confirmed"'))
        self.assertIsNone(preview_answer('{"action":"review","answer":"not exposed"}'))
        self.assertIsNone(preview_answer('{"action":"final","answer":[1,2'))
    def test_truncated_stream_not_accepted(self):
        with self.assertRaises(ConnectionError):
            read_stream([event('{"action":"final","answer":"partial')],lambda _:None,time.monotonic()+10)
    def test_transport_sends_stream_true_and_final_counts(self):
        seen=[]
        class Reply:
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def __iter__(self):
                yield event('{"action":"final","answer":"A ')
                self_outer.assertIn("A ",seen)
                yield event('learning model."}')
                yield event(done=True,prompt_eval_count=13,eval_count=8)
        self_outer=self
        with patch("chat_core.urllib.request.urlopen",return_value=Reply()) as post:
            result=chat_turn("What is a neural network?",on_preview=seen.append)
            payload=json.loads(post.call_args.args[0].data)
        self.assertTrue(payload["stream"])
        self.assertEqual(payload["model"],"ministral-3:14b")
        self.assertEqual(result["answer"],"A learning model.")
        self.assertEqual(result["output_tokens"],8)
        self.assertIsNotNone(result["first_preview_seconds"])

class AttachmentsTests(unittest.TestCase):
    def image_data(self):
        from PIL import Image
        buf=io.BytesIO();Image.new("RGBA",(1800,900),(255,0,0,100)).save(buf,format="PNG")
        return buf.getvalue()
    def test_image_validation_resize_cache(self):
        data=self.image_data(); cache=ImageCache()
        image,hit=cache.get("red.png",data)
        self.assertFalse(hit)
        self.assertTrue(cache.get("red.png",data)[1])
        self.assertEqual((image.width,image.height),(1280,640))
        self.assertTrue(base64.b64decode(image.encoded).startswith(b"\x89PNG"))
        with self.assertRaises(ValueError):prepare_image("fake.png",b"not an image")
    def test_combined_files_images_sent_to_current_user(self):
        image=prepare_image("red.png",self.image_data())
        docs=[extract("one.txt",b"First document: Jupiter."),extract("two.txt",b"Second document: Saturn.")]
        calls=[]
        def fake(m,b):
            calls.append(m)
            return {"action":"final","answer":"Jupiter and Saturn."},5,6
        history=[{"role":"user","content":"Earlier question"},{"role":"assistant","content":"Earlier answer"}]
        r=chat_turn("Describe the attachments.",history,documents=docs,images=[image],request=fake)
        messages=calls[0]
        with_images=[m for m in messages if "images" in m]
        self.assertEqual(len(with_images),1)
        self.assertIn("Describe the attachments.",with_images[0]["content"])
        self.assertEqual(with_images[0]["images"],[image.encoded])
        self.assertIn("Jupiter",str(messages));self.assertIn("Saturn",str(messages))
        self.assertEqual(len(r["documents"]),2)
        self.assertEqual(r["images"][0]["name"],"red.png")
        self.assertNotIn(image.encoded,str(r))
    def test_image_only_prompt_no_template_or_contract(self):
        image=prepare_image("red.png",self.image_data())
        r=chat_turn("hello",images=[image],request=lambda *_:({"action":"final","answer":"Hello, I see a red image."},2,3))
        self.assertEqual(r["requests"],1)
        self.assertEqual(r["route"],"agentic")
    def test_attachments_limits(self):
        image=prepare_image("red.png",self.image_data())
        with self.assertRaisesRegex(ValueError,"Attach up to"):chat_turn("Explain",images=[image]*4)

if __name__=="__main__":unittest.main()
