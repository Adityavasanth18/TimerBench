# Reproducing the results

Every command here was run on 3 December 2026, as root, from a fresh copy of this repository under
`/srv` (not `/tmp`, which the sandbox replaces with a private directory). The machine had 2 CPUs,
Python 3.13.18, numpy 2.5.3, scipy 1.18.1, pandas 3.0.5 and pytest 9.1.1. Times are wall clock on that
machine. "Identical" means byte for byte, checked with `cmp` or sha256.

`calibrate`, `evaluate`, the cross-validation, `stats_nulls.py` and the dry run write their outputs over
the shipped files in `validation/` and `results/`. To compare against the shipped versions, work in a
second copy.

Some older documents say to run commands "from `timerbench_v2/`". That was the directory name in my
research tree; it is the root of this repository.

## Quick checks (under two minutes each)

| Command | What it does | Result of the check |
|---|---|---|
| `python3 -m pytest -q` | all tests, including sandbox tests (needs root, `unshare`, `setpriv`) | 85 passed, 5 xfailed, 19 s |
| `python3 validation/run.py calibrate` | rebuilds `validation/decoder_config.json` from `results/raw_cal.jsonl` | identical |
| `python3 validation/run.py evaluate` | rebuilds `results/evaluation.json` | every number identical; see note 1 |
| `python3 validation/run.py evaluate eval2` | rebuilds `results/evaluation_eval2.json` | identical to `evaluation_eval2.corrected-v2.json`; see note 1 |
| `python3 validation/crossval_independent_author.py 98765` | separately written implementation vs reference | identical, 8 s |
| `python3 validation/stats_nulls.py results/stats` | sign-flip test under sharp and weak nulls | identical, 18 s |
| `python3 env/tb.py leakcheck --seed 101 --out /tmp/leak.json` | leakage checks, all arms and assignments | identical to `results/leakcheck_seed101_v2.1.json` |
| `python3 env/phase0_dryrun.py` | full Phase 0 workflow with scripted agents (root) | same summary; see note 2. 90 s |

Note 1. The shipped evaluation files were written before the preflight fixed what `run.py` records
about its input. A re-run adds a `raw_dataset_file` field, and for `eval2` it records the hash of
`raw_eval2.jsonl` rather than `raw_eval.jsonl`. No gate, count or rate changes.

Note 2. Each dry run draws fresh study secrets, so episode ids, run order and the individual scores of
the four scripted no-information episodes change from run to run. Pair scores, control scores,
category counts and acceptance inputs are identical. The shipped file has an older name for one
unblinding category (`results/INDEX.md`).

## Longer runs

| Command | Time | Result of the check |
|---|---|---|
| `python3 validation/run.py generate cal` | 2.5 min | see note 3 |
| `cd results/power && python3 ../../validation/power_signflip.py` | 1.2 min | both CSVs identical |
| `cd results/power && python3 ../../validation/power_tracking.py` | 1.5 min | both CSVs identical |
| `cd results/power && python3 ../../validation/power_sim.py` | 4.7 min | both CSVs identical (superseded endpoint) |
| `python3 env/preflight.py --out /srv/preflight.json --episodes-base /srv/tb-preflight` | 10 s | see note 4 |

The power scripts write into the current directory, so run them from `results/power` (or a scratch
directory) to compare.

Note 3. Regenerating the calibration data under the current code reproduces every probe statistic
that calibration uses. 65 of 1,540 records differ in the hash of the generated control source, and 4
in their ground-truth label. Both come from the 2.1 correction to the `compare_event_on_wrap` defect
generator. Calibrating on the regenerated file gives identical thresholds; 4 decisions move from
"defect credited" to "correct". `generate cal` overwrites `results/raw_cal.jsonl`, so run it in a copy.

Note 4. The preflight checks whether the host is fit to run agents. On my development machine it
returned FAIL at first, correctly: a working copy of this repository elsewhere on the machine was
readable by the agent's user id. After I removed world access from that copy it returned WARN, with
all hard checks passing. The warning is about roughly 2,000 unrelated readable files. Run agents only
on a disposable host that holds nothing but this repository and the episodes.

## Not re-run for this release

* `python3 validation/run.py generate eval` and `generate eval2` (the held-out raw data, 10 seeds each).
  The same code path as `generate cal`; the stored files are what the evaluations used.
* `validation/addendum2.py` and `validation/addendum3.py`. Addendum 2 is the formally failed test, and
  re-running it without the full prespecified re-run would not settle anything. Addendum 3 creates CPU
  load on purpose.
* `validation/retention_eval.py` (Stage V-A rounds).
* `python3 validation/crossval_independent_author.py` with no arguments (four seeds plus random
  programs). Its seed-98765 subset was re-run above.
* The Stage IV GBA Eval regrading in `history/stage4_gba_eval/`. It needs the upstream repositories at
  the commits in `history/stage4_gba_eval/evidence/MANIFEST.md`, a Rust toolchain and several hours.

## Checking the frozen code

`results/MANIFEST_2.2_sha256.txt` lists the 2.2 code by its research-tree paths. In this repository,
39 of the 40 code files listed there are identical. The exception is `tests/test_v1_defects.py`, where
the path to the v1 instrument was changed to the new layout (CHANGELOG, "Release packaging").
`MANIFEST.sha256` at the root lists every file in this release.
