"""Build authenticated requests for a local or HTTPS-hosted Ollama server."""

import json
import os
from urllib.parse import urlsplit
import urllib.request

LOCAL_URL = "http://127.0.0.1:11434"
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


def base_url():
    return os.environ.get("KISTRAL_OLLAMA_URL", "").strip().rstrip("/") or LOCAL_URL


def is_hosted():
    try:
        return urlsplit(base_url()).hostname not in LOOPBACK_HOSTS
    except ValueError:
        return True


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(path, payload=None):
    base = base_url()
    parsed = urlsplit(base)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment):
        raise ValueError("Set KISTRAL_OLLAMA_URL to an Ollama base URL without credentials or a query.")
    headers = {}
    if is_hosted():
        if parsed.scheme != "https":
            raise ValueError("A hosted Ollama backend requires an HTTPS URL.")
        token = os.environ.get("KISTRAL_OLLAMA_TOKEN", "").strip()
        if not token:
            raise ValueError("Set KISTRAL_OLLAMA_TOKEN for the hosted Ollama backend.")
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    return urllib.request.Request(base + path, data=data, headers=headers)


def open_request(req, timeout):
    if req.has_header("Authorization"):
        return urllib.request.build_opener(_NoRedirect()).open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)
