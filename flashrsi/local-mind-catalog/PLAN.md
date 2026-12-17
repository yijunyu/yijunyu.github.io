# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | open | m1u Qwen3.8-Flash-Next pick row (Strata 0.2.9, 88.8 GB GSQ-RCO-IQ3_S) still has no Our-checks probe: local UD-Q2_K_XL cannot substitute for the Strata IQ3_S artifact because Strata's native engine rejects it at load (`the model has no tensor output.weight`; tied output embeddings unsupported). Correct family is `qwen`; the official IQ3_S pack needs an **83.6 GB** download. | Round 58: `strata launch --family qwen --model IQ3_S --model-path /Volumes/Data/models/qwen38fn/UD-Q2_K_XL --plan` accepted own_files=true download 0; real launch failed at setup with `iq_pack.py` requiring BF16 (`output_hc_down.weight is Q8_0 ... use --compat-bf16`); ran `iq_pack.py --gguf <UD-Q2_K_XL shard1> --out /Volumes/Data/packs/iq3_s --compat-bf16` (19.6 s, 2.9 GB pack), relaunch failed at engine load (exit 1) with `strata metal: the model has no tensor output.weight`; preset deleted; no probes. | Next iteration: either spend the 83.6 GB / bandwidth to download Qwen3.8-Flash-Next IQ3_S via Strata (official untied output head) and probe, or mark the pick row as unprobed-by-artifact-absence with this evidence; do not retry `--model-path` with UD-Q2_K_XL. |
| `other-host-probes` | open | Picks on other hosts cannot be probed now. | 2026-12-17 obstacle_probe.py: m2max localhost:2223 TCP connection refused; gb10 unreachable since 2026-12-08 (2 picks); a2 DeepSeek-V4-Flash is another lane's Ascend host; m4mini has Inkling tool_call missing and Qwen3-4B unprobed with tight memory (inkling resident). | Re-probe m2max ssh and mini capacity in the next batch; skip a2. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | obstacle_probe.py scan 2026-12-17: only LoyalAI/loyal-6gb (created 2026-12-16, 326 likes, base_model Qwen/Qwen3.8-27B derivative, already excluded). | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |

## Next iteration (first action chosen)

Batch the two cheap re-probes in ONE iteration (independent, no shared instrument):
1. Re-probe m2max ssh (`ssh -o ConnectTimeout=3 mac true`) and HF discovery (new qualifying upstream models since 2026-12-17).
2. Meanwhile attack the one m1u obstacle: check whether `Qwen3.8-Flash-Next-GSQ-RCO-IQ3_S-00001-of-00002.gguf` (88.8 GB) is obtainable via Strata's feed/HF; if yes download, serve with Strata, run toolprobe.py, attach probes to the m1u Strata pick row with a note on engine/file; if no, record the obstacle evidence without a fake probe.

No other class this repository can move today: coverage and internal-disk cells are exhausted with evidence; a2/m4mini/gb10 are external constraints; production 1M inkling stays up unless the owner approves a stop window.
