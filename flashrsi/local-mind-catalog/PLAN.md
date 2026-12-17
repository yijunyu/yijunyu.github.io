# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | exhausted | No longer unprobed: the m1u Qwen3.8-Flash-Next Strata pick row now carries both protocol checks. | Round 59: `strata install --family qwen --model IQ3_S --context 8192 --vision no --no-start --yes` downloaded/prepared the official IQ3_S pack (ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF @ 99bb8f7f; 54.82 + 28.80 GB; engine 0.1.70; MTP draft 0.889 GB). Bounded launch on 127.0.0.1:8090 (ctx 8192, mtp off, tune skip) served qwen3.8-flash-next-iq3_s; toolprobe passed 17x23 = 391 (1.04 s) and streaming get_weather {"city":"Paris"} (22.61 s; total 23.65 s). Note: probe uses Strata CLI 0.2.24 / engine 0.1.70 on the official IQ3_S pack, while the 51.0 tok/s pick row was measured on Strata 0.2.9 on an 88.8 GB pack. Record toolprobe-round59-qwen38-strata-official.json. | None; keep evidence if the pick row's 0.2.9 measurement is ever re-run on 0.2.24/0.1.70. |
| `other-host-probes` | open | Picks on other hosts cannot all be probed yet: m2max = mac-3 currently host down; m4mini is reachable (`ssh Yijuns-Mac-mini.local`) but its 16 GB is full beside the resident Inkling llama-server (PID 3471, RSS 8.17 GB, port 8030): 15G used / 145M unused, 5120M swap total with 4485.75M used, 1391M wired; no safe headroom for a Qwen3-4B probe without pausing that service; gb10 unreachable since 2026-12-08; a2 is another lane's Ascend host. | Round 62 mini_probe.py readiness: Apple M4 16 GB (17,179,869,184 bytes), macOS 26.5.2; PhysMem 15G used (1391M wired, 762M compressor), 145M unused; vm.swapusage used 4485.75M of 5120.00M; top RSS llama-server 8173072 KB (PID 3471, *:8030); ds4-server 127.0.0.1:8898, node 127.0.0.1:18789, pip 127.0.0.1:8765 also resident; root disk 47% used. No Qwen3-4B probe run; m4mini remains reachable; m2max=mac-3 down. | Next iteration: ask owner approval to pause m4mini's resident llama-server *:8030 / Inkling for a short Qwen3-4B probe window, or record as owner-blocked external constraint; keep m2max=mac-3 retry and HF discovery in the batch. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | Round 60 obstacle_probe.py scan over four HF lists: only LoyalAI/loyal-6gb (created 2026-12-16, 333 likes, 1856 downloads, base_model Qwen/Qwen3.8-27B derivative, already excluded); new_qualifying_upstream_count = 1 (the derivative). | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |


## Next iteration (first action chosen)

1. m4mini is reachable but memory-full (145M unused, 4.49G swap used, resident llama-server RSS 8.17G on *:8030). Ask the owner for a short pause of that service (or wait for a memory window) before probing Qwen3-4B; do not stop a resident production service unprompted.
2. Keep the cheap retry of corrected m2max target `ssh mac-3` and HF discovery in the same batch.

No other class this repository can move today: coverage, internal-disk and pick-probe-qwen38-strata cells are exhausted with evidence; a2/gb10 are external constraints; production 1M inkling on m1u stays up unless the owner approves a stop window.
