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
    ap.add_argument("--proc", type=int)
    ap.add_argument("--find-qwen34b", action="store_true")
    ap.add_argument("--stop-inkling", action="store_true")
    ap.add_argument("--restore-inkling", action="store_true")
    ap.add_argument("--list-services", action="store_true")
    ap.add_argument("--resident-service", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.list_services:
        a.command = "ps ax -o pid,rss,comm | sort -nrk 2 | head -12; echo ---; lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null | head -30"
    if a.resident_service:
        a.command = ("ps ax -o pid,rss,etime,command | grep '[l]lama-server' | head -4; "
                     "echo ---PORTS; lsof -nP -iTCP -sTCP:LISTEN 2>/dev/null | grep -E '8030|8191' || true; "
                     "echo ---HEALTH; curl -s --max-time 4 http://127.0.0.1:8030/v1/models | head -c 500")
    if a.stop_inkling:
        a.command = "launchctl bootout gui/$(id -u)/com.local.inkling2-mini 2>&1 || true; sleep 3; lsof -nP -iTCP:8030 -sTCP:LISTEN 2>/dev/null | tail -2; pgrep -fl llama-server || echo no-llama-server"
    if a.restore_inkling:
        a.command = ("launchctl bootstrap gui/$(id -u) /Users/yijun/Library/LaunchAgents/com.local.inkling2-mini.plist 2>&1 || true; sleep 6; "
                     "launchctl print gui/$(id -u)/com.local.inkling2-mini 2>&1 | grep -E 'state =|pid =' | head -5; "
                     "lsof -nP -iTCP:8030 -sTCP:LISTEN 2>/dev/null | tail -2; "
                     "ps ax -o pid,rss,command | grep '[l]lama-server' | head -2 | cut -c1-140")
    if a.proc:
        a.command = ("ps -ww -p %d -o pid,ppid,command=; echo ---PPID---; "
                     "ps -ww -p $(ps -p %d -o ppid= | tr -d ' ') -o pid,ppid,command=; echo ---LAUNCHD---; "
                     "launchctl list 2>/dev/null | grep -iE 'llama|inkling|ds4' || true") % (a.proc, a.proc)
    if a.find_qwen34b:
        a.command = ("ls -l ~/inkling2/bin/llama-server 2>/dev/null; "
                     "for d in ~/models /Volumes/Data/models ~ /tmp; do "
                     "find \"$d\" -maxdepth 4 \\( -iname '*Qwen3-4B*' -o -iname '*qwen3-4b*' \) 2>/dev/null | head -30; done; "
                     "for b in ~/llama.cpp*/build*/bin/llama-server ~/llama.cpp/build*/bin/llama-server "
                     "~/inkling2/bin/llama-server /opt/homebrew/bin/llama-server /usr/local/bin/llama-server; do "
                     "ls -l $b 2>/dev/null; done | head -20")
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
