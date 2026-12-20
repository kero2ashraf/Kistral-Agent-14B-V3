import io
import json
import os
import unittest
from unittest.mock import MagicMock, patch

import chat_core
import kistral_v1
import ollama_backend


class HostedOllamaTests(unittest.TestCase):
    settings = {
        "KISTRAL_OLLAMA_URL": "https://backend.example/kistral",
        "KISTRAL_OLLAMA_TOKEN": "test-token",
    }

    def test_local_default_does_not_send_hosted_token(self):
        with patch.dict(os.environ, {"KISTRAL_OLLAMA_TOKEN": "test-token"}, clear=True):
            req = ollama_backend.request("/api/tags")
        self.assertEqual(req.full_url, "http://127.0.0.1:11434/api/tags")
        self.assertIsNone(req.get_header("Authorization"))

    def test_hosted_rejects_http_or_missing_token(self):
        for settings in (
            {"KISTRAL_OLLAMA_URL": "http://backend.example", "KISTRAL_OLLAMA_TOKEN": "test-token"},
            {"KISTRAL_OLLAMA_URL": "https://backend.example"},
        ):
            with patch.dict(os.environ, settings, clear=True), self.assertRaises(ValueError):
                ollama_backend.request("/api/tags")

    def test_hosted_status_and_original_chat_use_same_backend(self):
        tags = json.dumps({"models": [{"name": kistral_v1.BASE}]}).encode()
        reply = json.dumps({"message": {"content": '{"action":"final","answer":"works"}'}}).encode()
        with patch.dict(os.environ, self.settings, clear=True), patch(
            "ollama_backend.urllib.request.build_opener"
        ) as build:
            build.return_value.open.side_effect = [io.BytesIO(tags), io.BytesIO(reply)]
            self.assertEqual(chat_core.model_status(), ("ready", kistral_v1.BASE))
            self.assertEqual(kistral_v1.request([])[0]["answer"], "works")
            requests = [call.args[0] for call in build.return_value.open.call_args_list]
        self.assertEqual([r.full_url for r in requests], [
            self.settings["KISTRAL_OLLAMA_URL"] + "/api/tags",
            self.settings["KISTRAL_OLLAMA_URL"] + "/api/chat",
        ])
        self.assertTrue(all(r.get_header("Authorization") == "Bearer test-token" for r in requests))
        self.assertEqual(json.loads(requests[1].data)["format"], "json")
        self.assertIsNone(build.call_args.args[0].redirect_request(None, None, 302, "", {}, "https://other.example"))

    def test_hosted_live_chat_preserves_streaming(self):
        events = (
            {"message": {"content": '{"action":"final","answer":"done"}'}, "done": False},
            {"done": True},
        )
        reply = io.BytesIO(b"".join(json.dumps(event).encode() + b"\n" for event in events))
        preview = MagicMock()
        with patch.dict(os.environ, self.settings, clear=True), patch(
            "ollama_backend.urllib.request.build_opener"
        ) as build:
            build.return_value.open.return_value = reply
            result, _, _ = chat_core.local_request([], 32, 3, on_preview=preview)
            req = build.return_value.open.call_args.args[0]
        self.assertEqual(result["answer"], "done")
        preview.assert_called_with("done")
        self.assertTrue(json.loads(req.data)["stream"])
        self.assertEqual(req.get_header("Authorization"), "Bearer test-token")
