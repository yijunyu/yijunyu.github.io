# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | exhausted | No longer unprobed: the m1u Qwen3.8-Flash-Next Strata pick row now carries both protocol checks. | Round 59: `strata install --family qwen --model IQ3_S --context 8192 --vision no --no-start --yes` downloaded/prepared the official IQ3_S pack (ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF @ 99bb8f7f; 54.82 + 28.80 GB; engine 0.1.70; MTP draft 0.889 GB). Bounded launch on 127.0.0.1:8090 (ctx 8192, mtp off, tune skip) served qwen3.8-flash-next-iq3_s; toolprobe passed 17x23 = 391 (1.04 s) and streaming get_weather {"city":"Paris"} (22.61 s; total 23.65 s). Note: probe uses Strata CLI 0.2.24 / engine 0.1.70 on the official IQ3_S pack, while the 51.0 tok/s pick row was measured on Strata 0.2.9 on an 88.8 GB pack. Record toolprobe-round59-qwen38-strata-official.json. | None; keep evidence if the pick row's 0.2.9 measurement is ever re-run on 0.2.24/0.1.70. |
| `other-host-probes` | open | Picks on other hosts cannot be probed now. | 2026-12-17 obstacle_probe.py: m2max localhost:2223 TCP connection refused; gb10 unreachable since 2026-12-08 (2 picks); a2 DeepSeek-V4-Flash is another lane's Ascend host; m4mini has Inkling tool_call missing and Qwen3-4B unprobed with tight memory (inkling resident). | Re-probe m2max ssh and mini capacity in the next batch; skip a2. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | obstacle_probe.py scan 2026-12-17: only LoyalAI/loyal-6gb (created 2026-12-16, 326 likes, base_model Qwen/Qwen3.8-27B derivative, already excluded). | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |

## Next iteration (first action chosen)

Only open cells left are external / discovery:
1. Re-probe m2max ssh (`ssh -o ConnectTimeout=3 mac true`) and HF discovery (new qualifying upstream models since 2026-12-17) in ONE batch.
2. Leave m4mini/gb10/a2 as external constraints; coverage and internal-disk cells remain exhausted with evidence; pick-probe-qwen38-strata is now exhausted.

No other class this repository can move today: production 1M inkling stays up unless the owner approves a stop window; the 83.6 GB official IQ3_S pack lives on /Volumes/Data (external) and does not change internal-disk KPI.
