#!/usr/bin/env python3
"""Run an in-engine benchmark on a macOS host and decide whether its figure is
publishable on the Local Mind catalogue.

Why this exists
---------------
Duty 3 of the catalogue role says: do not take the Studio, and wait if
load/core > 1.0.  Rounds 24-29 kept meeting a loaded m1u, and the busy-host
caveat was written by hand into each row note.  A rate taken at load/core 3.9
is a FLOOR, not a rate, and nothing in the harness made that distinction
mechanical.  This wrapper does three things the hand method did not:

  1. it samples load/core, wired memory and swap BEFORE and AFTER every
     repetition, so the note can state what the host was doing;
  2. it reports the MEDIAN and the min/max spread over repetitions, never a
     mean, because the catalogue quotes medians with spreads;
  3. it REFUSES to print a publishable figure when load/core > 1.0 unless
     --busy-host is passed, and then labels the figure a busy-host floor.

It is engine-agnostic in shape: --cmd is a shell command template with {rep}
substituted, and --parse names a regex with named groups `decode` and/or
`prefill` in tok/s.  The built-in `nano` profile covers
nanoattention's `nano bench`.

Usage
-----
  python3 nanobench.py --profile nano --checkpoint DIR \
      --prompt-tokens 4096 --decode-tokens 129 --repeats 3 [--busy-host]
  python3 nanobench.py --cmd 'some-engine --bench' --parse '...' --repeats 5

Exit codes: 0 publishable, 2 refused on load, 3 the engine failed.
"""
import argparse
import json
import os
import re
import shlex
import statistics
import subprocess
import sys
import time

LOAD_GATE = 1.0  # load average per core; duty 3


def host_state():
    """Load per core, wired GB and swap used GB.  macOS only."""
    out = {}
    try:
        la = os.getloadavg()[0]
        ncpu = int(subprocess.run(["sysctl", "-n", "hw.ncpu"], capture_output=True,
                                  text=True, check=True).stdout.strip())
        out["load1"] = round(la, 2)
        out["ncpu"] = ncpu
        out["load_per_core"] = round(la / ncpu, 3)
    except Exception as exc:  # pragma: no cover
        out["load_error"] = str(exc)
    try:
        vm = subprocess.run(["vm_stat"], capture_output=True, text=True, check=True).stdout
        page = int(re.search(r"page size of (\d+) bytes", vm).group(1))
        wired = int(re.search(r"Pages wired down:\s+(\d+)", vm).group(1))
        out["wired_gb"] = round(wired * page / 1e9, 1)
    except Exception as exc:
        out["wired_error"] = str(exc)
    try:
        # vm.swapusage field 3 is TOTAL, not used.  Quote the raw line and
        # parse by name, never by position.
        raw = subprocess.run(["sysctl", "vm.swapusage"], capture_output=True,
                             text=True, check=True).stdout.strip()
        out["swapusage_raw"] = raw
        m = re.search(r"used\s*=\s*([\d.]+)M", raw)
        out["swap_used_gb"] = round(float(m.group(1)) / 1024, 3) if m else None
    except Exception as exc:
        out["swap_error"] = str(exc)
    return out


PROFILES = {
    # nanoattention: ./nano bench CKPT --prompt-tokens N --decode-tokens N --repeats 1
    # One repetition per process, so the page cache state of each run is visible.
    "nano": {
        "cmd": "{bin} bench {checkpoint} --prompt-tokens {prompt_tokens} "
               "--decode-tokens {decode_tokens} --repeats 1 --context {context}",
        # Accept either "decode 61.0 tok/s" or "decode: 61.0 tok/s" style output;
        # tighten once the engine's exact wording is known for a version.
        "parse": r"(?i)\b(?P<what>prefill|prompt|decode|generate)\b\D{0,24}(?P<rate>\d+(?:\.\d+)?)\s*(?:tok|t)/s",
    },
}


def run_once(cmd, timeout):
    t0 = time.time()
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return {
        "cmd": cmd,
        "seconds": round(time.time() - t0, 2),
        "returncode": p.returncode,
        "stdout": p.stdout,
        "stderr": p.stderr[-4000:],
    }


def rates(text, pattern):
    """Every (what, rate) pair the engine printed, keyed to prefill/decode."""
    found = {"prefill": [], "decode": []}
    for m in re.finditer(pattern, text):
        what = m.group("what").lower()
        key = "prefill" if what in ("prefill", "prompt") else "decode"
        found[key].append(float(m.group("rate")))
    return found


def summarise(values):
    if not values:
        return None
    return {
        "n": len(values),
        "median": round(statistics.median(values), 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "spread_pct": round(100 * (max(values) - min(values)) / statistics.median(values), 1),
        "all": values,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", choices=sorted(PROFILES))
    ap.add_argument("--bin", default="nano")
    ap.add_argument("--checkpoint")
    ap.add_argument("--prompt-tokens", type=int, default=4096)
    ap.add_argument("--decode-tokens", type=int, default=129,
                    help="the catalogue quotes decode at 129 generated tokens")
    ap.add_argument("--context", type=int, default=8192)
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--cmd", help="shell command template; overrides --profile")
    ap.add_argument("--parse", help="regex with named groups what/rate")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--busy-host", action="store_true",
                    help="acknowledge load/core > 1.0; the figure is then labelled a floor")
    ap.add_argument("--out", help="write the record as JSON here")
    a = ap.parse_args()

    prof = PROFILES.get(a.profile, {})
    tmpl = a.cmd or prof.get("cmd")
    pattern = a.parse or prof.get("parse")
    if not tmpl or not pattern:
        ap.error("need --cmd and --parse, or a --profile that supplies both")

    before = host_state()
    busy = before.get("load_per_core", 0) > LOAD_GATE
    if busy and not a.busy_host:
        print(json.dumps({"verdict": "refused",
                          "reason": "load/core %.2f > %.1f; pass --busy-host to take a floor"
                                    % (before.get("load_per_core", -1), LOAD_GATE),
                          "host_before": before}, indent=1))
        return 2

    cmd = tmpl.format(bin=shlex.quote(a.bin),
                      checkpoint=shlex.quote(a.checkpoint or ""),
                      prompt_tokens=a.prompt_tokens,
                      decode_tokens=a.decode_tokens,
                      context=a.context)

    reps, dec, pre = [], [], []
    for i in range(a.repeats):
        r = run_once(cmd, a.timeout)
        r["rep"] = i + 1
        r["host"] = host_state()
        got = rates(r["stdout"] + "\n" + r["stderr"], pattern)
        r["rates"] = got
        dec += got["decode"]
        pre += got["prefill"]
        reps.append(r)
        if r["returncode"] != 0:
            break

    after = host_state()
    failed = any(r["returncode"] != 0 for r in reps)
    rec = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "command": cmd,
        "repeats_requested": a.repeats,
        "decode": summarise(dec),
        "prefill": summarise(pre),
        "decode_tokens": a.decode_tokens,
        "prompt_tokens": a.prompt_tokens,
        "host_before": before,
        "host_after": after,
        "host_busy": busy,
        "label": ("BUSY-HOST FLOOR: load/core %.2f, this is a lower bound and not a rate"
                  % before.get("load_per_core", -1)) if busy else "quiet host",
        "verdict": "engine-failed" if failed else "measured",
        "reps": reps,
    }
    text = json.dumps(rec, indent=1)
    if a.out:
        with open(a.out, "w") as fh:
            fh.write(text + "\n")
    # Keep the terminal readable; the full record goes to --out.
    brief = {k: rec[k] for k in ("date", "command", "decode", "prefill", "host_before",
                                 "host_after", "label", "verdict")}
    print(json.dumps(brief, indent=1))
    if failed:
        print("--- last stderr ---", file=sys.stderr)
        print(reps[-1]["stderr"], file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
