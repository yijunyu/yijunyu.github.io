#!/usr/bin/env python3
"""Active footprint of a GGUF model, read from its own tensor table.

usage: footprint.py SHARD_1.gguf [--wired-limit-mb N]

Why this exists (round 32 harness edit, 2026-12-15). The catalogue's fit rule
compared a DOWNLOAD SIZE against a box's memory. For three architectures already
in machines.json that comparison is wrong by more than 2x, because a single
per-token LOOKUP TABLE -- DeepSeek-V4.1's n-gram / per-layer token embedding,
Qwen3.8-Flash-Next's per-layer embedding -- is memory-mapped and faulted a row at
a time instead of being held resident. 182.7 GB ran resident on a 128 GB Mac at
71.8 GB of RSS for exactly this reason, and 231.47 GB ran at 120.83 GB.

So this script reports the quantity the fit rule should use:

  active footprint = every tensor EXCEPT the per-token lookup tables
                   = per-block weights + token_embd + output (+ anything else)

and checks it against the host's GPU residency limit, which on Apple Silicon is
iogpu.wired_limit_mb and is NOT the machine's RAM. Full offload needs

  per-block weights <= iogpu.wired_limit_mb

(the lookup table and, measurably, the embedding/output tensors do not have to be
wired); when it is not met the row is `hyb` at the largest block count that runs,
found by VARYING -ngl, never by predicting the knee.

A tensor is classified as a lookup table when its name is in LOOKUP or it has a
dimension above LOOKUP_MIN_ROWS; the second test is there so a renamed table in
the next revision of an architecture still gets caught. Every classification is
printed, so a wrong one is visible rather than folded into a total.

Reads headers only: no tensor data, no GPU, safe beside a running service.
"""
import os, struct, sys

LOOKUP = ("per_layer_token_embd.weight", "engram.table", "ngram.table")
LOOKUP_MIN_ROWS = 1 << 28          # 268M; real vocabularies are under 1M

# ggml type -> (elements per block, bytes per block), from ggml-common.h.
# VERIFIED, not trusted: check_shards() below asserts, for every shard, that
# header_end padded to general.alignment plus the padded sum of these sizes
# equals the file size on disk. A wrong entry for a type the file uses makes
# that identity fail, so the table cannot be silently wrong about this model.
GGML = {
    0: (1, 4), 1: (1, 2),                                   # F32 F16
    2: (32, 18), 3: (32, 20), 6: (32, 22), 7: (32, 24),      # Q4_0 Q4_1 Q5_0 Q5_1
    8: (32, 34), 9: (32, 36),                                # Q8_0 Q8_1
    10: (256, 84), 11: (256, 110), 12: (256, 144),           # Q2_K Q3_K Q4_K
    13: (256, 176), 14: (256, 210), 15: (256, 292),          # Q5_K Q6_K Q8_K
    16: (256, 66), 17: (256, 74), 18: (256, 98), 19: (256, 50),  # IQ2_XXS IQ2_XS IQ3_XXS IQ1_S
    20: (32, 18), 21: (256, 110), 22: (256, 82), 23: (256, 136), # IQ4_NL IQ3_S IQ2_S IQ4_XS
    24: (1, 1), 25: (1, 2), 26: (1, 4), 27: (1, 8), 28: (1, 8),   # I8 I16 I32 I64 F64
    29: (256, 56), 30: (1, 2),                               # IQ1_M BF16
    34: (256, 54), 35: (256, 66), 39: (32, 17),              # TQ1_0 TQ2_0 MXFP4
}
TYPENAME = {0: "F32", 1: "F16", 2: "Q4_0", 8: "Q8_0", 10: "Q2_K", 11: "Q3_K",
            12: "Q4_K", 13: "Q5_K", 14: "Q6_K", 16: "IQ2_XXS", 17: "IQ2_XS",
            18: "IQ3_XXS", 19: "IQ1_S", 20: "IQ4_NL", 21: "IQ3_S", 22: "IQ2_S",
            23: "IQ4_XS", 29: "IQ1_M", 30: "BF16", 39: "MXFP4"}


def read_gguf(path):
    """-> (metadata dict, [(name, type, dims, bytes)], header_end_offset)"""
    f = open(path, "rb")
    if f.read(4) != b"GGUF":
        raise SystemExit(f"{path}: not a GGUF file")
    ver, = struct.unpack("<I", f.read(4))
    nt, nkv = struct.unpack("<QQ", f.read(16))
    SZ = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
    FMT = {0: "<B", 1: "<b", 2: "<H", 3: "<h", 4: "<I", 5: "<i", 6: "<f",
           7: "<?", 10: "<Q", 11: "<q", 12: "<d"}

    def rs():
        n, = struct.unpack("<Q", f.read(8))
        return f.read(n).decode("utf8", "replace")

    def rv(t):
        if t == 8:
            return rs()
        if t == 9:
            et, = struct.unpack("<I", f.read(4))
            n, = struct.unpack("<Q", f.read(8))
            if et == 8:
                return [rs() for _ in range(n)]
            if et == 9:
                raise SystemExit("nested array")
            return list(struct.unpack("<" + FMT[et][1] * n, f.read(SZ[et] * n)))
        return struct.unpack(FMT[t], f.read(SZ[t]))[0]

    kv = {}
    for _ in range(nkv):
        k = rs()
        t, = struct.unpack("<I", f.read(4))
        kv[k] = rv(t)

    tensors = []
    for _ in range(nt):
        name = rs()
        nd, = struct.unpack("<I", f.read(4))
        dims = list(struct.unpack("<" + "Q" * nd, f.read(8 * nd)))
        ttype, = struct.unpack("<I", f.read(4))
        struct.unpack("<Q", f.read(8))  # offset
        n = 1
        for d in dims:
            n *= d
        if ttype not in GGML:
            raise SystemExit(f"{name}: unknown ggml type {ttype}")
        bs, bb = GGML[ttype]
        tensors.append((name, ttype, dims, n // bs * bb))
    return kv, tensors, f.tell()


def check_shard(path, kv, tensors, header_end):
    """The file's own arithmetic: data start + padded tensor bytes == file size.

    Returns (ok, expected, actual). A mismatch means either the quant table is
    wrong for a type this shard uses or the download is damaged -- and, as the
    safetensors rule in MEMORY records, an OVERSIZED file is the failure mode a
    checksum of a corrupt copy would confirm, so the sign of the difference is
    printed rather than its absolute value.
    """
    align = kv.get("general.alignment", 32)
    pad = lambda x: (x + align - 1) // align * align
    size = pad(header_end)
    for _, _, _, nbytes in tensors:
        size += pad(nbytes)
    actual = os.path.getsize(path)
    return size == actual, size, actual


def is_lookup(name, dims):
    return name in LOOKUP or any(d > LOOKUP_MIN_ROWS for d in dims)


def main():
    p = sys.argv[1]
    limit_mb = None
    if "--wired-limit-mb" in sys.argv:
        limit_mb = int(sys.argv[sys.argv.index("--wired-limit-mb") + 1])
    elif sys.platform == "darwin":
        limit_mb = int(os.popen("sysctl -n iogpu.wired_limit_mb").read() or 0) or None

    # Follow the shard set from shard 1 by name, the way llama.cpp does.
    base = p
    shards = [p]
    if "-00001-of-" in p:
        tail = p.split("-00001-of-")[1]
        n = int(tail.split(".")[0])
        shards = [p.replace("-00001-of-", f"-{i:05d}-of-") for i in range(1, n + 1)]
    tensors, disk, bad = [], 0, 0
    kv = None
    for s in shards:
        k, t, he = read_gguf(s)
        kv = kv or k
        ok, exp, act = check_shard(s, k, t, he)
        if not ok:
            bad += 1
            print(f"  SIZE MISMATCH {os.path.basename(s)}: expected {exp} bytes, "
                  f"file is {act} ({'OVERSIZED' if act > exp else 'TRUNCATED'} "
                  f"by {abs(act-exp)} bytes)")
        tensors += t
        disk += act
    print(f"shard size identity: {len(shards)-bad}/{len(shards)} shards agree "
          "with their own tensor tables"
          + ("" if not bad else "  <-- REFUSE: do not publish a footprint from this"))
    if bad:
        raise SystemExit(2)

    arch = kv.get("general.architecture", "?")
    nblk = kv.get(f"{arch}.block_count")
    per_block, lookup, other = {}, 0, 0
    for name, ttype, dims, nbytes in tensors:
        if is_lookup(name, dims):
            lookup += nbytes
            print(f"  LOOKUP  {name:38s} {dims} "
                  f"{TYPENAME.get(ttype, ttype)} {nbytes/1e9:.2f} GB")
        elif name.startswith("blk."):
            per_block[int(name.split(".")[1])] = per_block.get(int(name.split(".")[1]), 0) + nbytes
        else:
            other += nbytes
            print(f"  OTHER   {name:38s} {dims} "
                  f"{TYPENAME.get(ttype, ttype)} {nbytes/1e9:.3f} GB")

    blocks = sum(per_block.values())
    active = blocks + other
    print(f"\narchitecture {arch}, block_count {nblk}, {len(tensors)} tensors "
          f"in {len(shards)} shards")
    print(f"on disk           {disk/1e9:9.2f} GB  ({disk/2**30:.1f} GiB)")
    print(f"lookup tables     {lookup/1e9:9.2f} GB  "
          f"({100*lookup/disk:.1f}% of the download, mmapped, not resident)")
    print(f"per-block weights {blocks/1e9:9.2f} GB  over {len(per_block)} blocks, "
          f"median {sorted(per_block.values())[len(per_block)//2]/1e9:.3f} GB, "
          f"max {max(per_block.values())/1e9:.3f} GB")
    print(f"other tensors     {other/1e9:9.2f} GB")
    print(f"ACTIVE FOOTPRINT  {active/1e9:9.2f} GB  (= download - lookup tables)")
    if limit_mb:
        lim = limit_mb * 1024 * 1024
        print(f"\nGPU residency limit {limit_mb} MB = {lim/1e9:.2f} GB")
        if blocks <= lim:
            print(f"  full offload POSSIBLE: {blocks/1e9:.2f} GB of blocks fits; "
                  "verify by varying -ngl, do not assume")
        else:
            k = 0
            run = 0
            for i in sorted(per_block):
                if run + per_block[i] > lim:
                    break
                run += per_block[i]
                k += 1
            print(f"  full offload IMPOSSIBLE: {blocks/1e9:.2f} GB of blocks "
                  f"exceeds the limit -> row is `hyb`")
            print(f"  arithmetic ceiling {k} of {len(per_block)} blocks "
                  f"({run/1e9:.2f} GB); the MEASURED knee is at or below it "
                  "and is found by varying -ngl")


if __name__ == "__main__":
    main()
