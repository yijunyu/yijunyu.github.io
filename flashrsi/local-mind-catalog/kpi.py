#!/usr/bin/env python3
"""KPI reader for the local-mind-catalog campaign.

C = covered / candidates over the newest frozen candidates-<date>.json in this
directory. A candidate's status is its newest coverage_after_round<N> field.
Also prints the secondary KPIs it can read without a GPU: GB of model weights
left on the internal disk under the paths this campaign inventories.
"""
import glob, json, os, re, subprocess, sys

here = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.path.join(here, "candidates-*.json")))
if not files:
    sys.exit("no frozen candidates file")
doc = json.load(open(files[-1]))
cands = doc["candidates"]

def status(c):
    keys = sorted((k for k in c if re.match(r"coverage_after_round\d+$", k)),
                  key=lambda k: int(k.rsplit("round", 1)[1]))
    return c[keys[-1]] if keys else c.get("coverage_baseline", "not covered")

covered = [c["id"] for c in cands if status(c) == "covered"]
print(f"frozen list: {os.path.basename(files[-1])} ({len(cands)} candidates)")

# Primary KPI: probe-verified picks / picks. A pick is a row with pick=true in
# machines.json; verified means both catalogue checks passed on that row
# (greedy 17x23 = 391 and streaming tool call).
machines_path = os.path.join(here, "..", "..", "local-mind", "machines.json")
machines = json.load(open(machines_path))
# Scope: boxes this campaign can actually run on. gb10 is off and a2=910b is out
# of scope per owner decision 2026-12-17; their picks are reported separately and
# are not in the primary denominator.
REACHABLE_BOXES = {"m1u", "m2max", "m4mini", "amd395"}
pick_rows = []
excluded_picks = []
for box in machines.get("boxes", []):
    bid = box.get("id")
    for row in box.get("rows", []):
        if row.get("pick"):
            probes = row.get("probes") or {}
            ok = probes.get("check_17x23") == "pass" and probes.get("tool_call") == "pass"
            if bid in REACHABLE_BOXES:
                pick_rows.append((bid, row.get("name"), ok))
            else:
                excluded_picks.append((bid, row.get("name"), ok))
verified = [(bid, name) for bid, name, ok in pick_rows if ok]
unverified = [(bid, name) for bid, name, ok in pick_rows if not ok]
V = len(verified) / len(pick_rows) if pick_rows else 0.0
print(f"V = probe-verified picks / reachable-scope picks = {len(verified)}/{len(pick_rows)} = {V:.3f}")
if unverified:
    print("unverified picks (reachable scope): " + "; ".join(f"{bid}: {name}" for bid, name in unverified))
if excluded_picks:
    print("excluded out-of-scope picks (gb10/a2): " + "; ".join(f"{bid}: {name}" for bid, name, _ in excluded_picks))

print(f"C = {len(covered)}/{len(cands)} = {len(covered)/len(cands):.3f}")

paths = ["~/models", "~/.cache/huggingface", "~/.cache/tqllm", "~/.ollama/models"]
total = 0
for p in paths:
    p = os.path.expanduser(p)
    if not os.path.exists(p):
        continue
    out = subprocess.run(["find", p, "-type", "f", "-size", "+100M"], capture_output=True, text=True).stdout.split()
    total += sum(os.path.getsize(f) for f in out if not os.path.islink(f))
print(f"weights on internal disk under {', '.join(paths)}: {total/1e9:.1f} GB")
