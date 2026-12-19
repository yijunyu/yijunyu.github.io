#!/usr/bin/env python3
"""Round 68 harness edit: executable WAIT gate for a new qualifying upstream model.

Exits 0 when the HF discovery lists contain at least one model created on/after
the freeze window that is not already a candidate and is not a derivative;
exits 1 otherwise. Meant for `crsi wait --check`.
"""
import glob
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DERIVATIVE_HINTS = ("uncensored", "abliterated", "heretic", "defiant", "loyal-6gb")


def known_ids():
    files = sorted(glob.glob(os.path.join(HERE, "candidates-*.json")))
    if not files:
        return set()
    doc = json.load(open(files[-1]))
    return {c.get("id", "").lower() for c in doc.get("candidates", [])}


def is_derivative(mid, meta):
    low = mid.lower()
    if any(h in low for h in DERIVATIVE_HINTS):
        return True
    card = meta.get("cardData") or {}
    base = card.get("base_model")
    if base:
        bases = base if isinstance(base, list) else [base]
        if any(str(b).lower() != low for b in bases):
            return True
    for tag in meta.get("tags") or []:
        if isinstance(tag, str) and tag.startswith("base_model:"):
            # Forms: base_model:owner/model and base_model:quantized:owner/model
            base_id = tag.rsplit(":", 1)[-1].lower()
            if base_id and base_id != low:
                return True
    return False


def fetch_meta(mid):
    """Fetch per-model metadata; list endpoints can omit cardData/base_model."""
    url = ("https://huggingface.co/api/models/" + mid +
           "?expand[]=cardData&expand[]=tags")
    try:
        return json.load(urllib.request.urlopen(url, timeout=20))
    except Exception as exc:
        print("discovery_gate: warning metadata %s: %s" % (mid, exc), file=sys.stderr)
        return None


def main():
    known = known_ids()
    seen = {}
    urls = [
        "https://huggingface.co/api/models?pipeline_tag=text-generation&sort=trendingScore&direction=-1&limit=100",
        "https://huggingface.co/api/models?pipeline_tag=text-generation&sort=likes&direction=-1&limit=100",
        "https://huggingface.co/api/models?pipeline_tag=text-generation&sort=createdAt&direction=-1&limit=100",
        "https://huggingface.co/api/models?pipeline_tag=image-text-to-text&sort=trendingScore&direction=-1&limit=60",
    ]
    for url in urls:
        try:
            for m in json.load(urllib.request.urlopen(url, timeout=20)):
                seen[m["id"]] = m
        except Exception as exc:
            print("discovery_gate: warning %s: %s" % (url, exc), file=sys.stderr)
    hits = []
    for mid, m in seen.items():
        if mid.lower() in known:
            continue
        cr = (m.get("createdAt") or "")[:10]
        likes = m.get("likes") or 0
        dl = m.get("downloads") or 0
        if cr >= "2026-12-16" and (likes >= 150 or dl >= 100000):
            meta = fetch_meta(mid) or m
            if is_derivative(mid, meta):
                continue
            hits.append({"id": mid, "created": cr, "likes": likes,
                         "downloads": dl, "pipeline": m.get("pipeline_tag")})
    hits.sort(key=lambda h: (-h["likes"], h["id"]))
    print(json.dumps({"qualifying_count": len(hits), "qualifying": hits}, indent=1))
    return 0 if hits else 1


if __name__ == "__main__":
    sys.exit(main())
