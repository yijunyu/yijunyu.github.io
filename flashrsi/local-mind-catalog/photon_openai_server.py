#!/usr/bin/env python3
"""Minimal OpenAI-compatible HTTP gateway for PHOTON Rebuilt Shino Engine (CPU).

Supports /v1/models, /v1/chat/completions (streaming and non-streaming,
including OpenAI tools/tool_calls) and /v1/completions on 127.0.0.1.
"""
import argparse
import codecs
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PHOTON_REPO = os.environ.get("PHOTON_REPO", os.path.expanduser("~/PHOTON-Rebuilt"))
sys.path.insert(0, PHOTON_REPO)

import bundle as bundle_mod  # noqa: E402
from gguf import GGUFReader  # noqa: E402
from jinja2 import TemplateError  # noqa: E402
from jinja2.sandbox import ImmutableSandboxedEnvironment  # noqa: E402

MARKER_RE = re.compile(r"<\|[a-zA-Z0-9_]+\|>")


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
        if role == "tool":
            item = {"role": "tool", "content": content}
            if m.get("name"):
                item["name"] = str(m["name"])
            if m.get("tool_call_id"):
                item["tool_call_id"] = str(m["tool_call_id"])
            out.append(item)
            continue
        if role == "assistant":
            item = {"role": "assistant", "content": content}
            if m.get("name"):
                item["name"] = str(m["name"])
            if m.get("tool_calls"):
                tcs = []
                for tc in m["tool_calls"]:
                    if not isinstance(tc, dict):
                        continue
                    fn = tc.get("function") or {}
                    args = fn.get("arguments", {})
                    if isinstance(args, str):
                        try:
                            args = json.loads(args) if args.strip() else {}
                        except Exception:
                            args = {}
                    if not isinstance(args, dict):
                        args = {}
                    tcs.append({"id": str(tc.get("id", "")),
                                "type": str(tc.get("type", "function")),
                                "function": {"name": str(fn.get("name", "")), "arguments": args}})
                if tcs:
                    item["tool_calls"] = tcs
            out.append(item)
            continue
        if role not in ("system", "user"):
            role = "user"
        out.append({"role": role, "content": content})
    if not out:
        out = [{"role": "user", "content": ""}]
    return out


def build_renderer(source: Path):
    reader = GGUFReader(str(source))
    field = reader.get_field("tokenizer.chat_template")
    if field is None:
        return None
    pattern = field.contents()
    if not isinstance(pattern, str):
        raise ValueError("the GGUF's default chat template must be a string")
    env = ImmutableSandboxedEnvironment()
    def raise_exception(message):
        raise ValueError(message)
    def tojson_filter(value, indent=None, sort_keys=False, separators=None, **kwargs):
        if isinstance(separators, (list, tuple)) and len(separators) == 2:
            separators = (separators[0], separators[1])
        elif not isinstance(separators, tuple):
            separators = None
        return json.dumps(value, ensure_ascii=False, indent=indent,
                          sort_keys=sort_keys, separators=separators)
    env.filters["tojson"] = tojson_filter
    env.globals.update(raise_exception=raise_exception,
                       strftime_now=lambda fmt: datetime.now().strftime(fmt))
    pattern = re.sub(r"\{%-?\s*(?:end)?generation\s*-?%\}", "", pattern)
    template = env.from_string(pattern)
    extra = {}
    for token in ("bos", "eos"):
        f = reader.get_field(f"tokenizer.ggml.{token}_token_id")
        if f is not None and f"{token}_token" in pattern:
            vocab = reader.get_field("tokenizer.ggml.tokens")
            if vocab is not None:
                extra[f"{token}_token"] = vocab.contents(int(f.contents()))
    architecture = reader.get_field("general.architecture").contents()
    if architecture == "inkling2_loop":
        extra["reasoning_effort"] = "none"
    def render(history, tools=None):
        tools = tools or []
        text = template.render(messages=history, tools=tools, documents=[],
                               add_generation_prompt=True, enable_thinking=False, **extra)
        # Without tools, preserve PHOTON's chat behavior. With tools, leave the
        # generation point open so Inkling can emit a thinking/tool-call frame.
        if architecture == "inkling2_loop" and not tools and text.endswith("<|end_message|>"):
            text += "<|message_model|><|content_text|>"
        return text
    render.preserve_inkling = architecture == "inkling2_loop"
    return render


class FramedParser:
    """Parse Inkling framed output into text/tool_calls."""
    def __init__(self):
        self.buf = ""
        self.mode = "outside"
        self.text = ""
        self.tool_name = None
        self.tool_calls = []

    def _emit_text(self, s, events):
        if s:
            self.text += s
            events.append(("text", s))

    def _handle_marker(self, marker):
        if marker == "<|content_text|>":
            self.mode = "text"
        elif marker == "<|content_thinking|>":
            self.mode = "thinking"
        elif marker == "<|content_invoke_tool_json|>":
            self.mode = "tool_json"
        elif marker == "<|message_model|>":
            self.mode = "model"
            self.tool_name = None
        elif marker in ("<|content_model_end_sampling|>", "<|end_message|>",
                        "<|message_user|>", "<|message_system|>", "<|message_tool|>"):
            self.mode = "outside"
        else:
            self.mode = "outside"

    def _add_tool(self, name, data):
        name = name or ""
        args = {}
        try:
            obj = json.loads(data)
            if isinstance(obj, dict):
                name = str(obj.get("name", name))
                raw_args = obj.get("args", obj.get("arguments", {}))
                if isinstance(raw_args, str):
                    try:
                        raw_args = json.loads(raw_args)
                    except Exception:
                        raw_args = {}
                if isinstance(raw_args, dict):
                    args = raw_args
        except Exception:
            pass
        if not name:
            return None
        return {"id": "call_" + uuid.uuid4().hex[:24], "name": name,
                "arguments": json.dumps(args, ensure_ascii=False, separators=(",", ":"))}

    def feed(self, s):
        events = []
        self.buf += s
        while True:
            if self.mode == "tool_json":
                idx = self.buf.find("<|end_message|>")
                if idx < 0:
                    return events
                data = self.buf[:idx]
                self.buf = self.buf[idx + len("<|end_message|>"):]
                tc = self._add_tool(self.tool_name, data)
                if tc:
                    self.tool_calls.append(tc)
                    events.append(("tool_call", tc))
                self.mode = "outside"
                self.tool_name = None
                continue
            if self.mode == "model":
                m = MARKER_RE.search(self.buf)
                if not m:
                    return events
                name = self.buf[:m.start()].strip()
                marker = m.group(0)
                self.buf = self.buf[m.end():]
                self.mode = "outside"
                if marker == "<|content_invoke_tool_json|>":
                    self.tool_name = name
                    self.mode = "tool_json"
                else:
                    if marker == "<|content_text|>":
                        self.mode = "text"
                    elif marker == "<|content_thinking|>":
                        self.mode = "thinking"
                continue
            if self.mode in ("text", "thinking"):
                m = MARKER_RE.search(self.buf)
                if m:
                    chunk = self.buf[:m.start()]
                    if self.mode == "text":
                        self._emit_text(chunk, events)
                    self.buf = self.buf[m.end():]
                    self._handle_marker(m.group(0))
                    continue
                if self.mode == "text":
                    idx = self.buf.rfind("<")
                    cut = idx if idx >= 0 and len(self.buf) - idx < 20 else len(self.buf)
                    if cut:
                        self._emit_text(self.buf[:cut], events)
                        self.buf = self.buf[cut:]
                else:
                    idx = self.buf.rfind("<")
                    if idx > 0:
                        self.buf = self.buf[idx:]
                    elif idx < 0:
                        self.buf = ""
                return events
            # outside a frame
            m = MARKER_RE.search(self.buf)
            if not m:
                idx = self.buf.rfind("<")
                if idx >= 0:
                    self.buf = self.buf[idx:]
                else:
                    self.buf = ""
                return events
            self.buf = self.buf[m.end():]
            self._handle_marker(m.group(0))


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
                 stream_sink=None, framed=False):
        req = {**document, "budget": int(max_tokens), "stream": True,
               "temperature": float(temperature), "top_p": float(top_p),
               "seed": int(seed)}
        if framed:
            req["framed"] = True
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
                    "prompt_tokens": result.get("prompt_tokens"), "result": result}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "photon-openai/1.1"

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
                                  "context": self.server.context,
                                  "tools": True})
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
            history = normalize_messages(req.get("messages"))
            tools = req.get("tools")
            if not isinstance(tools, list):
                tools = []
            if req.get("tool_choice") == "none":
                tools = []
            use_framed = bool(tools) or any(
                m.get("role") == "tool" or m.get("tool_calls") for m in history)
            if use_framed:
                document = {"prompt": self.server.render(history, tools=tools)}
            else:
                document = photon_render_request(self.server.render, history)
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
                parser = FramedParser() if use_framed else None
                def sink(piece):
                    if parser is None:
                        try:
                            sse({"id": cid, "object": "chat.completion.chunk", "created": created,
                                 "model": model,
                                 "choices": [{"index": 0, "delta": {"content": piece},
                                              "finish_reason": None}]})
                        except (BrokenPipeError, ConnectionResetError):
                            pass
                        return
                    for kind, payload in parser.feed(piece):
                        if kind == "text":
                            try:
                                sse({"id": cid, "object": "chat.completion.chunk",
                                     "created": created, "model": model,
                                     "choices": [{"index": 0, "delta": {"content": payload},
                                                  "finish_reason": None}]})
                            except (BrokenPipeError, ConnectionResetError):
                                pass
                out = self.server.worker.generate(document, max_tokens, temperature, top_p,
                                                  seed, sink, framed=use_framed)
                tool_calls = parser.tool_calls if parser is not None else []
                if tool_calls:
                    for idx, tc in enumerate(tool_calls):
                        sse({"id": cid, "object": "chat.completion.chunk", "created": created,
                             "model": model,
                             "choices": [{"index": 0,
                                          "delta": {"tool_calls": [{
                                              "index": idx, "id": tc["id"],
                                              "type": "function",
                                              "function": {"name": tc["name"],
                                                           "arguments": tc["arguments"]}}]},
                                          "finish_reason": None}]})
                    finish = "tool_calls"
                else:
                    finish = "stop"
                pt = out["prompt_tokens"] if isinstance(out["prompt_tokens"], int) else 0
                ct = len(out["tokens"]) if isinstance(out["tokens"], list) else 0
                sse({"id": cid, "object": "chat.completion.chunk", "created": created,
                     "model": model, "choices": [{"index": 0, "delta": {},
                                                  "finish_reason": finish}],
                     "usage": {"prompt_tokens": pt, "completion_tokens": ct,
                               "total_tokens": pt + ct}})
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except Exception as exc:
                self._error(500, str(exc), "server_error")
        else:
            try:
                out = self.server.worker.generate(document, max_tokens, temperature, top_p,
                                                  seed, framed=use_framed)
                text = out["text"]
                tool_calls = []
                if use_framed:
                    parser = FramedParser()
                    events = parser.feed(text)
                    text = parser.text
                    tool_calls = parser.tool_calls
                message = {"role": "assistant", "content": text if text else None}
                if tool_calls:
                    message["tool_calls"] = [{
                        "id": tc["id"], "type": "function",
                        "function": {"name": tc["name"], "arguments": tc["arguments"]}
                    } for tc in tool_calls]
                pt = out["prompt_tokens"] if isinstance(out["prompt_tokens"], int) else 0
                ct = len(out["tokens"]) if isinstance(out["tokens"], list) else 0
                self._send_json(200, {
                    "id": cid, "object": "chat.completion", "created": created,
                    "model": model,
                    "choices": [{"index": 0, "message": message,
                                 "finish_reason": "tool_calls" if tool_calls else "stop"}],
                    "usage": {"prompt_tokens": pt, "completion_tokens": ct,
                              "total_tokens": pt + ct}})
            except Exception as exc:
                self._error(500, str(exc), "server_error")


def photon_render_request(render, history):
    # Same span-probe helper as PHOTON's render_request, without importing its
    # hard-coded tools=[] renderer.
    text = render(history)
    if not getattr(render, "preserve_inkling", False):
        return {"prompt": text}
    last = next((i for i in range(len(history) - 1, -1, -1)
                 if history[i].get("role") == "user"), None)
    if last is None:
        return {"prompt": text}
    body = history[last].get("content", "")
    if not isinstance(body, str) or not body.strip():
        return {"prompt": text}
    nonce = uuid.uuid4().hex
    start, end = "PHOTON%sSTART" % nonce, "PHOTON%sEND" % nonce
    left = len(body) - len(body.lstrip())
    right = len(body.rstrip())
    probe_history = list(history)
    probe_history[last] = {**history[last],
                           "content": body[:left] + start + body[left:right] + end + body[right:]}
    try:
        probe = render(probe_history)
    except (TemplateError, ValueError, TypeError):
        return {"prompt": text}
    if probe.count(start) != 1 or probe.count(end) != 1:
        return {"prompt": text}
    before, marked = probe.split(start)
    middle, after = marked.split(end) if end in marked else ("", "")
    if not middle or before + middle + after != text:
        return {"prompt": text}
    return {"prompt": text,
            "header_user_bytes": [len(before.encode("utf-8")),
                                  len((before + middle).encode("utf-8"))]}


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
    config = bundle_mod.resolve(Path(os.path.expanduser(a.bundle)),
                                Path(os.path.expanduser(a.cache)), verify_cache=False)
    render = build_renderer(Path(os.path.expanduser(config["source"]["path"])))
    worker = Worker(os.path.expanduser(a.worker), config, a.context, a.threads, a.device)
    server = ThreadingHTTPServer((a.host, a.port), Handler)
    server.worker = worker
    server.render = render
    server.model_id = a.model
    server.threads = a.threads
    server.context = a.context
    server.default_max_tokens = a.default_max_tokens
    sys.stderr.write("photon-openai ready on http://%s:%d/v1 model=%s threads=%d context=%d tools=true\n" %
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
