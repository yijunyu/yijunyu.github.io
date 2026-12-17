#!/usr/bin/env python3
"""Round 65 harness edit: repeatable readiness probe for the m2max laptop at ssh -p 2333 mac-3."""
import argparse
import json
import subprocess
import sys

HOST = "127.0.0.1"
PORT = "2333"
USER = "yijunyu"
REMOTE = r'''
hostname
sw_vers -productVersion
uname -m
sysctl -n hw.memsize
sysctl -n machdep.cpu.brand_string
sysctl -n vm.swapusage
top -l 1 -n 0 -s 1 | grep -E "PhysMem|Load Avg" || true
df -k / | tail -1
ps ax -o pid,rss,comm | sort -nrk 2 | head -12
lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null | head -25
ls -la ~/models 2>/dev/null | head -30
find ~/models /Volumes/Data/models -maxdepth 3 -iname "*.gguf" 2>/dev/null | head -40
ls -l ~/llama.cpp*/build*/bin/llama-server ~/llama.cpp/build*/bin/llama-server /opt/homebrew/bin/llama-server /usr/local/bin/llama-server 2>/dev/null | head -10
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--command")
    ap.add_argument("--port", default=PORT)
    ap.add_argument("--find-picks", action="store_true")
    ap.add_argument("--free-disk", action="store_true")
    ap.add_argument("--mem", action="store_true")
    ap.add_argument("--close-user-apps", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.find_picks:
        a.command = ("ls -l ~/models/muse ~/models/*/*muse* ~/models/laguna ~/models/*/*laguna* 2>/dev/null; "
                     "ls -l ~/llama.cpp/build/bin/llama-server 2>/dev/null; "
                     "df -h / | tail -1; top -l 1 -n 0 -s 1 | grep PhysMem")
    if a.free_disk:
        a.command = "df -k / | tail -1; top -l 1 -n 0 -s 1 | grep PhysMem; ls -l ~/models/Qwen3-4B-Q4_K_M.gguf ~/models/minicpm/MiniCPM-V-4_7-35B-A3B-Q4_K_M.gguf 2>/dev/null"
    if a.mem:
        a.command = "top -l 1 -n 0 -s 1 | grep PhysMem; ps ax -o pid,rss,comm | sort -nrk 2 | head -12"
    if a.close_user_apps:
        a.command = (
            "osascript -e 'quit app \"Safari\"' 2>/dev/null || true; "
            "osascript -e 'quit app \"Microsoft Outlook\"' 2>/dev/null || true; "
            "osascript -e 'quit app \"iTerm2\"' 2>/dev/null || true; "
            "osascript -e 'quit app \"WeChat\"' 2>/dev/null || true; "
            "osascript -e 'quit app \"Dropbox\"' 2>/dev/null || true; "
            "sleep 4; "
            "pkill -f 'com.apple.WebKit.WebContent' 2>/dev/null || true; "
            "pkill -f 'com.apple.WebKit.GPU' 2>/dev/null || true; "
            "sleep 2; top -l 1 -n 0 -s 1 | grep PhysMem; "
            "ps ax -o pid,rss,comm | sort -nrk 2 | head -10"
        )
    cmd = ["ssh", "-p", str(a.port), "-o", "ConnectTimeout=4", "-o", "BatchMode=yes",
           "-o", "User=" + USER, HOST, a.command if a.command else REMOTE]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    rec = {"host": "localhost", "user": USER, "port": a.port, "command": a.command or "readiness",
           "rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr[-1000:]}
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(rec, fh, indent=1)
    print(json.dumps(rec, indent=1)[:15000])
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
