# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | exhausted | No longer unprobed: the m1u Qwen3.8-Flash-Next Strata pick row now carries both protocol checks. | Round 59: `strata install --family qwen --model IQ3_S --context 8192 --vision no --no-start --yes` downloaded/prepared the official IQ3_S pack (ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF @ 99bb8f7f; 54.82 + 28.80 GB; engine 0.1.70; MTP draft 0.889 GB). Bounded launch on 127.0.0.1:8090 (ctx 8192, mtp off, tune skip) served qwen3.8-flash-next-iq3_s; toolprobe passed 17x23 = 391 (1.04 s) and streaming get_weather {"city":"Paris"} (22.61 s; total 23.65 s). Note: probe uses Strata CLI 0.2.24 / engine 0.1.70 on the official IQ3_S pack, while the 51.0 tok/s pick row was measured on Strata 0.2.9 on an 88.8 GB pack. Record toolprobe-round59-qwen38-strata-official.json. | None; keep evidence if the pick row's 0.2.9 measurement is ever re-run on 0.2.24/0.1.70. |
| `other-host-probes` | open | Remaining unprobed picks: m2max has Muse Glimmer 30B and Laguna-S-2.1 without local weights (Qwen3-4B and MiniCPM-V 4.7 probed in round 65 via the corrected `ssh -p 2333 yijunyu@localhost` = mac-3; M2 Max 64GB, macOS 27.2.1); m4mini reachable and owner now allows stopping existing services there (Inkling UD-IQ2_XXS tool_call gap remains optional); gb10 off and a2=910b out of scope per owner; m2max Inkling UD-IQ2_XXS tool_call gap remains. | Round 65: mac-3 = localhost:2333 user yijunyu (Yijuns-MacBook-Pro.local); ssh readiness showed 27G unused, Qwen3-4B-Q4_K_M.gguf and MiniCPM-V-4_7-35B-A3B-Q4_K_M.gguf present, llama-server /Users/yijunyu/llama.cpp/build/bin/llama-server. Qwen3-4B probe passed 391 + streaming get_weather (0.79 s total); MiniCPM-V 4.7 text-only probe passed both (1.66 s total, 4.5G unused during load, no vision). Records toolprobe-round65-m2max-qwen3-4b.json / toolprobe-round65-m2max-minicpmv47.json. | Next iteration: optionally download/serve Muse Glimmer 30B or Laguna-S-2.1 on m2max, and use owner's m4mini stop permission for the Inkling UD-IQ2_XXS tool_call gap; keep discovery in batch. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | Round 64 obstacle_probe.py scan over four HF lists: only LoyalAI/loyal-6gb (created 2026-12-16, 334 likes, 1856 downloads, base_model Qwen/Qwen3.8-27B derivative, already excluded); new_qualifying_upstream_count = 1 (the derivative). | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |


## Next iteration (first action chosen)

1. Close remaining probe gaps: m2max Muse Glimmer 30B and Laguna-S-2.1 (weights not present; decide download vs defer) and the m4mini Inkling UD-IQ2_XXS tool_call check (owner now allows stopping m4mini services; weights not on mini).
2. Keep HF discovery and the cheap `ssh -p 2333 yijunyu@localhost` (mac-3) check in the same batch; gb10 off and a2=910b are out of scope per owner.

No other class this repository can move today: coverage, internal-disk and pick-probe-qwen38-strata cells are exhausted with evidence; C=1, P=0, B=31.0 GB fixed point remains; production 1M inkling and m4mini Inkling stay up unless owner approves a stop window.
