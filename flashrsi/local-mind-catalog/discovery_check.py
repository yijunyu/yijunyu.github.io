#!/usr/bin/env python3
"""Round 40 harness edit: mechanical check of the round-39 discovery rule.

The 2026-12-15 freeze excluded Qwen4-35B-A3B derivatives with the reason
"a candidate already on the list (Qwen4-35B-A3B, Qwen3.5-9B)", while
Qwen4-35B-A3B itself was absent from candidates and from excluded.  Rule
round39_edit says any model cited that way must itself appear in candidates
(or be added in the same freeze).  This script makes the rule executable:

  python3 discovery_check.py [candidates-YYYY-MM-DD.json]

It scans every excluded reason for the quoted names after "candidate already
on the list (...)"/"candidates already on the list (...)", strips the
parenthetical, splits on commas/"and", and checks each name resolves to a
candidate id by basename (case-insensitive).  It prints what it checked and
exits 1 if any cited base is missing, 0 otherwise.
"""
import glob
import json
import os
import re
import sys


def candidate_names(doc):
    names = set()
    for c in doc.get("candidates", []):
        cid = c.get("id", "")
        names.add(cid.lower())
        names.add(cid.rsplit("/", 1)[-1].lower())
    return names


def check(doc):
    names = candidate_names(doc)
    missing, checked = [], []
    for ex in doc.get("discovery", {}).get("excluded", []):
        text = str(ex.get("what", "")) + " " + str(ex.get("why", ""))
        for m in re.finditer(r"candidates? already on the list\s*\(([^)]*)\)", text, re.I):
            for raw in re.split(r",|\band\b", m.group(1)):
                name = raw.strip().strip('"\'')
                if not name:
                    continue
                checked.append(name)
                # accept the full name or its basename, case-insensitive
                short = name.rsplit("/", 1)[-1].lower()
                if name.lower() not in names and short not in names:
                    missing.append(name)
    return checked, sorted(set(missing))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else sorted(
        glob.glob(os.path.join(here, "candidates-*.json")))[-1]
    try:
        with open(path) as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print("discovery_check: cannot read %s: %s" % (path, exc), file=sys.stderr)
        return 2
    checked, missing = check(doc)
    print("file: %s (%d candidates)" % (os.path.basename(path), len(doc.get("candidates", []))))
    print("cited as 'candidate already on the list': %d reference(s)" % len(checked))
    if missing:
        print("MISSING from candidates: %s" % ", ".join(missing))
        return 1
    print("all cited candidates exist in candidates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
