#!/usr/bin/env python3
"""Measure an antirez/ds4-model GGUF with ds4-bench through the campaign's gates.

Round 35 (2026-12-16): the catalogue had no instrument for the ds4 engine; the
V4.1 rows were taken by hand or through llama.cpp/llama-cli.  The official
DeepSeek-V4.1-Flash-1214 export hosted by antirez (deepseek-v4.1-flash-gguf,
MXFP4 experts, 1214 checkpoint) is a ds4 target, 467 GiB on disk with a 298.8 GB
active footprint against the m1u 103.08 GB wired limit, so it runs only through
ds4's `--ssd-streaming`.  This wrapper runs ds4-bench with the same gates as
nanobench.py: checkpoint size identity first, then the host gate, host state
and swap growth per run, and a CSV parsed row by row instead of a regex on a
rate line (ds4-bench prints one CSV row per context frontier).

Usage
-----
  python3 ds4bench.py --bin ~/ds4-upstream/ds4-bench \
      --checkpoint /Volumes/Data/ds4-1214-mxfp4/gguf/DeepSeek-V4.1-Flash-1214-MXFP4-experts.gguf \
      --prompt-file ~/ds4-upstream/speed-bench/promessi_sposi.txt \
      --ctx-start 4096 --ctx-max 4096 --gen-tokens 129 --external-ok \
      --csv /Volumes/Data/ds4-1214-mxfp4/ds4-bench.csv \
      --out flashrsi/local-mind-catalog/ds4bench-round35.json
"""
import argparse
import csv
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("lm_nanobench", os.path.join(HERE, "nanobench.py"))
if _spec is None or _spec.loader is None:
    raise RuntimeError("cannot load nanobench.py beside ds4bench.py")
nb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nb)


def parse_csv(path):
    rows = []
    try:
        fh = open(path, newline="")
    except OSError:
        return rows
    with fh:
        for row in csv.DictReader(fh):
            rec = {}
            for k, v in row.items():
                try:
                    rec[k] = int(v) if re.fullmatch(r"-?\d+", v or "") else float(v)
                except (TypeError, ValueError):
                    rec[k] = v
            rows.append(rec)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=os.path.expanduser("~/ds4-upstream/ds4-bench"))
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out", help="write the record as JSON here")
    ap.add_argument("--ctx-start", type=int, default=4096)
    ap.add_argument("--ctx-max", type=int, default=4096)
    ap.add_argument("--step-mul", type=int, default=2)
    ap.add_argument("--ctx-alloc", type=int, default=36864)
    ap.add_argument("--gen-tokens", type=int, default=129)
    ap.add_argument("--ssd-streaming", action="store_true")
    ap.add_argument("--external-ok", action="store_true",
                    help="allow weights on a /Volumes mount (record the measured disk speed)")
    ap.add_argument("--busy-host", action="store_true")
    ap.add_argument("--timeout", type=int, default=6 * 3600)
    a = ap.parse_args()

    # Gate 1: the weights (same GGUF size identity as nanobench.py).
    intact, shards = nb.checkpoint_intact(a.checkpoint)
    if not intact:
        print(json.dumps({"verdict": "refused", "reason": "GGUF failed the size identity",
                          "shards": shards}, indent=1))
        return 4
    mount = None
    try:
        line = subprocess.run(["df", "-P", a.checkpoint], capture_output=True, text=True,
                              check=True).stdout.strip().splitlines()[-1]
        mount = line.split(None, 5)[-1]
    except Exception as exc:
        mount = "df failed: %s" % exc
    if mount and mount.startswith("/Volumes/") and not a.external_ok:
        print(json.dumps({"verdict": "refused",
                          "reason": "weights on an external volume; pass --external-ok",
                          "mount": mount}, indent=1))
        return 5

    # Gate 2: the host.
    before = nb.host_state()
    busy = before.get("load_per_core", 0) > nb.LOAD_GATE
    if busy and not a.busy_host:
        print(json.dumps({"verdict": "refused",
                          "reason": "load/core %.2f > %.1f; pass --busy-host to take a floor"
                                    % (before.get("load_per_core", -1), nb.LOAD_GATE),
                          "host_before": before}, indent=1))
        return 2

    cmd = [a.bin, "-m", a.checkpoint, "--prompt-file", a.prompt_file,
           "--ctx-start", str(a.ctx_start), "--ctx-max", str(a.ctx_max),
           "--step-mul", str(a.step_mul), "--ctx-alloc", str(a.ctx_alloc),
           "--gen-tokens", str(a.gen_tokens), "--csv", a.csv]
    if a.ssd_streaming:
        cmd.append("--ssd-streaming")

    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=a.timeout)
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as exc:
        t_out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        t_err = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        rc, out, err = 124, t_out, t_err + "\nTIMEOUT"
    after = nb.host_state()
    seconds = round(time.time() - t0, 2)

    rows = parse_csv(a.csv) if os.path.exists(a.csv) else []
    engine_failed = rc != 0 or not rows or not any(r.get("prefill_tps") for r in rows)
    swap_growth = round((after.get("swap_used_gb") or 0) - (before.get("swap_used_gb") or 0), 3)
    if busy:
        label = "BUSY-HOST FLOOR: load/core %.2f, lower bound and not a rate" % before.get(
            "load_per_core", -1)
    elif swap_growth > 0.05:
        label = "MEMORY-PRESSURE FLOOR: swap grew %.2f GB during the run" % swap_growth
    else:
        label = "quiet host"

    rec = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "command": " ".join(shlex.quote(c) for c in cmd),
        "checkpoint": a.checkpoint,
        "shards": shards,
        "mount": mount,
        "seconds": seconds,
        "returncode": rc,
        "rows": rows,
        "host_before": before,
        "host_after": after,
        "host_busy": busy,
        "swap_growth_gb": swap_growth,
        "label": label,
        "verdict": "engine-failed" if engine_failed else "measured",
        "stdout_tail": out[-2000:],
        "stderr_tail": err[-4000:],
    }
    if a.out:
        try:
            with open(a.out, "w") as fh:
                fh.write(json.dumps(rec, indent=1) + "\n")
        except OSError as exc:
            print("ds4bench: cannot write --out %s: %s" % (a.out, exc), file=sys.stderr)
            return 6
    brief = {k: rec[k] for k in ("date", "command", "rows", "host_before", "host_after",
                                 "swap_growth_gb", "label", "verdict")}
    print(json.dumps(brief, indent=1))
    if engine_failed:
        print(err[-2000:], file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
