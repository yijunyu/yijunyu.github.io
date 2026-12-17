# local-mind-catalog — closed-form obstacle analysis (2026-12-17)

Written before continuing CRSI, from the current contract and artifacts (no new measurement).

## 1. State and objective

Let the newest frozen benchmark be

- `F = candidates-2026-12-17`, `N = |F| = 61`.
- For each candidate `i ∈ F`, `x_i = 1` iff there is a measured row or an explicit
  does-not-fit row; `x_i ∈ {0,1}`.
- `K = Σ_{i∈F} x_i = 61` and `C = K / N = 1.000`.

The three tracked KPI components are:

1. `C = K/N` (maximise; current 61/61 = 1.000)
2. `P =` number of Pareto pick-rank changes on the 2026-12-15 pick set
   (stability target; current 0)
3. `B = Σ_{f∈S} |f|` over files >100 MB on internal paths
   (`~/models`, `~/.cache/huggingface`, `~/.cache/tqllm`, `~/.ollama/models`;
   current 31.0 GB)

## 2. Coverage obstacle is an absorbing boundary

`C = 1` is the global maximum since `x_i ≤ 1` and `K ≤ N`. Therefore

- `ΔC ≤ 0` under every possible campaign action on this freeze.
- `C` can change only by changing the denominator `N` (a new dated freeze):
  for `q` newly added candidates with `k` covered,

  ```
  C' = (K + k) / (N + q) = (61 + k) / (61 + q)
  ```

  - if `q = 0`: `C' = 1` (no change);
  - if `q > 0` and `k < q`: `C' < 1` (a new uncovered candidate reduces C;
    it is not an improvement, it is a new coverage obligation);
  - `C' > 1` is impossible.

Discovery predicate observed in rounds 56/60/61/64:
`H(t) = {LoyalAI/loyal-6gb}` (created 2026-12-16, likes 333–334, 1856 downloads,
`base_model = Qwen/Qwen3.8-27B` derivative). It is excluded by the upstream rule,
so the qualifying new-candidate count is `q_qual = |H \ derivatives| = 0`.
Closed-form conclusion: `C` stays 1.000 **until an exogenous qualifying upstream
release creates a new freeze**; no probe or code edit can raise it.

## 3. Internal-disk obstacle is an exact duty-4 lower bound

The audited internal file set `S` has exactly six files >100 MB (31.0 GB):

| bytes class | size (GB) | duty-4 role |
|---|---:|---|
| production Inkling GGUF `Inkling-2-Mini-Uncensored-AD-IQ2_M.gguf` | 8.67 | live `:8022` 1M service |
| Inkling MLX 4-bit pick (4 shards: 5.33 + 5.03 + 4.98 + 1.96) | 17.30 | m1u pick weights |
| Qwen3-8B pick `Qwen3-8B-Q4_K_M.gguf` | 5.03 | m1u pick weights |
| **B_floor** | **31.00** | protected |

So

```
B - B_floor = 31.0 - (8.67 + 17.30 + 5.03) = 0.0 GB
```

All remaining >100 MB files are duty-4 protected; 10 external symlinks
(56.1 GB) already live on `/Volumes/Data` and are excluded from `B` by definition.
Closed-form conclusion: `B` can decrease only if the duty-4 set changes or the owner
approves moving one of the six protected files; no measurement or cleanup can reduce
`B` below 31.0 GB. New downloads (e.g. the 83.6 GB official IQ3_S pack) go to
`/Volumes/Data` and add `0` to `B`.

## 4. Pareto-pick obstacle is already at its fixed point

`P` is a deterministic function of the frozen rows' four axes (decode, memory at
tier context, context, coding score); probes add correctness checks, not new decode
numbers. With the row set frozen, `P = 0`. Since `P` is a count of changes
(`P ≥ 0`), `P = 0` is its minimum; no closed-loop action can make it strictly
smaller without changing the row data or the Pareto axes.

## 5. Remaining open cells: reachability / ownership constraints

Define the reachability predicates:

- `R_m2max(t) = resolve(mac-3) ∧ TCP:22(mac-3) ≤ timeout ∧ ssh_auth`
  (`mac` in `~/.ssh/config` is `localhost:2223`, a tunnel alias, **not** the M2 Max).
  Measured `R_m2max = 0` at rounds 61 and 64 for both `mac-3` and
  `mac-3.ultrahub` (192.168.1.132; ping loss/`nc` host down). No campaign-side
  action can make `R_m2max = 1`; it requires the laptop awake/network.
  Once `R_m2max = 1`, four m2max picks are probeable in `O(1)` rounds
  (MiniCPM-V 4.7, Muse Glimmer 30B, Laguna-S-2.1, Qwen3-4B) plus the
  Inkling-2-Mini UD-IQ2_XXS tool_call gap; none changes `C`, `B`, or `P`.
- `R_gb10 = 0` (unreachable since 2026-12-08; 2 picks) and `a2` is another lane's
  Ascend host: ownership boundary, not a campaign obstacle.
- m4mini is reachable (`R_m4mini = 1`). Its probe feasibility predicate is

  ```
  headroom ≥ footprint(model) + KV(ctx) + safety_margin
  ```

  Observed before the pause: 15G used / 145M unused, swap 4485.75/5120 MB,
  resident Inkling `llama-server` PID 3471 RSS 8.17 GB on `*:8030` → no headroom.
  With the owner-approved `launchctl bootout`, the resident set was freed and
  Qwen3-4B passed both checks in 1.28 s; the service was restored
  (PID 43623, RSS 8.97 GB, `*:8030`). The only remaining m4mini pick gap is the
  `tool_call` check on Inkling-2-Mini UD-IQ2_XXS (its `check_17x23` already
  passes); it requires a second pause/weight load and is also non-binding for
  `C`, `B`, `P`.

## 6. Closed-form verdict

Under the current contract the campaign is at a fixed point:

```
(C, P, B) = (1.000, 0, 31.0 GB) = (C_max, P_min, B_floor)
```

Any further CRSI round inside the current freeze and ownership rules has

```
ΔC = 0, ΔP = 0, ΔB = 0.
```

The only events that can break the fixed point are exogenous:

1. a new qualifying upstream model → new dated freeze (`q > 0`), then coverage
   must be re-earned for the new candidates;
2. `mac-3` (M2 Max) awake/reachable, or gb10 back, for probe-completeness only;
3. owner decision to move one of the six duty-4-protected files, or approve a
   second m4mini pause for the optional Inkling tool_call probe.

Therefore continuing CRSI without one of these events is polling, not progress;
the honest next state is `WAIT` on an exogenous trigger (new qualifying release
or mac-3 reachability/owner decision), not repeated probe rounds.

## 7. Host-routing rule (owner decision 2026-12-17)

When an experiment is actually needed (new candidate, new probe, or owner decision), route it to a reachable host without stopping m1u production when possible:
`m2max` (localhost:2333 user yijunyu) and `m4mini` (Yijuns-Mac-mini.local) first; `ultrahub` only for m1u-only work after pausing the 1M Inkling service and acquiring the slot; `gb10` off and `a2=910b` out of scope. This does not change the fixed point `(C, P, B) = (1.000, 0, 31.0 GB)`, but removes the ultrahub lease gate as a reason to block reachable-host experiments.

## 8. Replan 2026-12-17

The fixed point is unchanged; the campaign adds one auxiliary, non-KPI cell `reachable-evidence` for closing `Our checks` gaps on reachable hosts that already hold weights/services (starting with m4mini's resident Inkling-2-Mini-Uncensored IQ2_M on `*:8030`). Discovery remains the only primary-KPI trigger; m2max Laguna-S-2.1 remains owner-memory-blocked; gb10/a2 remain out of scope.
