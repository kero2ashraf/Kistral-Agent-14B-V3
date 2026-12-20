"""Isolated local jobs with real process termination and nonblocking UI polling."""
import json
import os
import queue
import signal
import subprocess
import sys
import threading
from pathlib import Path

class Job:
    def __init__(self,payload,worker_path=None):
        self.queue=queue.Queue()
        self.cancelled=False
        self.finished=False
        path=Path(worker_path or Path(__file__).with_name("job_worker.py"))
        self.process=subprocess.Popen([sys.executable,"-u",str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,text=True,encoding="utf-8",start_new_session=os.name=="posix",bufsize=1)
        self.thread=threading.Thread(target=self._exchange,args=(payload,),daemon=True)
        self.thread.start()
    def _exchange(self,payload):
        terminal=False
        try:
            self.process.stdin.write(json.dumps(payload,ensure_ascii=False)+"\n")
            self.process.stdin.close()
            for line in self.process.stdout:
                if self.cancelled:break
                try:event=json.loads(line)
                except ValueError:continue
                if not isinstance(event,dict):continue
                if event.get("type") in ("result","error","transcript"):terminal=True
                self.queue.put(event)
            self.process.wait()
            if not self.cancelled and not terminal:
                self.queue.put({"type":"error","message":"The local worker exited without a result."})
        except (OSError,ValueError) as exc:
            if not self.cancelled:self.queue.put({"type":"error","message":"Local worker communication failed."})
        finally:
            self.finished=True
            if self.process.stdout:self.process.stdout.close()
    def drain(self):
        out=[]
        if self.cancelled:return out
        while True:
            try:out.append(self.queue.get_nowait())
            except queue.Empty:return out
    def stop(self):
        """Terminate the worker and its OCR descendants on macOS/Linux."""
        if self.cancelled:return
        self.cancelled=True
        if self.process.poll() is None:
            try:
                if os.name=="posix":os.killpg(self.process.pid,signal.SIGTERM)
                else:self.process.terminate()
            except ProcessLookupError:pass
            def ensure_stop():
                try:self.process.wait(timeout=0.8)
                except subprocess.TimeoutExpired:
                    try:
                        if os.name=="posix":os.killpg(self.process.pid,signal.SIGKILL)
                        else:self.process.kill()
                    except ProcessLookupError:pass
            threading.Thread(target=ensure_stop,daemon=True).start()
