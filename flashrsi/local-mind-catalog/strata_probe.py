#!/usr/bin/env python3
"""Round 57 harness edit: bounded Strata launch attempt for swift IQ3_S."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

EXE = os.path.expanduser("~/.local/bin/strata")


def disk_used(path):
    try:
        return shutil.disk_usage(path).used
    except OSError:
        return None


def models(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/v1/models" % port, timeout=2) as r:
            return json.load(r)
    except Exception as exc:
        return {"error": str(exc)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--seconds", type=int, default=45)
    ap.add_argument("--family", default="qwen")
    ap.add_argument("--model", default="IQ3_S")
    ap.add_argument("--context", type=int, default=8192)
    ap.add_argument("--model-path")
    ap.add_argument("--preset")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.exists(EXE):
        print("strata_probe: strata CLI not found", file=sys.stderr)
        return 2
    data = "/Volumes/Data/models/hy4-flash"
    before = disk_used(data)
    install_rec = None
    if a.install:
        icmd = [EXE, "install", "--family", a.family, "--model", a.model,
                "--context", str(a.context), "--vision", "no", "--no-start", "--yes"]
        it0 = time.time()
        ir = subprocess.run(icmd, capture_output=True, text=True, timeout=7200)
        install_rec = {
            "cmd": " ".join(icmd),
            "returncode": ir.returncode,
            "seconds": round(time.time() - it0, 1),
            "stdout_tail": (ir.stdout or "")[-2000:],
            "stderr_tail": (ir.stderr or "")[-1000:],
        }
        if ir.returncode != 0:
            rec = {"install": install_rec, "launch_skipped": True}
            if a.out:
                with open(a.out, "w") as fh:
                    json.dump(rec, fh, indent=1)
            print(json.dumps(rec, indent=1))
            return 1
    cmd = [EXE, "launch", "--family", a.family, "--model", a.model,
           "--context", str(a.context), "--vision", "off", "--tune", "skip",
           "--access", "local", "--port", str(a.port), "--mtp", "off",
           "--no-tui", "--yes", "--output", "json"]
    if a.model_path:
        cmd += ["--model-path", a.model_path]
    if a.preset:
        cmd += ["--save-preset", a.preset]
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    timed_out = False
    try:
        out, err = proc.communicate(timeout=a.seconds)
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        try:
            out, err = proc.communicate(timeout=5)
        except Exception:
            out, err = "", ""
        rc = -9
    after = disk_used(data)
    time.sleep(2)
    m = models(a.port)
    rec = {
        "install": install_rec,
        "cmd": " ".join(cmd),
        "returncode": rc,
        "timed_out": timed_out,
        "seconds": round(time.time() - t0, 2),
        "stdout_tail": (out or "")[-2000:],
        "stderr_tail": (err or "")[-2000:],
        "disk_delta_gb": None if before is None or after is None else round((after - before) / 1e9, 2),
        "models": m,
    }
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(rec, fh, indent=1)
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
