#!/usr/bin/env python3
"""Round 56 harness edit: executable re-probe of the PLAN.md obstacle cells."""
import json
import os
import socket
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def m2max():
    try:
        s = socket.create_connection(("127.0.0.1", 2223), timeout=2)
        s.close()
        return True
    except OSError as exc:
        return "unreachable: %s" % exc


def ssh_check(host, remote="true", port=None, user=None):
    try:
        cmd = ["ssh", "-o", "ConnectTimeout=3", "-o", "BatchMode=yes"]
        if port:
            cmd += ["-p", str(port)]
        if user:
            cmd += ["-o", "User=%s" % user]
        cmd += [host, remote]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=12)
        return {"host": host, "rc": r.returncode,
                "stdout": (r.stdout or "").strip()[-300:],
                "stderr": (r.stderr or "").strip()[-200:]}
    except Exception as exc:
        return {"host": host, "error": str(exc)}


def discovery():
    known = set()
    try:
        with open(os.path.join(HERE, "candidates-2026-12-17.json")) as fh:
            known = {c["id"] for c in json.load(fh)["candidates"]}
    except (OSError, ValueError) as exc:
        return {"error": str(exc)}
    seen = {}
    for url in (
        "https://huggingface.co/api/models?pipeline_tag=text-generation&sort=trendingScore&direction=-1&limit=60",
        "https://huggingface.co/api/models?sort=likes&direction=-1&limit=60",
        "https://huggingface.co/api/models?sort=createdAt&direction=-1&limit=100",
        "https://huggingface.co/api/models?pipeline_tag=image-text-to-text&sort=trendingScore&direction=-1&limit=60",
    ):
        try:
            for m in json.load(urllib.request.urlopen(url, timeout=20)):
                seen[m["id"]] = m
        except Exception:
            continue
    hits = []
    for mid, m in seen.items():
        if mid in known:
            continue
        cr = (m.get("createdAt") or "")[:10]
        likes = m.get("likes") or 0
        dl = m.get("downloads") or 0
        if cr >= "2026-12-16" and (likes >= 150 or dl >= 100000):
            hits.append({"id": mid, "created": cr, "likes": likes, "downloads": dl,
                         "pipeline": m.get("pipeline_tag")})
    hits.sort(key=lambda h: (-h["likes"], h["id"]))
    return hits


def artifact():
    out = []
    for root in ("/Volumes/Data", "/Users/yijun/models"):
        try:
            r = subprocess.run(["find", root, "-maxdepth", "4", "-iname", "*Qwen3.8-Flash-Next*"],
                               capture_output=True, text=True, timeout=30)
            for line in r.stdout.splitlines():
                if "GSQ-RCO-IQ3_S" in line:
                    out.append(line)
        except Exception:
            continue
    return sorted(set(out))


def strata_plan():
    exe = os.path.expanduser("~/.local/bin/strata")
    if not os.path.exists(exe):
        return {"error": "strata not found"}
    try:
        r = subprocess.run([exe, "launch", "--family", "swift", "--model", "IQ3_S",
                            "--context", "8192", "--port", "8090", "--access", "local",
                            "--no-tui", "--plan", "--output", "json"],
                           capture_output=True, text=True, timeout=30)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            return {"rc": r.returncode, "stdout": r.stdout[-500:], "stderr": r.stderr[-500:]}
    except Exception as exc:
        return {"error": str(exc)}


def main():
    discovery_hits = discovery()
    rec = {"note_mac_alias": "~/.ssh/config Host mac = localhost:2223, not the M2 Max laptop",
           "m2max_tcp_2223": m2max(),
           "m2max_ssh_mac3": ssh_check("127.0.0.1", "hostname; sw_vers -productVersion; uname -m; sysctl -n hw.memsize; sysctl -n machdep.cpu.brand_string", port=2333, user="yijunyu"),
           "m2max_note": "mac-3 is the M2 Max laptop at localhost:2333 as user yijunyu (~/.ssh/config Host mac=localhost:2223 is a different alias)",
           "m2max_hostname": ssh_check("127.0.0.1", "hostname", port=2333, user="yijunyu"),
           "m4mini_ssh": ssh_check("Yijuns-Mac-mini.local"),
           "m4mini_service": ssh_check("Yijuns-Mac-mini.local", "lsof -nP -iTCP:8030 -sTCP:LISTEN 2>/dev/null | tail -2; ps ax -o pid,rss,command | grep '[l]lama-server' | head -2 | cut -c1-140"),
           "new_qualifying_upstream_count": len(discovery_hits) if isinstance(discovery_hits, list) else None,
           "new_qualifying_upstream": discovery_hits,
           "qwen38_gsq_rco_iq3s_local": artifact(),
           "strata_swift_iq3_s_plan": strata_plan()}
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
