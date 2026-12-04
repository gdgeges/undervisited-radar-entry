# Test Report — Undervisited Radar entry

Entry: `main.py` (Python 3.13, standard library only, offline, deterministic).
Competition: `u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4`
($500, entries close 2026-12-06 20:00 UTC).

## 1. Official kit check (grade-local)

Command (run from the unpacked kit directory; `python3.13` was not installed
on this machine, so a shim directory with `python3.13 -> python3.12` was put
on PATH only for this local run — the entry itself uses nothing beyond the
standard library and runs identically under 3.12 and 3.13):

```sh
node cli/makefun.mjs grade-local --kit . \
  --bot /home/hatch/workspace/makefun-hunt/undervisited-radar-entry \
  --driver process
```

Result: **13/13 tests passed, 100/100 points.** `L1 regrade reproduced byte
for byte` (both executions identical). No timing flag was raised.

## 2. Per-example checker scores

Command:

```sh
python3 tests/run_examples.py
# each case: python3 main.py <examples/input/<id>.in> <out>/<id>.out
# then: node examples/reference/checker/pack/main.ts <input> <reference> <answer>
```

| case | week kind | breakouts | picks | correct | score | bar 0.4 |
|------|-----------|-----------|-------|---------|-------|---------|
| ex1  | example   | 1         | 1     | 1       | 1.000 | pass |
| p01  | quiet     | 2         | 3     | 2       | 0.704 | pass |
| p02  | quiet     | 2         | 3     | 2       | 0.704 | pass |
| p03  | quiet     | 3         | 3     | 2       | 0.765 | pass |
| p04  | normal    | 5         | 3     | 2       | 0.509 | pass |
| p05  | normal    | 4         | 3     | 3       | 0.637 | pass |
| p06  | normal    | 7         | 3     | 3       | 0.586 | pass |
| p07  | viral     | 15        | 10    | 8       | 0.788 | pass |
| p08  | viral     | 14        | 10    | 8       | 0.867 | pass |
| p09  | viral     | 16        | 10    | 8       | 0.852 | pass |
| p10  | none      | 0         | 0     | —       | 1.000 | pass |
| p11  | none      | 0         | 0     | —       | 1.000 | pass |
| p12  | none      | 0         | 0     | —       | 1.000 | pass |

Total checker score **10.411 / 13**. Mean per-case runtime 0.06 s (cap 2 s).

## 3. Synthetic weeks (fresh draws, known outcomes)

Command: `python3 tests/synth.py` — generates simulated weeks from the
archetypes the rules describe (steady growers, one-day spikes, faders,
flats, new launches, late risers) with a known 30-day outcome, then runs
the entry on them.

Outcome: viral weeks produced 10 picks with 9–10 correct; quiet/normal
weeks produced 3 selective picks, all correct on 4 of 5 seeds; the dead
week produced an empty list, as required. Mean synthetic score 0.584.

Limitation: the generator's breakout counts ran hot (17–35 breakouts per
week instead of the real 0–18), so its absolute scores understate the
entry; it validates mechanics (empty on dead weeks, full 10 on viral
weeks, selective picks otherwise) and code robustness on fresh draws,
not ranking quality. Ranking quality is established by the 12 real
practice snapshots in section 2.

## 4. Determinism

- Each of the 13 examples was run twice via explicit paths; SHA-256 of
  the outputs matched on every case.
- The stdin/stdout path was run twice on p07; outputs identical.
- The official `grade-local` runs the entry twice per case and reported
  `L1 regrade reproduced byte for byte`.

## 5. Edge cases (stdin mode, all exit 0, no stderr)

- Empty games list → `{"ranked": []}`.
- All games at 25,000+ visits → `{"ranked": []}`.
- Single eligible growing game → picked.
- Records with missing fields (no name/creator/favorites/session) → handled,
  sensible pick.
- All-zero daily series → `{"ranked": []}`.

## 6. Input modes verified

- Explicit paths: `python3 main.py <in> <out>`.
- Grader mount mode: real `/input` and `/output` directories were created,
  two cases placed in `/input`, `python3 main.py` with no arguments wrote
  both `<id>.out` files; p08 scored 0.8669 (pass), p10 empty (correct).
- Env-var mode: `MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` (the variables
  the grader's process driver actually sets) — exercised by `grade-local`.
- stdin/stdout fallback.

## 7. Known gaps

- **Late risers are mostly unpredictable.** Games that are flat at the
  snapshot and start rising only inside the 30-day window carry almost no
  signal (only a weak favorites/session tilt). About a third of the
  practice breakouts are of this kind or are 1-day launches; the entry
  catches some as lottery picks in viral weeks but will miss most of them
  in quiet weeks. This is inherent to the simulation, not a bug.
- **Growth duration is random.** The fitted projection assumes 14 more days
  of growth (the median implied by practice breakouts); individual games
  range from ~8 to 30 days, so some strong-looking growers fizzle and some
  modest ones explode. The probability calibration accounts for this on
  average.
- **Week-type thresholds are fitted on 12 practice weeks.** Dead weeks
  read 0.848–0.882 and quiet weeks 0.984+ on established-games drift, so
  the 0.93 cutoff sits mid-gap; viral weeks read 1.232+ versus 1.126 max
  for normal weeks, so the 1.18 cutoff sits mid-gap. A hidden week landing
  inside a gap would degrade gracefully (fewer picks, or an empty list on
  a quiet week), not crash.
- **1-day launches are lottery tickets.** A launch with one big day breaks
  out about 15–28% of the time depending on its level; the entry ranks
  them by level and takes them only in lower slots.
- **No network, no randomness, no secrets.** The entry reads only the
  snapshot file and the two `MAKEFUN_*` directory variables.

## 8. Verification re-run and robustness fix (2026-12-04)

A fresh verification session re-ran everything end to end on the exact
commands in sections 1 and 2, at the pre-fix commit `d0d6ed0`:

- Official runner: `node cli/makefun.mjs grade-local --kit . --bot
  /home/hatch/workspace/makefun-hunt/undervisited-radar-entry --driver
  process` (same `python3.13 -> python3.12` PATH shim as section 1).
  Result: **13/13 tests passed, 100/100 points**, `L1 regrade reproduced
  byte for byte` — identical to the original run.
- Checker: `python3 tests/run_examples.py`. Result: **13/13 passes,
  total checker score 10.411 / 13**, with every per-case score matching
  the table in section 2 exactly. Baseline output SHA-256 hashes were
  recorded before any change.
- Synthetic weeks: `python3 tests/synth.py` after the fix below still
  reports mean score 0.584, matching section 3.

The same session critically re-read `main.py` and probed edge cases the
13 examples do not cover (all example snapshots have uniform-length,
fully populated `daily_visits` series). Two genuine crash bugs were
found and fixed:

1. `week_drift` took the series length from the first pooled game only
   and indexed every other game's series to that length. A snapshot
   whose established games have different-length `daily_visits` series
   raised `IndexError` and the program exited 1 with no output. Fix:
   the drift window now uses the minimum series length across the pool
   and treats a missing series as empty.
2. `game_features` converted daily values with `float(v)`, so a `None`
   entry inside `daily_visits` raised `TypeError` and the program
   exited 1. (`week_drift` already mapped `None` to 0; the per-game
   path did not.) Fix: daily values are now read as `float(v or 0)`,
   consistent with the drift path.

Both fixes are behavior-preserving on well-formed input: after the fix,
`tests/run_examples.py` still passes **13/13 with total checker score
10.411 / 13**, all 13 output files are byte-identical to the pre-fix
baseline hashes, and every previously crashing edge case above now
exits 0 with a valid `{"ranked": [...]}` answer. No scoring parameter,
threshold, or ranking logic was changed: tuning those against the 13
public examples would only overfit the practice set, with no evidence
of generalizing to the hidden weeks, so the fitted parameters were
left exactly as they were.

## 9. Notes for the finisher step

- Do NOT create a GitHub repository or submit from this build session.
- The entry is complete except for the submission-side steps: repository
  creation, `makefun check`, sealed recording, and the signed submit
  (all need the user present for the wallet signature).
- If the finisher uses `makefun init` for a source-bundle entry, run init
  in an EMPTY directory first (it refuses a directory that already holds
  a LICENSE), then copy these files in. The LICENSE here is the standard
  MIT text, identical in effect to the one init writes.
- Usage rows for the transcript bundle are in `muse-usage.jsonl`. The
  priced token rows live in the parent session record, not in this
  subagent's workspace; the finisher should take them from there.
- `tests/` is build scaffolding (example runner, synthetic-week
  generator). It may be dropped from the submitted repository to minimize
  compressed size; the graded program is `main.py` alone.
- Kit location used for validation:
  `/home/hatch/workspace/makefun-hunt/kit-undervisited-radar/`
- Requirements JSON read verbatim before building:
  `/home/hatch/workspace/goals/make-fun-bounty-task-participation/hidden_files/run-2026-12-04-1148/req/undervisited-radar-requirements.json`
