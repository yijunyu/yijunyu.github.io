# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | exhausted | No longer unprobed: the m1u Qwen3.8-Flash-Next Strata pick row now carries both protocol checks. | Round 59: `strata install --family qwen --model IQ3_S --context 8192 --vision no --no-start --yes` downloaded/prepared the official IQ3_S pack (ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF @ 99bb8f7f; 54.82 + 28.80 GB; engine 0.1.70; MTP draft 0.889 GB). Bounded launch on 127.0.0.1:8090 (ctx 8192, mtp off, tune skip) served qwen3.8-flash-next-iq3_s; toolprobe passed 17x23 = 391 (1.04 s) and streaming get_weather {"city":"Paris"} (22.61 s; total 23.65 s). Note: probe uses Strata CLI 0.2.24 / engine 0.1.70 on the official IQ3_S pack, while the 51.0 tok/s pick row was measured on Strata 0.2.9 on an 88.8 GB pack. Record toolprobe-round59-qwen38-strata-official.json. | None; keep evidence if the pick row's 0.2.9 measurement is ever re-run on 0.2.24/0.1.70. |
| `other-host-probes` | open | Picks on other hosts cannot all be probed yet: **m2max is the `mac-3` laptop host per owner correction** (`ssh mac` in ~/.ssh/config is hostname localhost:2223, a local tunnel alias, NOT the M2 Max laptop); `mac-3` and `mac-3.ultrahub` (192.168.1.132) currently time out / host is down from both studio and m4mini, so m2max picks remain unprobed; m4mini ssh answers (rc 0), leaving its Qwen3-4B pick attackable; gb10 unreachable since 2026-12-08; a2 is another lane's Ascend host. | Round 61 obstacle_probe.py corrected: m2max_ssh_mac3 rc 255 `ssh: connect to host mac-3 port 22: Operation timed out`; `mac-3.ultrahub` resolves 192.168.1.132 but nc: Host is down, ping 100% loss, arp incomplete from studio; from mini same timeout; m2max_tcp_2223 localhost refused (`Host mac` alias); m4mini ssh rc 0. | Next iteration: retry `ssh mac-3` when the laptop is awake (or get the right alias/port), then probe its unprobed picks (MiniCPM-V 4.7, Muse Glimmer 30B, Qwen3-4B, Qwen3.6-35B-A3B, Laguna-S-2.1, DeepSeek-V4-Flash, Qwen3.8-Flash-Next MTP, etc.); meanwhile m4mini Qwen3-4B is reachable and can be attacked first. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | Round 60 obstacle_probe.py scan over four HF lists: only LoyalAI/loyal-6gb (created 2026-12-16, 333 likes, 1856 downloads, base_model Qwen/Qwen3.8-27B derivative, already excluded); new_qualifying_upstream_count = 1 (the derivative). | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |


## Next iteration (first action chosen)

1. Attack the reachable m4mini (`ssh Yijuns-Mac-mini.local`): inspect memory/processes and Qwen3-4B weights; if the resident Inkling leaves room, run a bounded probe for the m4mini Qwen3-4B row; otherwise record the exact memory obstacle.
2. Retry the corrected m2max target `ssh mac-3` (and `mac-3.ultrahub` if needed) before any GPU probe; the host was down at round-61 probe time. Keep HF discovery in the same batch.

No other class this repository can move today: coverage, internal-disk and pick-probe-qwen38-strata cells are exhausted with evidence; a2/gb10 are external constraints; production 1M inkling stays up unless the owner approves a stop window.
