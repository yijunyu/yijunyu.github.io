#!/usr/bin/env python3
"""Minimal OpenAI-compatible HTTP gateway for PHOTON Rebuilt Shino Engine (CPU).

Serves /v1/models, /v1/chat/completions (streaming and non-streaming), and
/v1/completions on 127.0.0.1 for a local pi-agent. One persistent Shino
serve-internal worker loads the .photon bundle once; generation is serialized.
"""
import argparse
import codecs
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PHOTON_REPO = os.environ.get("PHOTON_REPO", os.path.expanduser("~/PHOTON-Rebuilt"))
sys.path.insert(0, PHOTON_REPO)

import bundle as bundle_mod  # noqa: E402
import photon as photon_mod  # noqa: E402


def now():
    return int(time.time())


def as_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                if isinstance(part.get("text"), str):
                    parts.append(part["text"])
                elif part.get("type") in ("image_url", "image"):
                    parts.append("(image omitted: model does not support images)")
        return "".join(parts)
    return str(content)


def normalize_messages(raw):
    out = []
    for m in raw or []:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role", "user"))
        content = as_text(m.get("content"))
        if role == "developer":
            role = "system"
        elif role == "tool":
            role = "user"
            content = "Tool result:\n" + content
        elif role == "assistant":
            tool_calls = m.get("tool_calls")
            if tool_calls and not content:
                content = json.dumps(tool_calls, ensure_ascii=False)
        elif role not in ("system", "user", "assistant"):
            role = "user"
        out.append({"role": role, "content": content})
    if not out:
        out = [{"role": "user", "content": ""}]
    return out


class Worker:
    def __init__(self, worker_path, config, context, threads, device="cpu"):
        cmd = [str(worker_path), "serve-internal", str(context), str(threads), device]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=sys.stderr)
        if self.proc.stdin is None or self.proc.stdout is None:
            raise RuntimeError("worker pipes unavailable")
        self.stdin = self.proc.stdin
        self.stdout = self.proc.stdout
        self.lock = threading.Lock()
        self.stdin.write((json.dumps(config, ensure_ascii=False) + "\n").encode("utf-8"))
        self.stdin.flush()
        ready = self._readline()
        if not ready.get("ready"):
            raise RuntimeError("Shino worker did not become ready: %r" % (ready,))
        self.ready = ready

    def _readline(self):
        line = self.stdout.readline()
        if not line:
            raise RuntimeError("Shino worker closed stdout")
        return json.loads(line.decode("utf-8", "replace"))

    def generate(self, document, max_tokens, temperature=0.0, top_p=1.0, seed=42,
                 stream_sink=None):
        req = {**document, "budget": int(max_tokens), "stream": True,
               "temperature": float(temperature), "top_p": float(top_p),
               "seed": int(seed)}
        with self.lock:
            if self.proc.poll() is not None:
                raise RuntimeError("Shino worker exited with code %s" % self.proc.returncode)
            self.stdin.write((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
            self.stdin.flush()
            decoder = codecs.getincrementaldecoder("utf-8")("replace")
            pieces = []
            result = None
            while True:
                r = self._readline()
                if "piece" in r:
                    piece = decoder.decode(bytes(r["piece"]))
                    if piece:
                        pieces.append(piece)
                        if stream_sink is not None:
                            stream_sink(piece)
                    self.stdin.write(b"continue\n")
                    self.stdin.flush()
                elif "error" in r:
                    raise RuntimeError(str(r["error"]))
                elif "tokens" in r:
                    result = r
                    tail = decoder.decode(b"", final=True)
                    if tail:
                        pieces.append(tail)
                        if stream_sink is not None:
                            stream_sink(tail)
                    break
            text = "".join(pieces)
            if not text and isinstance(result.get("text"), str):
                text = result["text"]
            return {"text": text, "tokens": result.get("tokens", []),
                    "prompt_tokens": result.get("prompt_tokens"),
                    "result": result}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "photon-openai/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("photon-openai %s - %s\n" % (self.address_string(), fmt % args))
        sys.stderr.flush()

    def _send_json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _error(self, code, message, etype="invalid_request_error"):
        self._send_json(code, {"error": {"message": str(message), "type": etype, "code": None}})

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        model = self.server.model_id
        if path in ("/health", "/healthz"):
            self._send_json(200, {"status": "ok", "model": model,
                                  "threads": self.server.threads,
                                  "context": self.server.context})
        elif path in ("/v1/models", "/models"):
            self._send_json(200, {"object": "list", "data": [{
                "id": model, "object": "model", "created": now(),
                "owned_by": "local-photon"}]})
        else:
            self._error(404, "not found")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 16 * 1024 * 1024:
                self._error(413, "invalid body size")
                return
            req = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as exc:
            self._error(400, "bad JSON: %s" % exc)
            return
        if path == "/v1/chat/completions":
            self._chat(req)
        elif path == "/v1/completions":
            prompt = req.get("prompt", "")
            if isinstance(prompt, list):
                prompt = "".join(str(x) for x in prompt)
            self._chat({**req, "messages": [{"role": "user", "content": str(prompt)}],
                        "stream": req.get("stream", False)})
        else:
            self._error(404, "not found")

    def _chat(self, req):
        try:
            messages = normalize_messages(req.get("messages"))
            history = messages
            document = photon_mod.render_request(self.server.render, history)
            max_tokens = req.get("max_tokens", req.get("max_completion_tokens",
                                                        self.server.default_max_tokens))
            try:
                max_tokens = int(max_tokens)
            except (TypeError, ValueError):
                max_tokens = self.server.default_max_tokens
            max_tokens = max(1, min(max_tokens, 8192))
            temperature = req.get("temperature", 0.0)
            if temperature is None:
                temperature = 0.0
            top_p = req.get("top_p", 1.0)
            if top_p is None:
                top_p = 1.0
            seed = req.get("seed", 42)
            stream = bool(req.get("stream", False))
            model = req.get("model") or self.server.model_id
            cid = "chatcmpl-" + uuid.uuid4().hex[:24]
            created = now()
        except Exception as exc:
            self._error(400, "request error: %s" % exc)
            return

        if stream:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            def sse(obj):
                self.wfile.write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8"))
                self.wfile.flush()
            try:
                sse({"id": cid, "object": "chat.completion.chunk", "created": created,
                     "model": model, "choices": [{"index": 0, "delta": {"role": "assistant"},
                                                  "finish_reason": None}]})
                def sink(piece):
                    try:
                        sse({"id": cid, "object": "chat.completion.chunk", "created": created,
                             "model": model, "choices": [{"index": 0, "delta": {"content": piece},
                                                          "finish_reason": None}]})
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                out = self.server.worker.generate(document, max_tokens, temperature, top_p, seed, sink)
                pt = out["prompt_tokens"] if isinstance(out["prompt_tokens"], int) else 0
                ct = len(out["tokens"]) if isinstance(out["tokens"], list) else 0
                sse({"id": cid, "object": "chat.completion.chunk", "created": created,
                     "model": model, "choices": [{"index": 0, "delta": {},
                                                  "finish_reason": "stop"}],
                     "usage": {"prompt_tokens": pt, "completion_tokens": ct,
                               "total_tokens": pt + ct}})
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except Exception as exc:
                self._error(500, str(exc), "server_error")
        else:
            try:
                out = self.server.worker.generate(document, max_tokens, temperature, top_p, seed)
                pt = out["prompt_tokens"] if isinstance(out["prompt_tokens"], int) else 0
                ct = len(out["tokens"]) if isinstance(out["tokens"], list) else 0
                self._send_json(200, {
                    "id": cid, "object": "chat.completion", "created": created,
                    "model": model,
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": out["text"]},
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": pt, "completion_tokens": ct,
                              "total_tokens": pt + ct}})
            except Exception as exc:
                self._error(500, str(exc), "server_error")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--worker", required=True)
    ap.add_argument("--cache", default=os.path.expanduser("~/PHOTON-Rebuilt/.photon/bundles"))
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--context", type=int, default=65536)
    ap.add_argument("--default-max-tokens", type=int, default=1024)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18082)
    ap.add_argument("--model", default="inkling-2-mini-unlock-photon")
    a = ap.parse_args()
    config = bundle_mod.resolve(Path(os.path.expanduser(a.bundle)), Path(os.path.expanduser(a.cache)), verify_cache=False)
    render = photon_mod.chat_template(Path(os.path.expanduser(config["source"]["path"])))
    worker = Worker(os.path.expanduser(a.worker), config, a.context, a.threads, a.device)
    server = ThreadingHTTPServer((a.host, a.port), Handler)
    server.worker = worker
    server.render = render
    server.model_id = a.model
    server.threads = a.threads
    server.context = a.context
    server.default_max_tokens = a.default_max_tokens
    sys.stderr.write("photon-openai ready on http://%s:%d/v1 model=%s threads=%d context=%d\n" %
                     (a.host, a.port, a.model, a.threads, a.context))
    sys.stderr.flush()
    try:
        server.serve_forever()
    finally:
        try:
            worker.proc.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
