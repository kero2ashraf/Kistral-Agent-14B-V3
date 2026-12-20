"""Optional Streamlit smoke tests with fake asynchronous jobs."""
import unittest
from unittest.mock import patch
from pathlib import Path
try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest=None

class ImmediateJob:
    calls=[]
    def __init__(self,payload):
        self.calls.append(payload);self.done=False
    def drain(self):
        if self.done:return []
        self.done=True
        return [{"type":"result","result":{"answer":"Hello from Kistral","seconds":0.3,
                "tool_calls":0,"requests":1,"verification":"unreviewed_draft","trace":[]}}]
    def stop(self):pass

class PendingJob:
    stopped=False
    def __init__(self,payload):pass
    def drain(self):return [{"type":"preview","text":"Partial draft"}]
    def stop(self):PendingJob.stopped=True

@unittest.skipIf(AppTest is None,"Install requirements-chat.txt for UI tests")
class UITests(unittest.TestCase):
    def app(self):
        return AppTest.from_file(str(Path(__file__).with_name("app.py")),default_timeout=15).run()
    def test_chat_flow(self):
        ImmediateJob.calls=[]
        with patch("chat_core.model_status",return_value=("ready","ministral-3:14b")),patch("jobs.Job",ImmediateJob):
            a=self.app()
            self.assertFalse(a.exception)
            a.radio(key="reply_language").set_value("ar").run()
            a.chat_input[0].set_value("Hello").run()
            self.assertFalse(a.exception)
            self.assertEqual(ImmediateJob.calls[-1]["language"],"ar")
            self.assertEqual(len(a.session_state.history),2)
            a.chat_input[0].set_value("What did I say?").run()
            self.assertEqual(len(a.session_state.history),4)
            self.assertEqual(len(ImmediateJob.calls[-1]["history"]),2)
            next(b for b in a.button if b.label=="＋ New conversation").click().run()
            self.assertEqual(len(a.session_state.history),0)
    def test_stop_does_not_save_draft(self):
        PendingJob.stopped=False
        with patch("chat_core.model_status",return_value=("ready","ministral-3:14b")),patch("jobs.Job",PendingJob):
            a=self.app()
            a.chat_input[0].set_value("Explain something").run()
            self.assertFalse(a.exception)
            next(b for b in a.button if b.label=="■ Stop generating").click().run()
            self.assertFalse(a.exception)
            self.assertTrue(PendingJob.stopped)
            self.assertEqual(len(a.session_state.history),0)
            self.assertIsNone(a.session_state.job)
if __name__=="__main__":unittest.main()
