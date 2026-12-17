# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
Current KPI: C = 61/61 = 1.000; Pareto pick changes 0; internal-disk weights 31.0 GB.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | open | m1u Qwen3.8-Flash-Next pick row (Strata 0.2.9, 88.8 GB GSQ-RCO-IQ3_S) has no Our-checks probe: its file is not on any disk, and Strata rejects local Qwen3.8-Flash-Next-Q2.gguf / UD-Q2_K_XL for the `swift` family (offers only IQ2_XS, IQ3_XXS, IQ3_S). | `strata models import --plan` on UD-Q2_K_XL: ok as local_gguf_candidate but launch --plan error: "Swift 1.5 has no size UD-Q2_K_XL. It offers: IQ2_XS, IQ3_XXS, IQ3_S."; `find /Volumes/Data` no GSQ-RCO-IQ3_S file; local Strata engines 0.1.55/0.1.66/0.1.70, no 0.1.72. | Next iteration attacks this first: obtain the IQ3_S 88.8 GB artifact (or a Strata pack for swift IQ3_S), serve via Strata 0.2.24/engine 0.1.70, run toolprobe.py; record probe note if engine/file differ from the 0.2.9 pick row. |
| `other-host-probes` | open | Picks on other hosts cannot be probed now. | m2max (`localhost:2223`) ssh refused; gb10 unreachable since 2026-12-08 (2 picks); a2 DeepSeek-V4-Flash is another lane's Ascend host; m4mini has Inkling tool_call missing and Qwen3-4B unprobed with tight memory (inkling resident). | Re-probe m2max ssh and mini capacity in the same batch round; skip a2. |
| `new-candidate-discovery` | open | No new qualifying upstream model as of 2026-12-17. | Last scan: 3 lists, 2026-12-15..17; only LoyalAI/loyal-6gb (derivative) qualified by likes. | Re-run discovery in every batch; if a qualifying upstream model appears, open a new dated freeze and predict C accordingly. |

## Next iteration (first action chosen)

Batch the two cheap re-probes in ONE iteration (independent, no shared instrument):
1. Re-probe m2max ssh (`ssh -o ConnectTimeout=3 mac true`) and HF discovery (new qualifying upstream models since 2026-12-17).
2. Meanwhile attack the one m1u obstacle: check whether `Qwen3.8-Flash-Next-GSQ-RCO-IQ3_S-00001-of-00002.gguf` (88.8 GB) is obtainable via Strata's feed/HF; if yes download, serve with Strata, run toolprobe.py, attach probes to the m1u Strata pick row with a note on engine/file; if no, record the obstacle evidence without a fake probe.

No other class this repository can move today: coverage and internal-disk cells are exhausted with evidence; a2/m4mini/gb10 are external constraints; production 1M inkling stays up unless the owner approves a stop window.
