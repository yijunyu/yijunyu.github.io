#!/usr/bin/env python3
"""One mlx-lm generation for nanobench.py's `mlxlm` profile (round 38).

Loads an MLX checkpoint with mlx-lm, slices the first --prompt-tokens tokens
of --prompt-file, streams --max-tokens generated tokens (greedy), and prints
the engine's own prompt_tps / generation_tps from the final GenerationResponse:

  prefill: <prompt_tps> tok/s
  decode: <generation_tps> tok/s
  mlxlm prompt_tokens=<n> decode_tokens=<n>

Run with the mlx venv's python. trust_remote_code=True is needed for models
whose architecture ships its own model file in the checkpoint directory
(SenseNova-Loop-9B's sensenova_loop.py).
"""
import argparse
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--prompt-tokens", type=int, default=512)
    ap.add_argument("--max-tokens", type=int, default=129)
    ap.add_argument("--trust-remote-code", action="store_true", default=True)
    a = ap.parse_args()

    try:
        import mlx.core as mx  # pyright: ignore
        from mlx_lm import load, stream_generate  # pyright: ignore
    except Exception as exc:  # the mlx venv is separate from the system python
        print("mlxlm_worker: mlx-lm not importable: %s" % exc, file=sys.stderr)
        return 4

    model, tokenizer = load(a.model, trust_remote_code=a.trust_remote_code)
    try:
        with open(a.prompt_file, "r", errors="replace") as fh:
            text = fh.read(32768)
    except OSError as exc:
        print("mlxlm_worker: cannot read %s: %s" % (a.prompt_file, exc), file=sys.stderr)
        return 5
    ids = tokenizer.encode(text)[: a.prompt_tokens]
    if not ids:
        print("mlxlm_worker: prompt tokenised to zero tokens", file=sys.stderr)
        return 2

    last = None
    for last in stream_generate(model, tokenizer, ids, max_tokens=a.max_tokens):
        pass
    if last is None:
        print("mlxlm_worker: stream_generate yielded nothing", file=sys.stderr)
        return 3
    mx.synchronize()
    print("prefill: %.2f tok/s" % last.prompt_tps)
    print("decode: %.2f tok/s" % last.generation_tps)
    print("mlxlm prompt_tokens=%d decode_tokens=%d" % (last.prompt_tokens, last.generation_tokens))
    return 0


if __name__ == "__main__":
    sys.exit(main())
