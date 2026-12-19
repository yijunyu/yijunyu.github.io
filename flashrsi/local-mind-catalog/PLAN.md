# local-mind-catalog obstacle plan — 2026-12-17

KPI contract: `flashrsi/local-mind-catalog/spec.json` (source-only, benchmark candidates-2026-12-17).
KPI definition (2026-12-17 revised): primary **V = probe-verified picks / picks** on reachable-scope boxes (m1u, m2max, m4mini, amd395; gb10/a2 excluded per owner), where a pick is a row with `pick=true` and verified means `probes.check_17x23 == pass` and `probes.tool_call == pass`. Secondary: **C** = covered/candidates (61/61 = 1.000); **B** = internal-disk weights (31.0 GB, floor 31.0). Current V = 23/23 = 1.000 after round 72 (m2max Laguna-S-2.1 probed with UD-Q2_K_XL on llama.cpp photon 527b671 after owner-approved closing of m2max user apps); out-of-scope picks gb10 Inkling-2-Mini, gb10 DeepSeek-V4-Flash, a2 DeepSeek-V4-Flash remain excluded. Round 73 new freeze candidates-2026-12-19.json adds five qualifying upstream models (NemoChonk-Nano, NemoChonk-Flash, Relic-Y2K-20B-Chat, Muse-Glimmer-1.5-30B, Matilda-Quokka-1-40B) -> C 64/66; round 74 covers Relic on m1u (llama.cpp aion Q4_K_M 298.22 t/s prefill / 30.39 tok/s decode) -> C 65/66; round 75 records explicit does-not-fit row for NemoChonk-Flash -> C 66/66 = 1.000.

## Obstacle classification (check against artifacts, never re-label to unblock)

| cell | state | obstacle | evidence | next action |
|---|---|---|---|---|
| `coverage` | exhausted | No uncovered candidate remains; coverage can change only when a new dated freeze adds a qualifying upstream model. | `kpi.py`: 61/61 = 1.000 over candidates-2026-12-17; discovery scan 2026-12-17 found only derivative LoyalAI/loyal-6gb (base Qwen3.8-27B), already excluded. | Re-run HF discovery in a batch round; do not reopen without a new qualifying upstream model. |
| `internal-disk` | exhausted | Remaining internal-disk bytes are duty-4 protected production/pick weights. | 31.0 GB / 6 files: production Inkling GGUF 8.67 GB, Inkling MLX 4-bit pick 17.3 GB (4 shards), Qwen3-8B pick 5.03 GB. Editors, ollama blob, Qwen3-4B, mmproj already on /Volumes/Data via symlinks. | None without owner approval to move production/pick weights. |
| `pick-probe-qwen38-strata` | exhausted | No longer unprobed: the m1u Qwen3.8-Flash-Next Strata pick row now carries both protocol checks. | Round 59: `strata install --family qwen --model IQ3_S --context 8192 --vision no --no-start --yes` downloaded/prepared the official IQ3_S pack (ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF @ 99bb8f7f; 54.82 + 28.80 GB; engine 0.1.70; MTP draft 0.889 GB). Bounded launch on 127.0.0.1:8090 (ctx 8192, mtp off, tune skip) served qwen3.8-flash-next-iq3_s; toolprobe passed 17x23 = 391 (1.04 s) and streaming get_weather {"city":"Paris"} (22.61 s; total 23.65 s). Note: probe uses Strata CLI 0.2.24 / engine 0.1.70 on the official IQ3_S pack, while the 51.0 tok/s pick row was measured on Strata 0.2.9 on an 88.8 GB pack. Record toolprobe-round59-qwen38-strata-official.json. | None; keep evidence if the pick row's 0.2.9 measurement is ever re-run on 0.2.24/0.1.70. |
| `other-host-probes` | exhausted | All reachable picks with a probe requirement are either probed or externally blocked: m4mini picks all probed (Qwen3-4B round 63; Inkling UD-IQ2_XXS check_17x23+tool_call round 66), m2max Qwen3-4B/MiniCPM-V 4.7 round 65 and Muse Glimmer 30B round 67 probed; remaining m2max Laguna-S-2.1 needs ~48 GB weights / 49.6 GB at 32K but m2max has user apps using 36-63G (0.1-5.2G unused) and closing user apps is not authorized; gb10 off and a2=910b out of scope per owner. | Round 67: copied studio muse-glimmer-30B-kquant-17gb.gguf (16,756,681,056 B sha256 7e9b74b7...c488d8) to m2max ~/models/muse/; m2max llama-server b1-76f46ad lacked muse-glimmer so copied photon build 527b671 + openssl@4 libs (install_name_tool @loader_path) to ~/llama-photon/bin; served ctx 8192 and toolprobe passed 17x23=391 (5.60 s) + streaming get_weather {"city":"Paris"} (16.51 s) total 22.11 s; row updated. Record toolprobe-round67-m2max-muse-glimmer.json. | None without owner authorization to close m2max user apps or a larger host for Laguna-S-2.1; keep gb10/a2 out of scope. |
| `new-candidate-discovery` | open (waiting on discovery gate) | No new qualifying upstream model as of 2026-12-17. | Round 68 discovery_gate.py scan over HF trending/likes/created/image-text lists: qualifying_count = 0, qualifying = []; same derivative LoyalAI/loyal-6gb excluded (base_model Qwen/Qwen3.8-27B derivative). `crsi wait` is now set: WAITING until "a qualifying new upstream model appears" checked by `python3 flashrsi/local-mind-catalog/discovery_gate.py` (exit 0 when a qualifying hit exists, currently exit 1). | Sleep until the gate exits 0; then open a new dated freeze, add the candidate(s), and predict coverage C'=(61+k)/(61+q). |

## Next iteration (first action chosen)

Campaign is at its fixed point (C=1.000, P=0, B=31.0 GB); only new-candidate-discovery remains open and is under `crsi wait` with `discovery_gate.py`. Do not take probe/disk rounds without an exogenous trigger: a qualifying new upstream model (gate exit 0) -> new dated freeze and coverage prediction; or an owner decision (m2max apps closed for Laguna-S-2.1, duty-4 weight set changed).

Exhausted cells with evidence: coverage, internal-disk, pick-probe-qwen38-strata, other-host-probes.

## Reachable experiment hosts (owner decision 2026-12-17)

Focus experiments on reachable hosts; do not let the blocked ultrahub slot gate idle work:

- **m2max** (`ssh -p 2333 -o User=yijunyu 127.0.0.1`, Yijuns-MacBook-Pro.local, M2 Max 64 GB, macOS 27.2.1): reachable; llama.cpp photon 527b671 copied to `~/llama-photon/bin`; Qwen3-4B, MiniCPM-V 4.7, Muse Glimmer 30B probed; Laguna-S-2.1 blocked by user-app memory unless apps are closed with owner approval. Keep user apps untouched by default.
- **m4mini** (`ssh Yijuns-Mac-mini.local`, Apple M4 16 GB, macOS 26.5.2): reachable; owner permits stopping existing services for probes; all picks probed (Qwen3-4B, Inkling-2-Mini UD-IQ2_XXS); resident Inkling launchd `com.local.inkling2-mini` restored on `*:8030` (PID 50439).
- **ultrahub / m1u**: only when an experiment truly needs the M1 Ultra; requires pausing the 1M Inkling production (`:8022`) before `crsi device acquire --host ultrahub --slots 1`. Do not acquire just to satisfy a round while waiting at the fixed point.
- **gb10**: off. **a2 = 910b**: out of scope for now per owner.

## Replan 2026-12-17 (active track: reachable-machine evidence)

Owner directive: focus on reachable machines for experiments if necessary; gb10 off; a2=910b out of scope; m4mini may stop existing services; ultrahub only for m1u-only approved work.

The primary KPI remains at its fixed point (C=1.000, P=0, B=31.0 GB). The previous WAIT state only watched for a new qualifying upstream model; this replan adds a narrow active track that uses reachable hosts without touching m1u production:

- **New cell `reachable-evidence`** (open; auxiliary evidence, no primary-KPI change): close remaining `Our checks` gaps on rows whose weights/services already exist on reachable hosts.
- **Immediate next action**: probe the m4mini resident `Inkling-2-Mini-Uncensored IQ2_M` row (`llama-server` already serving `*:8030`, no pause needed) through an ssh tunnel with its API key; record 17x23 and streaming get_weather on that row. This is the only remaining unprobed m4mini row with weights already on the host.
- **m2max Laguna-S-2.1**: still blocked by device memory (~48 GB weights / 49.6 GB at 32K vs 36-63G used by user apps); do not close user apps without explicit approval. Alternative: a memory-light mmap/CPU-stream experiment only if a suitable local GGUF exists and remains bounded.
- **Discovery**: keep `discovery_gate.py` in every round; when it exits 0, pause this auxiliary track, open a new dated freeze, and predict `C'=(61+k)/(61+q)`.
- **ultrahub**: no default lease; only if an m1u-only experiment is approved, pause Inkling and acquire `--host ultrahub --slots 1`.

Next action for `crsi go`: take a round for `reachable-evidence` starting with the m4mini resident Inkling Uncensored IQ2_M probe, with a prediction that primary KPI is flat and the row gains checks.

**Owner confirmed 2026-12-17:** keep the auxiliary evidence queue (current plan); primary KPI stays fixed and unchanged; proceed with the m4mini resident Inkling-2-Mini-Uncensored IQ2_M probe next.

## Round 69 completion — reachable-evidence exhausted

- Probed m4mini resident `Inkling-2-Mini-Uncensored IQ2_M` (launchd `com.local.inkling2-mini`, PID 50439, `*:8030`) via ssh tunnel + API key without pausing: 17x23 = 391 (3.41 s, reasoning present); streaming get_weather {"city":"Paris"} (4.57 s, finish tool_calls); total 7.98 s; service unchanged. Row updated.
- `reachable-evidence` exhausted: remaining reachable-host rows lack local weights; m2max Laguna-S-2.1 stays owner-memory-blocked (closing user apps not authorized); gb10 off/a2 out of scope.
- Restored `crsi wait` on `discovery_gate.py`; only open cell is `new-candidate-discovery`; primary KPI fixed at C 61/61 = 1.000, P=0, B=31.0 GB.

## Rounds 73-75 completion (2026-12-19)

- **Round 73:** discovery gate exited 0 (3 new releases) plus window recheck (Muse-Glimmer-1.5-30B, Matilda-Quokka-1-40B crossed threshold) -> new dated freeze `candidates-2026-12-19.json` with 66 candidates; C 61/61 = 1.000 -> 64/66 = 0.970; uncovered: NemoChonk-Flash-422B-A24B-Preview, Relic-Y2K-20B-Chat.
- **Round 74:** downloaded ngxson Relic-Y2K-20B-Chat Q4_K_M (14,976,230,976 B) to `/Volumes/Data/models/relic-y2k/`; llama.cpp main b1-e922afc Metal (architecture `aion`) on m1u, two llama-bench `-p 512 -n 128 -r 3` processes: prefill 298.22/298.54 t/s (lower 298.22), decode 30.39/30.50 tok/s (lower 30.39); greedy answer 1999; C 65/66 = 0.985.
- **Round 75:** explicit does-not-fit m1u row for NemoChonk-Flash-422B-A24B-Preview (smallest published 114.23 GB MLX-oQh2 + 3.09 GB KV at 32k = 129.05 GB needed > 128 GB; a2 format-gated); C 66/66 = 1.000. Fixed point restored; m1u Inkling 1M production restarted and verified n_ctx 1048576; `crsi wait` restored on discovery_gate.py.

## Round 76 — discovery-gate derivative false positive (2026-12-19)

- `crsi go` returned READY with `qualifying_count=1`: `unsloth/Muse-Glimmer-1.5-30B-GGUF` (created 2026-12-18, 159 likes).
- HF metadata check: `cardData.base_model = [meta-models/Muse-Glimmer-1.5-30B]`, tags include `base_model:quantized:meta-models/Muse-Glimmer-1.5-30B`; `meta-models/Muse-Glimmer-1.5-30B` is already a candidate in `candidates-2026-12-19.json`.
- Harness fix: `discovery_gate.py` now fetches per-hit `?expand[]=cardData&expand[]=tags`, checks `base_model` and `base_model:*` tags, and excludes quantisations/derivatives. Rerun: `qualifying_count=0`, exit 1; `crsi wait` restored on the gate.
- KPI unchanged: V 23/23 = 1.000, C 66/66 = 1.000, B 31.0 GB; no GPU measurement in this round.

