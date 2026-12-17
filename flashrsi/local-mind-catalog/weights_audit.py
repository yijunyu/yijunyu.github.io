#!/usr/bin/env python3
"""Round 42 harness edit: audit the internal-disk benchmark weight set.

Duty 4 says a weight moves only after checking the launchd plists, the running
processes and lsof on the file. kpi.py reported one aggregate number (46.9 GB)
with no per-file holder status. This script lists every file over 100 MB under
the same four paths kpi.py counts, with its size, whether any process holds it
open (lsof), whether it is a symlink, and the total.
"""
import json
import os
import subprocess
import sys

PATHS = ["~/models", "~/.cache/huggingface", "~/.cache/tqllm", "~/.ollama/models"]


def holders(path):
    try:
        p = subprocess.run(["lsof", "-t", "--", path], capture_output=True, text=True, timeout=20)
        pids = [x for x in p.stdout.split() if x.strip()]
        return sorted(set(pids))
    except Exception:
        return []


def main():
    entries = []
    total = 0
    for base in PATHS:
        base = os.path.expanduser(base)
        if not os.path.exists(base):
            continue
        try:
            out = subprocess.run(["find", base, "-type", "f", "-size", "+100M"],
                                 capture_output=True, text=True, check=True).stdout.split()
        except Exception as exc:
            print("weights_audit: find %s: %s" % (base, exc), file=sys.stderr)
            continue
        for f in out:
            try:
                size = os.path.getsize(f)
            except OSError:
                continue
            if os.path.islink(f):
                continue
            pids = holders(f)
            resolved = os.path.realpath(f)
            entries.append({"path": f, "size_gb": round(size / 1e9, 2),
                            "open_by": pids, "resolved": resolved})
            total += size
    entries.sort(key=lambda e: -e["size_gb"])
    linked = []
    for base0 in PATHS:
        base0 = os.path.expanduser(base0)
        if not os.path.exists(base0):
            continue
        try:
            out = subprocess.run(["find", base0, "-type", "l"], capture_output=True,
                                 text=True, check=True).stdout.split()
        except Exception:
            continue
        for link in out:
            try:
                target = os.path.realpath(link)
                if not target.startswith("/Volumes/Data/"):
                    continue
                if not os.path.exists(target) or os.path.islink(target):
                    continue
                size = os.path.getsize(target)
                if size <= 100 * 1024 * 1024:
                    continue
                linked.append({"link": link, "target": target,
                               "size_gb": round(size / 1e9, 2)})
            except OSError:
                continue
    linked.sort(key=lambda e: -e["size_gb"])
    ext_total = sum(int(round(e["size_gb"] * 1e9)) for e in linked)
    print(json.dumps({"files": entries, "total_gb": round(total / 1e9, 1),
                      "external_count": len(linked),
                      "external_total_gb": round(ext_total / 1e9, 1),
                      "external_symlinks": linked}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
