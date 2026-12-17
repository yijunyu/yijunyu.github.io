#!/usr/bin/env python3
"""Round 43 harness edit: the catalogue's own streaming tool-call and 17x23 probe.

Runs the two checks the home page's "Our checks" column records against an
OpenAI-compatible server (llama-server, mlx-lm server, ds4-server, ...):

  1. greedy 17x23 answer: POST /v1/chat/completions asking "What is 17*23?
     Reply with only the number." and require 391 to appear in the content.
  2. streaming tool call: POST a stream:true chat completion carrying one
     get_weather tool declaration and a request for Paris weather; parse every
     SSE data line for delta.tool_calls and require a reconstructed call named
     get_weather whose arguments parse as JSON with a non-empty city argument.

Writes a JSON record with pass/fail, the parsed call and raw response tails.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request


def post(url, payload, key, timeout, stream=False):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + (key or "local"),
    })
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:2000]
        raise RuntimeError("HTTP %s: %s" % (exc.code, body)) from exc
    if not stream:
        try:
            body = resp.read().decode("utf-8", "replace")
        finally:
            resp.close()
        return json.loads(body)
    return resp


def check_17x23(base, model, key, timeout, max_tokens=128, extra=None):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "What is 17*23? Reply with only the number."}],
        "max_tokens": max_tokens,
        "temperature": 0,
        "seed": 42,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if extra:
        payload.update(extra)
    try:
        r = post(base + "/v1/chat/completions", payload, key, timeout)
    except Exception as exc:
        return {"pass": False, "answer": None, "error": str(exc)}
    try:
        msg = r["choices"][0]["message"]
        finish = r["choices"][0].get("finish_reason")
        text = (msg.get("content") or "").strip()
        reasoning = (msg.get("reasoning_content") or "").strip()
    except Exception as exc:
        return {"pass": False, "answer": None, "error": "bad response: %s" % exc, "raw": r}
    ok = "391" in text
    return {"pass": ok, "answer": text[:200], "reasoning_present": bool(reasoning),
            "finish_reason": finish, "model": r.get("model"), "id": r.get("id"),
            "system_fingerprint": r.get("system_fingerprint"), "usage": r.get("usage")}


def check_tool_stream(base, model, key, timeout, tool_choice="auto", extra=None):
    payload = {
        "model": model,
        "stream": True,
        "max_tokens": 256,
        "temperature": 0,
        "seed": 42,
        "messages": [{"role": "user",
                      "content": "You must call the get_weather tool. What is the weather in Paris? Call get_weather with city Paris."}],
        "tool_choice": tool_choice,
        "tools": [{
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get the current weather for a city.",
                "parameters": {
                    "type": "object",
                    "properties": {"city": {"type": "string"}},
                    "required": ["city"],
                },
            },
        }],
        "chat_template_kwargs": {"enable_thinking": False},
    }
    if extra:
        payload.update(extra)
    try:
        resp = post(base + "/v1/chat/completions", payload, key, timeout, stream=True)
    except Exception as exc:
        return {"pass": False, "calls": [], "error": str(exc)}
    calls = {}
    content_parts = []
    raw_lines = []
    model_id = None
    finish = None
    fingerprint = None
    usage = None
    try:
        while True:
            line = resp.readline()
            if not line:
                break
            s = line.decode("utf-8", "replace").strip()
            if not s:
                continue
            if len(raw_lines) < 40:
                raw_lines.append(s[:300])
            if not s.startswith("data:"):
                continue
            data = s[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
            except ValueError:
                continue
            if obj.get("model"):
                model_id = obj.get("model")
            if obj.get("system_fingerprint"):
                fingerprint = obj.get("system_fingerprint")
            if obj.get("usage"):
                usage = obj.get("usage")
            for ch in obj.get("choices", []):
                if ch.get("finish_reason"):
                    finish = ch.get("finish_reason")
                delta = ch.get("delta") or {}
                if delta.get("content"):
                    content_parts.append(delta["content"])
                for tc in delta.get("tool_calls") or []:
                    idx = tc.get("index", 0)
                    cur = calls.setdefault(idx, {"id": None, "name": "", "arguments": ""})
                    if tc.get("id"):
                        cur["id"] = tc["id"]
                    fn = tc.get("function") or {}
                    if fn.get("name"):
                        cur["name"] += fn["name"]
                    if fn.get("arguments"):
                        cur["arguments"] += fn["arguments"]
    finally:
        resp.close()
    parsed = []
    ok = False
    for idx in sorted(calls):
        c = calls[idx]
        args = None
        try:
            args = json.loads(c["arguments"]) if c["arguments"] else None
        except ValueError:
            args = None
        valid = bool(c["name"] == "get_weather" and isinstance(args, dict) and args.get("city"))
        ok = ok or valid
        parsed.append({"name": c["name"], "arguments": c["arguments"][:300], "parsed": args, "valid": valid})
    return {"pass": ok, "calls": parsed, "content": "".join(content_parts)[:300],
            "model": model_id, "finish_reason": finish,
            "system_fingerprint": fingerprint, "usage": usage, "raw_tail": raw_lines}


def host_state():
    out = {}
    try:
        import os
        out["load1"] = round(os.getloadavg()[0], 2)
    except Exception:
        pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8023")
    ap.add_argument("--model", default="Qwen3-8B")
    ap.add_argument("--api-key", default="local")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--max-tokens", type=int, default=128,
                    help="output budget for the 17x23 probe")
    ap.add_argument("--tool-choice", choices=("auto", "required", "none"), default="auto")
    ap.add_argument("--extra-json", default="{}", help="JSON object merged into both request payloads")
    ap.add_argument("--out")
    ap.add_argument("--note", default=None, help="free-text condition note recorded in the output")
    a = ap.parse_args()
    base = a.url.rstrip("/")
    try:
        extra = json.loads(a.extra_json or "{}")
    except ValueError as exc:
        print("toolprobe: bad --extra-json: %s" % exc, file=sys.stderr)
        return 2
    if not isinstance(extra, dict):
        print("toolprobe: --extra-json must be an object", file=sys.stderr)
        return 2
    started = time.time()
    before = host_state()
    t1 = time.time()
    r1 = check_17x23(base, a.model, a.api_key, a.timeout, a.max_tokens, extra)
    t2 = time.time()
    r2 = check_tool_stream(base, a.model, a.api_key, a.timeout, a.tool_choice, extra)
    t3 = time.time()
    rec = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "url": base,
        "model": a.model,
        "seed": 42,
        "check_17x23": r1,
        "tool_call": r2,
        "check_17x23_seconds": round(t2 - t1, 2),
        "tool_call_seconds": round(t3 - t2, 2),
        "seconds": round(time.time() - started, 2),
        "host_before": before,
        "host_after": host_state(),
        "note": a.note,
    }
    if a.out:
        try:
            with open(a.out, "w") as fh:
                fh.write(json.dumps(rec, indent=1) + "\n")
        except OSError as exc:
            print("toolprobe: cannot write %s: %s" % (a.out, exc), file=sys.stderr)
            return 6
    print(json.dumps(rec, indent=1))
    return 0 if (r1.get("pass") and r2.get("pass")) else 1


if __name__ == "__main__":
    sys.exit(main())
