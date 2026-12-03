# Changelog: Stage IV instrument (v1) → Stage V-A (v2)

The Stage IV v1 files are preserved unchanged in `../instrument/` (`timerbench.py`, `results_seed7.json`,
`results_seed11.json`, `results_v1_failed_checks.json`). v2 is a new package in `timerbench_v2/`. Every
failed check from this stage is preserved in `results/failed_checks/` or in the round-numbered result
files.

## Reviewer-reported defects: failing regression tests first, then fixes
Tests: `tests/test_v1_defects.py`, run against v1. All 5 failed (`results/v1_defect_tests_FAILING.txt`);
they are kept as strict xfail, so an unexpected pass on v1 fails the suite.

| # | Defect (v1) | Test that failed on v1 | v2 fix | v2 regression tests |
|---|---|---|---|---|
| 1 | `decode()` always returned an assignment: all-invalid outputs got one, and ties were broken silently | `test_v1_decoder_abstains_on_entirely_invalid_outputs`, `test_v1_decoder_reports_ties` (exact tie) | `decoder.py`: BUILD_FAILURE / INVALID / EVALUATED episodes; per-factor UNKNOWN / AMBIGUOUS / INCONSISTENT; assignment UNKNOWN / AMBIGUOUS (tied set reported) / IDENTIFIED; absolute vote and agreement minimums; top-vs-second margin; per-timer consistency; thresholds calibrated under a prespecified protocol | `test_defect_regressions.py`: 6 decoder tests |
| 2 | Reference cache keyed by `(zkey, suite_name)` returned stale traces | `test_v1_cache_not_stale_across_seeds` | `cache.py`: per-program content address = sha256(assignment, program, reference version, protocol version), with a stored-content check | 4 cache tests, including a 5-seed same-process test |
| 3 | R-arm evidence (all 7 diagnostic programs and their outputs) was reused in decoding; a lookup table got full credit (16/16) | `test_v1_disclosed_programs_not_used_for_decoding`, `test_v1_lookup_table_without_implementation_gets_no_adoption_credit` | `suites.py`: 6 separated suites; the disclosed set is fixed, versioned and never scored; hidden probes come from different templates, are regenerated per seed, and have 0 exact or canonical overlap (enforced); 4 lookup-table controls | 2 tests, plus `lookup_*` families in validation |

## Semantics changes (reference audit)
* **Start latency redefined (D3, per direction).** Values are `t+2` (enabling write at cycle t, cycle
  t+1 unclocked, first count at t+2) and `t+1`. v1 used "start = 0 or 2", where "2" meant the first
  count at t+3 and the documentation said "two cycles after enable". That ambiguity is removed.
* **Cascade and start latency.** v1 never decremented the start counter of a cascaded timer, so a
  stale delay could apply later if the cascade bit was cleared. In v2 the latency elapses on every
  cycle while enabled, and cascaded counting is never delayed (S7, D3).
* **Buffered RELOAD on re-enable.** v1 left a buffered value pending across disable/enable (it was
  then committed at the next event, not at enable). v2 commits it at the enable transition before
  COUNT is loaded (D2), and disabling keeps it.
* **Common behaviour moved into SPEC.md (identical in every arm).** v1's neutral DEVICE.md carried
  real information that arm A lacked: reset values, IRQ event times in cycles, and the tick model.
  v2 puts all assignment-invariant rules (S1–S11) in SPEC.md. The neutral DEVICE.md now only names
  D1–D4 as undocumented.
* **Buffering wording removed from the shared SPEC.md** (found by the leakage check
  `factor_tokens_in_non_A_text`). S8 and S10 had mentioned a "buffered" RELOAD value in text every
  arm receives. That hints at the shadow setting without revealing z. The wording moved to the
  D2-shadow text.
* **Executable audit.** 24 clause-tagged boundary cases with hand-derived expectations, checked
  against the reference and an independently written implementation on every applicable assignment
  (`tests/test_spec_audit.py`). A mutation check found the audit blind to one injected defect
  (cascade with a disabled predecessor); a boundary case was added, and all 12 injected defects are
  now caught.

## Defects found during this stage
* **Stale bytecode in the harness (critical).** Candidates were imported through the bytecode cache.
  A file re-written at the same path with equal size and mtime ran the previous code. The first
  calibration run was invalid as a result: 37 "false attributions" were really mislabelled controls.
  The invalid data and config are preserved in `results/failed_checks/`. Fix: compile from current
  bytes, with no bytecode reads or writes (`harness.load_class`). Regression test:
  `tests/test_harness.py::test_same_path_same_size_same_mtime_is_not_stale`. The calibration was then
  rerun on the same seeds, under the unchanged frozen protocol.
* **Retention coverage gap (prespecified gate G5 failed).** The assignment-invariant retention suite
  detected only 77.5% (calibration-type) and 0% (held-out) of shared regressions, because every
  counting observation depends on D1. Added an *assignment-conditional* retention suite, scored
  against the reference for the decoded assignment when all four factors are decoded. This changes
  regression scoring only; the decoder and its thresholds are unchanged. It was re-tested on fresh
  seeds 301–305 (round 1) and, after two templates were added, 306–310 (round 2); see
  `results/retention_eval_round*`.
* **Harness timeout rule.** Ten consecutive timeouts mark the remaining programs `timeout`
  (`detail: skipped_after_consecutive_timeouts`). A first version that stopped after 3 timeouts
  turned a partially working artifact into a mostly-timeout one; it was relaxed before any data were
  collected.
* **Sandbox hardening found by tests.** World-writable host directories (`/tmp`, `/var/tmp`,
  `/dev/shm`, `/run/lock`, `/var/lib/php/sessions`) are now private tmpfs. A PID namespace was added.
  The Stage IV package (which contains the v1 reference) is locked to root along with the v2 package.
  The interface check reads `/proc/net/dev`, because `/sys/class/net` shows the host's interfaces
  inside a network namespace.

## Addendum 1 run (seeds 401–410, all 28 families, frozen decoder) — `results/evaluation_eval2.json`
* G1–G4 pass again; G5′ passes: regression flagged in 97.2% of 320 adopt-plus-regress instances,
  with 0 false flags on defect-free controls.
* **G7 failed (kept as failed).** Strict adoption gave 8 credits not matching a `def` truth label.
  * 7 are a ground-truth labelling error. `compare_event_on_wrap` is labelled active for every
    compare-mode z, but under D2 = shadow the counter can never exceed RELOAD. The defect is then
    behaviourally inert: 0 mismatches against the reference in 5,600 program × z runs, measured
    *before* this run (`results/retention_followup_checks.json`).
  * 1 is a genuine miss. `rc_also_w1c` (z = compare/immediate/t+2/rc, seed 401) was credited `rc`
    with 16/16 probe votes and perfect conditional retention, because that seed's probes and
    retention programs never exercised an IF write in a way that distinguishes the defect.
  * Per this addendum, nothing was changed in this stage. The fixes (correct the predicate; add
    IF-write-then-read probes to conditional retention) are listed in BLOCKERS.md.
* Known issue found by the all-seed leak check (`results/leakcheck_all_seeds.json`). The invariant
  retention generator does not exclude the 4 visible examples: 5 exact and 23 canonical overlaps
  across 21 seeds. Retention is assignment-invariant and never decoded, so adoption is unaffected,
  but retention is slightly inflated. Not changed in this stage.

## Metadata changes outside timerbench_v2
`env/tb.py` sets the historical Stage IV workspace (the Stage IV package, which contains the v1 reference) and
`timerbench_v2/` to mode 0700, owner root, so the agent uid cannot read them. No Stage IV file
content was modified.


# Stage V-B (TimerBench 2.1)
| Change | Uncertainty it resolves | Evidence |
|---|---|---|
| Primary endpoint replaced: non-conventional adoption Y → tracking T (`timerbench/endpoint.py`); Y kept as `adoption` (deprecated) | Y gave 1.0 to a constant all-non-conventional implementation, so it measured defaults, not responsiveness | `tests/test_endpoint.py`; `results/endpoint_*.csv` |
| Randomisation over all 16 assignments in complementary pairs (`tb.py antithetic_schedule`, `make-study`) | The 15-assignment design biases even T (±0.067) | enumeration; schedule balance test |
| Per-episode secret → suite seed, uid; z from the study schedule | Public code + small integer seeds made hidden suites and z predictable | `test_secret_controls_suites_and_uid` |
| Per-episode uid, 0700 workspace, unlistable base, oracle socket 0600; graded code uses a separate uid | A shared uid let concurrent episodes read each other's DEVICE.md or query each other's oracle | `test_cross_episode_isolation`, plus a shared-uid negative control |
| Provenance tiers vendor / community / inspired / synthetic; `start` and `rc` downgraded to inspired; `assignment_provenance()` | v2.0 overclaimed "documented" for interpreted or composite settings | `docs/PROVENANCE.md` |
| Spec 2.1.0: 12 ambiguity resolutions (wording only) | A separately authored implementation listed 13 ambiguities; agents could resolve them differently | `controls/independent_author/`; cross-validation 0 / 23,872 mismatches |
| `compare_event_on_wrap` activity predicate corrected | 7 of 8 G7 "false credits" were label errors | `results/retention_followup_checks.json` |
| Conditional retention gains IF write-then-read with bits pending in both period modes (suites 2.1.0; diagnostic and compositional unchanged) | The genuine G7 miss (`rc_also_w1c`) | 0/24 strict credits after the fix (the first fix attempt gave 4/24) |
| Harness: per-program **CPU-time** limit, 20× wall backstop (tb-exec-2.1.0) | Addendum 2 false flags; grading outcomes must not depend on host load | Addendum 3 G8 pass under induced load |
| `grade-control` subcommand | The feasibility protocol needs instrument-in-the-loop baselines | smoke test: pair scores of constants = 0 |

**Effect on earlier findings.** The decoder thresholds and the diagnostic and compositional suites are
unchanged, so G1–G4 (0 false attributions in 33,760 held-out factor decisions) still hold for the
decoder. The v2.0 *primary-endpoint* claims and power analysis (docs/PROTOCOL.md §3–6) are
**superseded** by DECISION.md and FEASIBILITY_PROTOCOL.md. The v2.0 "12 hardware-class assignments"
statement is withdrawn: the honest split is 12 inspired and 4 synthetic. Addendum 2's failure is
preserved (`results/addendum2.json`).


# Preflight (TimerBench 2.2)
The changes and their evidence are recorded item by item in `docs/decisions/PREFLIGHT_LEDGER.md`.
The frozen code is listed in `results/MANIFEST_2.2_sha256.txt`.


# Release packaging (3 December 2026; no instrument change)
The research tree was reorganised into a public repository. No code that runs in grading, decoding or
validation was changed, and the instrument version stays 2.2.
* `tests/test_v1_defects.py`: the path to the v1 instrument now looks in `history/v1_instrument/` first,
  then in the old location `../instrument/`. It skips, rather than errors, if neither exists. Test
  outcomes are unchanged: 85 passed, 5 xfailed.
* Files moved: protocols to `protocol/`, decision records to `docs/decisions/`, superseded documents
  to `docs/history/` (renamed with their version), the v1 instrument to `history/v1_instrument/`, and
  the Stage IV material to `history/stage4_gba_eval/`.
* `history/stage4_gba_eval/derived/*_chronology.json` were replaced by `*_chronology_redacted.json`,
  without the command snippets copied from unlicensed transcripts.
* Added: `README.md`, `BRIEF.md`, `LIMITATIONS.md`, `CITATIONS.md`, `RELEASE_CHECKLIST.md`,
  `EXCLUDED.txt`, `requirements.txt`, `docs/REPRODUCING.md`, `results/INDEX.md`, `history/README.md`,
  `MANIFEST.sha256`, and the GBA Eval MIT notice next to the Stage IV patch.
* Earlier documents still refer to `timerbench_v2/` and `../instrument/`. These are the research-tree
  locations, now the repository root and `history/v1_instrument/`.
