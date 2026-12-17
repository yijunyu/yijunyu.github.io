#!/usr/bin/env python3
"""Round 62 harness edit: repeatable readiness probe for the m4mini host."""
import argparse
import json
import subprocess
import sys

HOST = "Yijuns-Mac-mini.local"
REMOTE = r'''
hostname
sw_vers -productVersion
uname -m
sysctl -n hw.memsize
sysctl -n machdep.cpu.brand_string
sysctl -n vm.swapusage
vm_stat
top -l 1 -n 0 -s 1 | grep -E "PhysMem|Load Avg" || true
df -k / | tail -1
ps ax -o pid,rss,comm | sort -nrk 2 | head -12
lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null | head -20
which llama-server 2>/dev/null || true
ls -d ~/llama.cpp*/build*/bin/llama-server ~/llama.cpp/build*/bin/llama-server 2>/dev/null || true
ls -d ~/models/* /Volumes/Data/models/* 2>/dev/null | grep -iE "qwen3-4b|qwen3.??-4b|qwen3" | head -20 || true
find ~/models /Volumes/Data/models -maxdepth 3 -iname "*qwen3-4b*" 2>/dev/null | head -20 || true
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--command")
    ap.add_argument("--out")
    a = ap.parse_args()
    cmd = ["ssh", "-o", "ConnectTimeout=4", "-o", "BatchMode=yes", HOST,
           a.command if a.command else REMOTE]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    rec = {"host": HOST, "command": a.command or "readiness", "rc": r.returncode,
           "stdout": r.stdout, "stderr": r.stderr[-1000:]}
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(rec, fh, indent=1)
    if not a.command:
        # compact derived summary when possible
        lines = r.stdout.splitlines()
        rec["summary_lines"] = [l for l in lines if ("PhysMem" in l or "Load Avg" in l or "vm.swapusage" in l
                              or l.strip().startswith(("llama-server", "/Users/", "/Volumes/Data/models", "PID")))]
    print(json.dumps(rec, indent=1) if a.command else json.dumps(rec, indent=1)[:12000])
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
