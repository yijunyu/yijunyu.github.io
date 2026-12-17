# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | exhausted | No longer unprobed: the m1u Qwen3.8-Flash-Next Strata pick row now carries both protocol checks. | Round 59: `strata install --family qwen --model IQ3_S --context 8192 --vision no --no-start --yes` downloaded/prepared the official IQ3_S pack (ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF @ 99bb8f7f; 54.82 + 28.80 GB; engine 0.1.70; MTP draft 0.889 GB). Bounded launch on 127.0.0.1:8090 (ctx 8192, mtp off, tune skip) served qwen3.8-flash-next-iq3_s; toolprobe passed 17x23 = 391 (1.04 s) and streaming get_weather {"city":"Paris"} (22.61 s; total 23.65 s). Note: probe uses Strata CLI 0.2.24 / engine 0.1.70 on the official IQ3_S pack, while the 51.0 tok/s pick row was measured on Strata 0.2.9 on an 88.8 GB pack. Record toolprobe-round59-qwen38-strata-official.json. | None; keep evidence if the pick row's 0.2.9 measurement is ever re-run on 0.2.24/0.1.70. |
| `other-host-probes` | open | Picks on other hosts cannot all be probed yet: m2max = mac-3 still host down; gb10 unreachable since 2026-12-08; a2 is another lane's Ascend host; m4mini Qwen3-4B probed in round 63 and resident Inkling launchd service restored (PID 43623, RSS 8.97 GB, *:8030 listening). | Round 64 obstacle_probe.py: `ssh mac-3` rc 255 timeout; `ssh mac-3.ultrahub` rc 255 timeout; m4mini ssh rc 0 and service check shows PID 43623 llama-server *:8030 RSS 8.97 GB; HF discovery only LoyalAI/loyal-6gb (334 likes, derivative), count 1. | Next iteration: retry `ssh mac-3`/`mac-3.ultrahub` when laptop awake; otherwise m2max picks remain external; keep discovery in batch. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | Round 64 obstacle_probe.py scan over four HF lists: only LoyalAI/loyal-6gb (created 2026-12-16, 334 likes, 1856 downloads, base_model Qwen/Qwen3.8-27B derivative, already excluded); new_qualifying_upstream_count = 1 (the derivative). | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |


## Next iteration (first action chosen)

1. Retry corrected m2max target `ssh mac-3` / `mac-3.ultrahub` when the laptop is awake; if reachable, probe its unprobed picks (MiniCPM-V 4.7, Muse Glimmer 30B, Qwen3-4B, Laguna-S-2.1, etc.).
2. Keep HF discovery in the same batch.

No other class this repository can move today: coverage, internal-disk and pick-probe-qwen38-strata cells are exhausted with evidence; m4mini Qwen3-4B is probed and its resident Inkling service restored; a2/gb10/mac-3 are external or offline constraints; production 1M inkling stays up unless the owner approves a stop window.
