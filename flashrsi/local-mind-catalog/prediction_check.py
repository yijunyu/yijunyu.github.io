#!/usr/bin/env python3
"""Round 45 harness edit: require signed numeric magnitudes in predictions.

Scans every prediction-round*.json my_predictions[].magnitude and every
sim.json predicted.magnitude; a magnitude must be a string matching an
optional sign followed by a number (e.g. "+0", "+0.017", "-0.033").
Prints offending file/value pairs and exits 1 if any are found.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAT = re.compile(r"^[+-]?\d+(?:\.\d+)?$")


def check_value(where, value):
    if value is None:
        return []
    if not isinstance(value, str) or not PAT.match(value.strip()):
        return ["%s: magnitude %r is not a signed number" % (where, value)]
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-round", type=int, default=34,
                    help="check sim.json attempts from this round onward (older ones are acknowledged history)")
    args = ap.parse_args()
    bad = []
    for path in sorted(glob.glob(os.path.join(HERE, "prediction-round*.json"))):
        try:
            with open(path) as fh:
                doc = json.load(fh)
        except (OSError, ValueError) as exc:
            bad.append("%s: cannot read: %s" % (os.path.basename(path), exc))
            continue
        for p in doc.get("my_predictions", []):
            bad += check_value("%s/%s" % (os.path.basename(path), p.get("id", "?")),
                               p.get("magnitude"))
    sim_path = os.path.join(HERE, "sim.json")
    try:
        with open(sim_path) as fh:
            sim = json.load(fh)
    except (OSError, ValueError) as exc:
        bad.append("sim.json: cannot read: %s" % exc)
        sim = {}
    for e in sim.get("entries", []):
        for a in e.get("attempts", []):
            pr = a.get("predicted") or {}
            if isinstance(pr, dict):
                rnd = a.get("provenance", {}).get("round", 0)
                if isinstance(rnd, int) and rnd >= args.from_round:
                    bad += check_value("sim.json round %s" % rnd, pr.get("magnitude"))
    if bad:
        print("\n".join(bad))
        return 1
    print("prediction_check: all magnitudes are signed numbers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
