import io,json,os,tempfile,time,unittest,wave,types,sys
from pathlib import Path
from unittest.mock import patch
from jobs import Job
from dictation import transcribe
from pdf_ocr import decode_tsv

def until(job,kind,timeout=8):
    end=time.monotonic()+timeout;seen=[]
    while time.monotonic()<end:
        seen.extend(job.drain())
        if any(e.get("type")==kind for e in seen):return seen
        time.sleep(.03)
    raise AssertionError(f"No {kind}: {seen}")

class JobTests(unittest.TestCase):
    def test_real_worker_greeting(self):
        job=Job({"kind":"chat","prompt":"hello","history":[],"language":"en","speed":"auto","attachments":[]})
        try:
            res=until(job,"result")
            r=next(e["result"] for e in res if e["type"]=="result")
            self.assertEqual(r["requests"],0)
            self.assertIn("Hello",r["answer"])
        finally:job.stop()
    def test_cancel_real_process(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"fake.py"
            path.write_text('import sys,json,time\nsys.stdin.readline()\nprint(json.dumps({"type":"preview","text":"partial"}),flush=True)\ntime.sleep(60)\nprint(json.dumps({"type":"result"}),flush=True)\n')
            job=Job({"test":True},worker_path=path)
            try:
                self.assertTrue(until(job,"preview"))
                job.stop();job.process.wait(timeout=3)
                self.assertIsNotNone(job.process.returncode)
                self.assertEqual(job.drain(),[])
            finally:job.stop()
    def test_worker_cache_metadata(self):
        import job_worker,base64
        payload={"kind":"chat","prompt":"describe the file","history":[],"language":"en","speed":"auto","attachments":[{"name":"memo.txt","key":"x","data":base64.b64encode(b"Project code is Neptune.").decode()}],"ocr_mode":"enhanced"}
        def fake(*args,**kwargs):
            self.assertIn("Neptune",str(kwargs["documents"][0].chunks))
            return {"answer":"Neptune"}
        messages=[]
        with patch("job_worker.chat_turn",side_effect=fake),patch("job_worker.emit",side_effect=lambda k,**v:messages.append((k,v))):
            job_worker.run(payload)
        cached=next(v["value"] for k,v in messages if k=="cache")
        self.assertIn("Neptune",str(cached))
        payload["attachments"]=[{"name":"memo.txt","key":"x","cached":cached}]
        with patch("job_worker.extract",side_effect=AssertionError("cache missed")),patch("job_worker.chat_turn",side_effect=fake),patch("job_worker.emit",side_effect=lambda k,**v:messages.append((k,v))):
            job_worker.run(payload)
        self.assertEqual(messages[-1][1]["result"]["file_cache_hits"],1)
class DictationTests(unittest.TestCase):
    def wav(self):
        b=io.BytesIO()
        with wave.open(b,"wb") as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000);f.writeframes(b"\0\0"*1600)
        return b.getvalue()
    def test_local_transcription_path(self):
        class Model:
            def __init__(self,*a,**kw):
                self.kw=kw
            def transcribe(self,source,**kw):
                return iter([types.SimpleNamespace(text=" Hello "),types.SimpleNamespace(text="Kero ")]),None
        with patch.dict(sys.modules,{"faster_whisper":types.SimpleNamespace(WhisperModel=Model)}):
            self.assertEqual(transcribe(self.wav(),"en"),"Hello Kero")
    def test_invalid_audio(self):
        with self.assertRaises((ValueError,EOFError)):transcribe(b"bad")
class OCRQualityTests(unittest.TestCase):
    def test_tsv_confidence(self):
        raw="level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n5\t1\t1\t1\t1\t1\t0\t0\t20\t10\t90\tCode\n5\t1\t1\t1\t1\t2\t30\t0\t10\t10\t80\tx=5\n"
        text,conf=decode_tsv(raw)
        self.assertIn("Code",text);self.assertIn("x=5",text)
        self.assertAlmostEqual(conf,85.7,places=1)
if __name__=="__main__":unittest.main()
