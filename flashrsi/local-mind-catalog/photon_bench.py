#!/usr/bin/env python3
"""Round 42 harness edit: benchmark a .photon bundle through the Shino Engine
worker protocol (PHOTON Rebuilt, kiyo2010) and record its own timing fields.

Uses the repo's own Python entry points (bundle.resolve, photon.chat_template,
photon.render_request) and drives `.build/photon-core` (CPU) or
`.build/photon-core-metal` (Metal) the same way `shino-engine chat` does, but
keeps the worker's result JSON instead of streaming only text: prompt_tokens,
prefill_seconds, first_seconds, decode_seconds, tokens.  One worker process
handles the repetitions, so model load happens once and every repetition is
its own fresh Session.

Run with the photon venv python:
  ~/.venvs/photon/bin/python photon_bench.py --bundle ... --worker ... \
      --device cpu|gpu --threads 16 --max-tokens 129 --runs 3 \
      --long-file speed-bench/promessi_sposi.txt --out record.json
"""
import argparse
import importlib
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

PHOTON_REPO = os.path.expanduser("~/PHOTON-Rebuilt")
sys.path.insert(0, PHOTON_REPO)


def load_photon_modules():
    try:
        return importlib.import_module("bundle"), importlib.import_module("photon")
    except Exception as exc:
        print("photon_bench: cannot import PHOTON Rebuilt modules from %s: %s"
              % (PHOTON_REPO, exc), file=sys.stderr)
        return None, None


def host_state():
    out = {}
    try:
        ncpu = int(subprocess.run(["sysctl", "-n", "hw.ncpu"], capture_output=True,
                                  text=True, check=True).stdout.strip())
        out["load1"] = round(os.getloadavg()[0], 2)
        out["ncpu"] = ncpu
        out["load_per_core"] = round(out["load1"] / ncpu, 3)
    except Exception as exc:
        out["load_error"] = str(exc)
    try:
        raw = subprocess.run(["sysctl", "vm.swapusage"], capture_output=True,
                             text=True, check=True).stdout.strip()
        out["swapusage_raw"] = raw
        out["swap_used_gb"] = round(float(raw.split("used = ")[1].split("M")[0]) / 1024, 3)
    except Exception as exc:
        out["swap_error"] = str(exc)
    return out


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def parse_json_line(raw):
    try:
        if not raw:
            return {}
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        result = json.loads(raw)
        return result if isinstance(result, dict) else {}
    except (TypeError, ValueError):
        return {}


class Worker:
    def __init__(self, worker, config, context, threads, device):
        cmd = [str(worker), "serve-internal", str(context), str(threads), device]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
        if proc.stdin is None or proc.stdout is None:
            raise RuntimeError("worker pipes unavailable")
        self.proc = proc
        self.stdin = proc.stdin
        self.stdout = proc.stdout
        self.stdin.write((json.dumps(config, ensure_ascii=False) + "\n").encode("utf-8"))
        self.stdin.flush()
        ready = parse_json_line(self.stdout.readline())
        if not ready.get("ready"):
            raise RuntimeError("Shino worker did not become ready: %r" % (ready,))
        self.ready = ready

    def generate(self, document, max_tokens):
        req = {**document, "budget": max_tokens, "stream": True,
               "temperature": 0, "top_p": 1, "seed": 42}
        self.stdin.write((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
        self.stdin.flush()
        for raw in self.stdout:
            result = parse_json_line(raw)
            if "piece" in result:
                self.stdin.write(b"continue\n")
                self.stdin.flush()
            elif "error" in result:
                raise RuntimeError(str(result.get("error")))
            elif "tokens" in result:
                return result
        raise RuntimeError("worker exited during generation")

    def close(self):
        try:
            self.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def summarise(xs):
    if not xs:
        return None
    return {"n": len(xs), "median": round(statistics.median(xs), 2),
            "min": round(min(xs), 2), "max": round(max(xs), 2),
            "spread_pct": round(100 * (max(xs) - min(xs)) / statistics.median(xs), 1),
            "all": [round(x, 2) for x in xs]}


def measure(worker, photon_mod, render, text, max_tokens, runs):
    document = photon_mod.render_request(render, [{"role": "user", "content": text}])
    reps = []
    for i in range(runs):
        t0 = time.time()
        r = worker.generate(document, max_tokens)
        wall = time.time() - t0
        pt = to_int(r.get("prompt_tokens", 0))
        gen = len(r.get("tokens", []))
        pre = to_float(r.get("prefill_seconds", 0.0))
        dec = to_float(r.get("decode_seconds", 0.0))
        rep = {
            "rep": i + 1,
            "prompt_tokens": pt,
            "generated_tokens": gen,
            "prefill_seconds": round(pre, 3),
            "first_seconds": round(to_float(r.get("first_seconds", 0.0)), 3),
            "decode_seconds": round(dec, 3),
            "total_seconds": round(to_float(r.get("total_seconds", 0.0)), 3),
            "wall_seconds": round(wall, 3),
            "prefill_tps": round(pt / pre, 1) if pre > 0 else None,
            "decode_tps": round((gen - 1) / dec, 2) if gen > 1 and dec > 0 else None,
            "token_ids": r.get("tokens", []),
        }
        for k in ("lookup_drafted", "lookup_accepted", "lookup_verify_batches",
                  "mtp_drafted", "mtp_accepted", "mtp_verify_batches"):
            if k in r:
                rep[k] = r[k]
        reps.append(rep)
    return reps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--worker", required=True)
    ap.add_argument("--device", choices=("cpu", "gpu"), default="cpu")
    ap.add_argument("--threads", type=int, default=16)
    ap.add_argument("--context", type=int, default=65536)
    ap.add_argument("--max-tokens", type=int, default=129)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--short-prompt",
                    default="Explain in two sentences why the sky is blue.")
    ap.add_argument("--long-file", help="text file for the long-prompt prefill measurement")
    ap.add_argument("--long-chars", type=int, default=22000)
    ap.add_argument("--long-max-tokens", type=int, default=1)
    ap.add_argument("--cache", default=os.path.expanduser("~/PHOTON-Rebuilt/.photon/bundles"))
    ap.add_argument("--out")
    a = ap.parse_args()

    bundle_mod, photon = load_photon_modules()
    if bundle_mod is None or photon is None:
        return 4
    before = host_state()
    config = bundle_mod.resolve(Path(a.bundle), Path(a.cache), verify_cache=False)
    render = photon.chat_template(Path(config["source"]["path"]))
    t_load = time.time()
    worker = Worker(a.worker, config, a.context, a.threads, a.device)
    load_seconds = round(time.time() - t_load, 1)
    try:
        short = measure(worker, photon, render, a.short_prompt, a.max_tokens, a.runs)
        long = None
        if a.long_file:
            try:
                with open(a.long_file, "r", errors="replace") as fh:
                    text = fh.read(a.long_chars)
            except OSError as exc:
                print("photon_bench: cannot read %s: %s" % (a.long_file, exc), file=sys.stderr)
                return 5
            long = measure(worker, photon, render, text, a.long_max_tokens, a.runs)
    finally:
        worker.close()
    after = host_state()
    rec = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "bundle": a.bundle,
        "worker": a.worker,
        "device": a.device,
        "threads": a.threads,
        "context": a.context,
        "load_seconds": load_seconds,
        "ready": worker.ready,
        "short_prompt": {"max_tokens": a.max_tokens, "reps": short,
                         "decode": summarise([r["decode_tps"] for r in short if r["decode_tps"]]),
                         "prefill": summarise([r["prefill_tps"] for r in short if r["prefill_tps"]])},
        "long_prompt": None,
        "host_before": before,
        "host_after": after,
        "swap_growth_gb": round((after.get("swap_used_gb") or 0) - (before.get("swap_used_gb") or 0), 3),
    }
    if long is not None:
        rec["long_prompt"] = {"max_tokens": a.long_max_tokens, "chars": a.long_chars, "reps": long,
                              "prefill": summarise([r["prefill_tps"] for r in long if r["prefill_tps"]]),
                              "first_seconds": summarise([r["first_seconds"] for r in long])}
    if a.out:
        try:
            with open(a.out, "w") as fh:
                fh.write(json.dumps(rec, indent=1) + "\n")
        except OSError as exc:
            print("photon_bench: cannot write %s: %s" % (a.out, exc), file=sys.stderr)
            return 6
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
