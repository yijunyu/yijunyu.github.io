#!/usr/bin/env python3
"""Run an in-engine benchmark on a macOS host and decide whether its figure is
publishable on the Local Mind catalogue.

Why this exists
---------------
Duty 3 of the catalogue role says: do not take the Studio, and wait if
load/core > 1.0.  Rounds 24-29 kept meeting a loaded m1u, and the busy-host
caveat was written by hand into each row note.  A rate taken at load/core 3.9
is a FLOOR, not a rate, and nothing in the harness made that distinction
mechanical.  This wrapper does three things the hand method did not:

  1. it samples load/core, wired memory and swap BEFORE and AFTER every
     repetition, so the note can state what the host was doing;
  2. it reports the MEDIAN and the min/max spread over repetitions, never a
     mean, because the catalogue quotes medians with spreads;
  3. it REFUSES to print a publishable figure when load/core > 1.0 unless
     --busy-host is passed, and then labels the figure a busy-host floor.

It is engine-agnostic in shape: --cmd is a shell command template with {rep}
substituted, and --parse names a regex with named groups `decode` and/or
`prefill` in tok/s.  The built-in `nano` profile covers
nanoattention's `nano bench`.

Usage
-----
  python3 nanobench.py --profile nano --checkpoint DIR \
      --prompt-tokens 4096 --decode-tokens 129 --repeats 3 [--busy-host]
  python3 nanobench.py --cmd 'some-engine --bench' --parse '...' --repeats 5

Exit codes: 0 publishable, 2 refused on load, 3 the engine failed.
"""
import argparse
import json
import os
import re
import shlex
import statistics
import struct
import subprocess
import sys
import time

LOAD_GATE = 1.0  # load average per core; duty 3


def host_state():
    """Load per core, wired GB and swap used GB.  macOS only."""
    out = {}
    try:
        la = os.getloadavg()[0]
        ncpu = int(subprocess.run(["sysctl", "-n", "hw.ncpu"], capture_output=True,
                                  text=True, check=True).stdout.strip())
        out["load1"] = round(la, 2)
        out["ncpu"] = ncpu
        out["load_per_core"] = round(la / ncpu, 3)
    except Exception as exc:  # pragma: no cover
        out["load_error"] = str(exc)
    try:
        vm = subprocess.run(["vm_stat"], capture_output=True, text=True, check=True).stdout
        page = int(re.search(r"page size of (\d+) bytes", vm).group(1))
        wired = int(re.search(r"Pages wired down:\s+(\d+)", vm).group(1))
        out["wired_gb"] = round(wired * page / 1e9, 1)
    except Exception as exc:
        out["wired_error"] = str(exc)
    try:
        # vm.swapusage field 3 is TOTAL, not used.  Quote the raw line and
        # parse by name, never by position.
        raw = subprocess.run(["sysctl", "vm.swapusage"], capture_output=True,
                             text=True, check=True).stdout.strip()
        out["swapusage_raw"] = raw
        m = re.search(r"used\s*=\s*([\d.]+)M", raw)
        out["swap_used_gb"] = round(float(m.group(1)) / 1024, 3) if m else None
    except Exception as exc:
        out["swap_error"] = str(exc)
    return out


def gguf_pack_intact(first_shard):
    """The same gate for a GGUF pack, which has its own size identity.

    Round 34 (2026-12-15): the first llama.cpp row taken through this wrapper
    was REFUSED because the only integrity check here understood safetensors,
    and a .gguf path is not a directory.  A gate that cannot read the format it
    is asked about must not pass it either, so this reuses footprint.py's
    arithmetic -- data start padded to general.alignment plus the padded sum of
    every tensor's bytes equals the size on disk -- across the whole shard set,
    followed from shard 1 by name the way llama.cpp follows it.
    """
    import importlib.util
    sys.dont_write_bytecode = True      # do not litter the campaign dir with __pycache__
    fp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "footprint.py")
    spec = importlib.util.spec_from_file_location("lm_footprint", fp_path)
    fp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fp)

    shards = [first_shard]
    if "-00001-of-" in first_shard:
        tail = first_shard.split("-00001-of-")[1]
        n = int(tail.split(".")[0])
        shards = [first_shard.replace("-00001-of-", "-%05d-of-" % i) for i in range(1, n + 1)]
    recs, ok = [], True
    for s in shards:
        rec = {"file": os.path.basename(s)}
        try:
            kv, tensors, header_end = fp.read_gguf(s)
            good, expected, actual = fp.check_shard(s, kv, tensors, header_end)
            rec.update(size=actual, expected=expected, ok=good)
            if not good:
                rec["verdict"] = "OVERSIZED" if actual > expected else "TRUNCATED"
        except Exception as exc:
            rec.update(ok=False, error="%s: %s" % (type(exc).__name__, exc))
        ok = ok and rec.get("ok", False)
        recs.append(rec)
    return ok, recs


def checkpoint_intact(path):
    """Every safetensors shard must satisfy 8 + header_len + data_end == file size.

    Round 30 earned this the hard way.  A parallel fetcher raced an earlier
    script on four shards of a 32 GB MLX pack, and `curl -C -` plus a second
    writer produced files LARGER than the originals.  They passed `ls`, they
    passed `du`, and the HF blob-size sum looked right to within header bytes.
    The only check that caught them was this identity, and without it a dtype
    verdict and a decode rate would have been published off corrupt shards.

    Returns (ok, [per-shard record]).  A pack with no safetensors is reported
    not-ok, because silently passing an empty directory is the same failure.
    """
    recs, ok = [], True
    if path and path.endswith(".gguf"):
        return gguf_pack_intact(path)
    if not path or not os.path.isdir(path):
        return False, [{"error": "not a directory: %r" % path}]
    shards = sorted(f for f in os.listdir(path) if f.endswith(".safetensors"))
    if not shards:
        return False, [{"error": "no .safetensors in %s" % path}]
    for f in shards:
        full = os.path.join(path, f)
        rec = {"file": f, "size": os.path.getsize(full)}
        try:
            with open(full, "rb") as fh:
                n = struct.unpack("<Q", fh.read(8))[0]
                hdr = json.loads(fh.read(n))
            end = max(v["data_offsets"][1] for k, v in hdr.items() if k != "__metadata__")
            rec["expected"] = 8 + n + end
            rec["ok"] = rec["expected"] == rec["size"]
            if not rec["ok"]:
                rec["verdict"] = ("TRUNCATED" if rec["size"] < rec["expected"]
                                  else "OVERSIZED (two writers, or curl -C - onto a "
                                       "file that already held bytes)")
            rec["dtypes"] = sorted({v["dtype"] for k, v in hdr.items()
                                    if k != "__metadata__"})
        except Exception as exc:
            rec["ok"] = False
            rec["verdict"] = "unreadable header: %s" % exc
        ok &= rec["ok"]
        recs.append(rec)
    return ok, recs


PROFILES = {
    # nanoattention: ./nano bench CKPT --prompt-tokens N --decode-tokens N --repeats 1
    # One repetition per process, so the page cache state of each run is visible.
    "nano": {
        "cmd": "{bin} bench {checkpoint} --prompt-tokens {prompt_tokens} "
               "--decode-tokens {decode_tokens} --repeats 1 --context {context}",
        # Accept either "decode 61.0 tok/s" or "decode: 61.0 tok/s" style output;
        # tighten once the engine's exact wording is known for a version.
        "parse": r"(?i)\b(?P<what>prefill|prompt|decode|generate)\b\D{0,24}(?P<rate>\d+(?:\.\d+)?)\s*(?:tok|t)/s",
    },
    # mlx-lm generation on Apple hosts.  Round 38 edit (2026-12-16): the
    # catalogue had no profile for MLX weights whose architecture ships its own
    # model file in the checkpoint (SenseNova-Loop-9B's sensenova_loop.py needs
    # mlx_lm.load(..., trust_remote_code=True)).  The worker runs one greedy
    # generation over the first {prompt_tokens} tokens of the prompt file for
    # {decode_tokens} generated tokens and prints the engine's own prompt_tps /
    # generation_tps, read off mlx-lm's GenerationResponse; one process per
    # repetition keeps the harness's own cold/warm spread.
    "mlxlm": {
        "cmd": "{bin} flashrsi/local-mind-catalog/mlxlm_worker.py --model {checkpoint} "
               "--prompt-file {prompt_file} --prompt-tokens {prompt_tokens} "
               "--max-tokens {decode_tokens} --trust-remote-code",
        "parse": r"(?i)\b(?P<what>prefill|decode):\s*(?P<rate>\d+(?:\.\d+)?)\s*(?:tok|t)/s",
    },
    # llama.cpp llama-bench.  Round 36 edit (2026-12-16): the role names
    # "llama-bench pp/tg, or in-engine served" as the catalogue instrument, but
    # the harness only had the served/llama-cli shape.  llama-bench prints one
    # markdown row per test (pp<n> prompt, tg<n> generated); one process per
    # repetition keeps the three cold/warm processes visible, and -r 1 inside
    # the process so the repetitions are the harness's own three, not five
    # hidden ones.  pp512/tg129 here are the page's 512-token prompt and
    # 129-token decode.
    "llamabench": {
        "cmd": "{bin} -m {checkpoint} -ngl {ngl} -p {prompt_tokens} -n {decode_tokens} -r 1",
        "parse": r"\|\s*(?P<what>(?:pp|tg)\d+)\s*\|\s*(?P<rate>\d+(?:\.\d+)?)",
    },
    # llama.cpp llama-cli.  Round 34 edit (2026-12-15): the catalogue had two
    # DeepSeek-V4.1-Flash rows taken by hand on two different instruments
    # (llama-server for the 1017 Coder, llama-cli for the 1214 export) and then
    # compared them to decide a retirement.  A head-to-head needs ONE instrument,
    # and the instrument belongs in the harness rather than in a shell history,
    # so this profile exists and every llama.cpp row from here is taken through
    # it: same load gate, same median-with-spread, same host state per rep.
    #
    # One process per repetition, so the cold page cache shows up as its own
    # reading and is discarded rather than averaged in.  --temp 0 --top-k 1
    # --seed 42 makes the generation deterministic, which is what lets two
    # repetitions be compared at all.  The prompt is passed as -p, NOT -f: this
    # build has no -no-cnv, so the only way to get one non-interactive turn is
    # -st, and -st's own help says it "will not be interactive if first turn is
    # predefined with --prompt".  With -f the engine loaded all 71.2 GB, read
    # EOF on stdin and then sat there -- a measured 8-minute hang, killed, which
    # is why this is a comment and not a flag someone has to rediscover.
    # {ngl} is passed, never guessed: a row is
    # `hyb` at the block count that was MEASURED to run, found by varying it.
    "llamacli": {
        "cmd": "{bin} -m {checkpoint} -ngl {ngl} -c {context} -n {decode_tokens} "
               "--temp 0 --top-k 1 --seed 42 -st -lv 3 -p {prompt}",
        # -lv 3 is the lowest verbosity at which b12977 prints its per-slot
        # timings (18 log lines); at -lv 1 and 2 it prints only the pretty
        # summary "[ Prompt: 164.7 t/s | Generation: 23.0 t/s ]", which carries
        # the two rates but NOT the token counts the catalogue has to quote, and
        # at -v it buries them under one line per token plus a 4 kB JSON chunk.
        #   slot print_timing: ... prompt eval time = 2583.49 ms / 434 tokens
        #       (  5.95 ms per token,  167.99 tokens per second)
        #   slot print_timing: ...        eval time = 5568.51 ms / 129 tokens
        #       ( 43.50 ms per token,   22.99 tokens per second)
        "parse": r"(?P<what>prompt eval|eval) time\s*=[^()]*\([^,]*,\s*"
                 r"(?P<rate>\d+(?:\.\d+)?)\s*tokens per second\)",
    },
}


def run_once(cmd, timeout):
    t0 = time.time()
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return {
        "cmd": cmd,
        "seconds": round(time.time() - t0, 2),
        "returncode": p.returncode,
        "stdout": p.stdout,
        "stderr": p.stderr[-4000:],
    }


def rates(text, pattern):
    """Every (what, rate) pair the engine printed, keyed to prefill/decode."""
    found = {"prefill": [], "decode": []}
    for m in re.finditer(pattern, text):
        what = m.group("what").lower().strip()
        # "prompt eval" is llama-cli's name for prefill; bare "eval" is decode.
        # llama-bench names them pp<n> and tg<n>.
        key = ("prefill" if what.startswith("prompt") or what.startswith("pp")
               or what == "prefill" else "decode")
        found[key].append(float(m.group("rate")))
    return found


def token_counts(text):
    """The engine's own counts, bucketed by which timing line they came from.

    b12977 labels BOTH lines "tokens" ("prompt eval time = ... / 434 tokens",
    "eval time = ... / 129 tokens"), where older builds said "runs" on the
    second, so the two cannot be told apart by their unit and are bucketed by
    the line's own name instead.
    """
    out = {"prompt_tokens_reported": set(), "decode_tokens_reported": set()}
    for what, n in re.findall(r"(prompt eval|eval) time\s*=[^/]*/\s*(\d+)\s*(?:tokens|runs)", text):
        key = "prompt_tokens_reported" if what == "prompt eval" else "decode_tokens_reported"
        out[key].add(int(n))
    for tag, n in re.findall(r"\|\s*(pp|tg)(\d+)\s*\|", text):
        key = "prompt_tokens_reported" if tag == "pp" else "decode_tokens_reported"
        out[key].add(int(n))
    for pt, dt in re.findall(r"mlxlm prompt_tokens=(\d+) decode_tokens=(\d+)", text):
        out["prompt_tokens_reported"].add(int(pt))
        out["decode_tokens_reported"].add(int(dt))
    return {k: sorted(v) for k, v in out.items()}


def summarise(values):
    if not values:
        return None
    return {
        "n": len(values),
        "median": round(statistics.median(values), 2),
        "min": round(min(values), 2),
        "max": round(max(values), 2),
        "spread_pct": round(100 * (max(values) - min(values)) / statistics.median(values), 1),
        "all": values,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", choices=sorted(PROFILES))
    ap.add_argument("--bin", default="nano")
    ap.add_argument("--checkpoint")
    ap.add_argument("--prompt-tokens", type=int, default=4096)
    ap.add_argument("--decode-tokens", type=int, default=129,
                    help="the catalogue quotes decode at 129 generated tokens")
    ap.add_argument("--context", type=int, default=8192)
    ap.add_argument("--ngl", type=int, default=99,
                    help="llama.cpp GPU block count; MEASURED, not predicted - vary it and "
                         "publish the count that ran")
    ap.add_argument("--prompt-file", help="file holding the prompt, for the llamacli profile; "
                                          "its token count is read back off the engine's own "
                                          "'prompt eval ... / N tokens' line")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--cmd", help="shell command template; overrides --profile")
    ap.add_argument("--parse", help="regex with named groups what/rate")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--busy-host", action="store_true",
                    help="acknowledge load/core > 1.0; the figure is then labelled a floor")
    ap.add_argument("--external-ok", action="store_true", default=False,
                    help="allow weights on a /Volumes mount; refused by default, because a "
                         "USB volume delivering single-digit MB/s measures a bus, not an engine")
    ap.add_argument("--out", help="write the record as JSON here")
    a = ap.parse_args()

    prof = PROFILES.get(a.profile, {})
    tmpl = a.cmd or prof.get("cmd")
    pattern = a.parse or prof.get("parse")
    if not tmpl or not pattern:
        ap.error("need --cmd and --parse, or a --profile that supplies both")

    # Gate 1: the weights.  A corrupt shard invalidates every number and every
    # load/refuse verdict taken on it, so this runs BEFORE the host gate and
    # has no acknowledgement flag: there is no honest reason to measure a pack
    # that fails the size identity.
    if a.checkpoint:
        intact, shards = checkpoint_intact(a.checkpoint)
        if not intact:
            print(json.dumps({"verdict": "refused",
                              "reason": "checkpoint failed the per-shard size identity "
                                        "(8 + header_len + data_end == file size)",
                              "checkpoint": a.checkpoint,
                              "shards": shards}, indent=1))
            return 4
        if a.external_ok is False:
            # Read the MOUNT POINT, which is df -P's last field, and test it with
            # startswith.  A substring test for "/Volumes/" anywhere in df's output
            # refuses internal paths too, because macOS reports the internal data
            # volume as /System/Volumes/Data -- a control on an internal pack is
            # what caught that, and it is why this is parsed by field.
            mount, external = None, False
            try:
                line = subprocess.run(["df", "-P", a.checkpoint], capture_output=True,
                                      text=True, check=True).stdout.strip().splitlines()[-1]
                mount = line.split(None, 5)[-1]
                external = mount.startswith("/Volumes/")
            except Exception as exc:
                mount = "df failed: %s" % exc
            if external:
                print(json.dumps({"verdict": "refused",
                                  "reason": "weights are on an external volume; this page's "
                                            "convention is that a rate read off one does not "
                                            "count. Pass --external-ok to override.",
                                  "mount": mount}, indent=1))
                return 5

    # Gate 2: the host.
    before = host_state()
    busy = before.get("load_per_core", 0) > LOAD_GATE
    if busy and not a.busy_host:
        print(json.dumps({"verdict": "refused",
                          "reason": "load/core %.2f > %.1f; pass --busy-host to take a floor"
                                    % (before.get("load_per_core", -1), LOAD_GATE),
                          "host_before": before}, indent=1))
        return 2

    cmd = tmpl.format(bin=shlex.quote(a.bin),
                      checkpoint=shlex.quote(a.checkpoint or ""),
                      prompt_tokens=a.prompt_tokens,
                      decode_tokens=a.decode_tokens,
                      context=a.context,
                      ngl=a.ngl,
                      prompt_file=shlex.quote(a.prompt_file or ""),
                      prompt=shlex.quote(open(a.prompt_file).read()
                                         if a.prompt_file else ""))

    reps, dec, pre = [], [], []
    for i in range(a.repeats):
        r = run_once(cmd, a.timeout)
        r["rep"] = i + 1
        r["host"] = host_state()
        got = rates(r["stdout"] + "\n" + r["stderr"], pattern)
        r["rates"] = got
        dec += got["decode"]
        pre += got["prefill"]
        reps.append(r)
        if r["returncode"] != 0:
            break

    after = host_state()
    # Round 34: exit code 0 is NOT evidence that a rate was measured.  llama-cli
    # met kIOGPUCommandBufferCallbackErrorOutOfMemory on all four repetitions,
    # printed "[ Prompt: 0.0 t/s | Generation: 0.0 t/s ]" and still exited 0, and
    # this wrapper called the result "measured" with both rates null.  A verdict
    # of measured now requires at least one parsed decode rate.
    failed = (any(r["returncode"] != 0 for r in reps) or not dec
              or any("Compute error" in (r["stdout"] + r["stderr"]) for r in reps))
    rec = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S %z"),
        "command": cmd,
        "repeats_requested": a.repeats,
        "decode": summarise(dec),
        "prefill": summarise(pre),
        "decode_tokens": a.decode_tokens,
        "prompt_tokens": a.prompt_tokens,
        "ngl": a.ngl,
        # The token counts the ENGINE says it processed, not the ones we asked
        # for.  The catalogue quotes decode at 129 generated tokens and states
        # the prompt length beside it, so both have to come off the engine.
        "engine_token_counts": token_counts("\n".join(
            (r["stdout"] + "\n" + r["stderr"]) for r in reps)),
        "host_before": before,
        "host_after": after,
        "host_busy": busy,
        # Round 34: the load gate tests CPU LOAD, and this campaign's biggest
        # rows fail on MEMORY instead.  A 120.87 GB active footprint on a 128 GB
        # box with a 24.9 GB VM tenant resident passed the load gate at 0.14 and
        # then returned 1.0-1.6 tok/s against the 12.1 the same file gives when
        # the box is free, while swap rose 1.32 GB.  Swap growth across the run
        # is therefore recorded, and a run that grew swap is labelled a floor:
        # it measures the memory the host had, not the engine.
        "swap_growth_gb": round((after.get("swap_used_gb") or 0)
                                - (before.get("swap_used_gb") or 0), 3),
        "label": ("BUSY-HOST FLOOR: load/core %.2f, this is a lower bound and not a rate"
                  % before.get("load_per_core", -1)) if busy else
                 ("MEMORY-PRESSURE FLOOR: swap grew %.2f GB during the run, so this is a lower "
                  "bound and not a rate" % ((after.get("swap_used_gb") or 0)
                                            - (before.get("swap_used_gb") or 0)))
                 if (after.get("swap_used_gb") or 0) - (before.get("swap_used_gb") or 0) > 0.05
                 else "quiet host",
        "verdict": "engine-failed" if failed else "measured",
        "reps": reps,
    }
    text = json.dumps(rec, indent=1)
    if a.out:
        with open(a.out, "w") as fh:
            fh.write(text + "\n")
    # Keep the terminal readable; the full record goes to --out.
    brief = {k: rec[k] for k in ("date", "command", "decode", "prefill", "host_before",
                                 "host_after", "label", "verdict")}
    print(json.dumps(brief, indent=1))
    if failed:
        print("--- last stderr ---", file=sys.stderr)
        print(reps[-1]["stderr"], file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
