# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | exhausted | No longer unprobed: the m1u Qwen3.8-Flash-Next Strata pick row now carries both protocol checks. | Round 59: `strata install --family qwen --model IQ3_S --context 8192 --vision no --no-start --yes` downloaded/prepared the official IQ3_S pack (ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF @ 99bb8f7f; 54.82 + 28.80 GB; engine 0.1.70; MTP draft 0.889 GB). Bounded launch on 127.0.0.1:8090 (ctx 8192, mtp off, tune skip) served qwen3.8-flash-next-iq3_s; toolprobe passed 17x23 = 391 (1.04 s) and streaming get_weather {"city":"Paris"} (22.61 s; total 23.65 s). Note: probe uses Strata CLI 0.2.24 / engine 0.1.70 on the official IQ3_S pack, while the 51.0 tok/s pick row was measured on Strata 0.2.9 on an 88.8 GB pack. Record toolprobe-round59-qwen38-strata-official.json. | None; keep evidence if the pick row's 0.2.9 measurement is ever re-run on 0.2.24/0.1.70. |
| `other-host-probes` | exhausted | All reachable picks with a probe requirement are either probed or externally blocked: m4mini picks all probed (Qwen3-4B round 63; Inkling UD-IQ2_XXS check_17x23+tool_call round 66), m2max Qwen3-4B/MiniCPM-V 4.7 round 65 and Muse Glimmer 30B round 67 probed; remaining m2max Laguna-S-2.1 needs ~48 GB weights / 49.6 GB at 32K but m2max has user apps using 36-63G (0.1-5.2G unused) and closing user apps is not authorized; gb10 off and a2=910b out of scope per owner. | Round 67: copied studio muse-glimmer-30B-kquant-17gb.gguf (16,756,681,056 B sha256 7e9b74b7...c488d8) to m2max ~/models/muse/; m2max llama-server b1-76f46ad lacked muse-glimmer so copied photon build 527b671 + openssl@4 libs (install_name_tool @loader_path) to ~/llama-photon/bin; served ctx 8192 and toolprobe passed 17x23=391 (5.60 s) + streaming get_weather {"city":"Paris"} (16.51 s) total 22.11 s; row updated. Record toolprobe-round67-m2max-muse-glimmer.json. | None without owner authorization to close m2max user apps or a larger host for Laguna-S-2.1; keep gb10/a2 out of scope. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | Round 64 obstacle_probe.py scan over four HF lists: only LoyalAI/loyal-6gb (created 2026-12-16, 334 likes, 1856 downloads, base_model Qwen/Qwen3.8-27B derivative, already excluded); new_qualifying_upstream_count = 1 (the derivative). | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |


## Next iteration (first action chosen)

1. Run HF discovery for a new qualifying upstream model; if one appears, open a new dated freeze and cover it.
2. Otherwise the campaign is at its fixed point: C=1.000, P=0, B=31.0 GB; only an owner decision (close m2max apps for Laguna-S-2.1, change duty-4 weight set) or an exogenous new candidate can move it.

Open cells: new-candidate-discovery only; coverage, internal-disk, pick-probe-qwen38-strata and other-host-probes are exhausted with evidence.
