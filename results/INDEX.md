# Results index

Every file here came from an executed run. None comes from a model under test; all implementations
decoded so far are the reference, the separately written implementation, and synthetic controls.
Stages, in order: V-A (TimerBench 2.0), V-B (2.1), preflight (2.2). "Current" means it reflects the
2.2 code. Older files are kept so the history can be checked; nothing was deleted because it failed.

## Decoder calibration and evaluation (Stage V-A, thresholds frozen since)

* `raw_cal.jsonl`: control instances on calibration seeds 101–105, produced by `validation/run.py
  generate cal`. Current.
* `calibration_protocol.sha256`: hash of `docs/CALIBRATION_PROTOCOL.md`, checked before every
  calibrate or evaluate run.
* `raw_eval.jsonl`, `evaluation.json`: first held-out evaluation, seeds 201–210. Gates G1–G4 passed;
  G5 (regression coverage of the invariant retention suite) **failed**.
* `retention_eval_round1_seeds301-305.*`, `retention_eval_round2_seeds306-310.*`,
  `retention_followup_checks.json`: the targeted work after G5 failed. A conditional retention suite
  was added, then two templates after round 1.
* `addendum1_protocol.sha256`, `raw_eval2.jsonl`, `eval2_generate.log`, `eval2_evaluate.log`,
  `evaluation_eval2.json`: the full second evaluation on fresh seeds 401–410 under Addendum 1. G1–G4
  and G5′ passed. G7 (the measure then called strict adoption) **failed**, with one genuine miss and
  seven ground-truth label errors.
* `evaluation_eval2.corrected-v2.json`: the same evaluation after the preflight fixed `run.py`, which
  had recorded the hash of `raw_eval.jsonl` instead of `raw_eval2.jsonl`. Only the hash fields differ.
  The original is kept.
* `failed_checks/`: the first calibration run and its config. Both are invalid because a stale bytecode
  file meant the decoder that ran was not the source on disk. Kept as a record.

Together the two evaluations give 0 false attributions in 33,760 factor decisions.

## Endpoint (Stage V-B)

* `endpoint_counterexamples.csv`, `endpoint_constant_strategies.csv`,
  `endpoint_constant_real_decoder.csv`: why the original adoption score was replaced. Under the old
  15-assignment design, a constant all-non-conventional policy scores 1.0. Under the 16-assignment
  paired design, constant policies have zero tracking, using simulated outcomes and outcomes from the
  real decoder.
* `independent_author_crossval.json`, `independent_author_crossval_101-201-401-501_plus_random.json`:
  the separately written implementation against the reference, 23,872 runs, 0 mismatches, plus the
  24-case audit. The second file is the rerun by the committed script.
* `independent_author_crossval_98765.json`: the same on a reviewer's seed, 2,768 runs, 0 mismatches.
* `addendum2_protocol.sha256`, `addendum2.json`, `addendum2.log`: the targeted re-test after the 2.1
  fixes. G5″ and G7′ **failed**, both only because of 3 false regression flags on a clean control
  (`indep_correct`, seed 503). The flags did not reproduce, and the only nondeterministic part of
  grading at the time was a wall-clock timeout, so host load is the likely cause. This failure stands: Addendum 2 has not been re-run
  in full.
* `addendum3_protocol.sha256`, `addendum3.json`: a narrower test of the clean controls under induced
  load, after the switch to CPU-time limits. G8 passed. This supports the explanation for Addendum 2's
  failure, but does not replace a full re-run.
* `leakcheck_seed101.json`: leakage checks on seed 101 before the 2.1 suite changes. Superseded.
* `leakcheck_seed101_v2.1.json`: the same under the current suites. `env/tb.py leakcheck --seed 101`
  reproduces it byte for byte.
* `leakcheck_all_seeds.json`: all 21 seeds. It found the invariant retention suite overlapping the four
  visible examples (5 exact and 23 canonical overlaps). Not fixed; see `LIMITATIONS.md`.
* `demo_episodes.json`: one demonstration episode per arm, run with scripted agents.

## Preflight (2.2)

* `stats/stats_nulls.csv`: rejection rates of the sign-flip test and of a t lower bound. The sign-flip
  test rejects 0.9–3.2% under three sharp nulls and 17.1% under a weak null where the sharp null is
  false.
* `power/tracking_power*.csv`, `power/signflip_power*.csv`: power for the tracking endpoint with a t
  test and with the sign-flip test. Power for the combined Phase 1 rule has **not** been computed.
* `power/timerbench_power*.csv`: power for the original adoption endpoint (Stage V-A). **Superseded**
  together with that endpoint; kept because the decision record cites it.
* `phase0_dryrun.json`: the whole Phase 0 workflow with scripted agents. The file was written about 30
  seconds before an unblinding category was renamed, so it shows the old label "agent implementation
  error (decoder agrees)". A re-run shows "implemented setting differs from target (decoder agrees)",
  with the same counts.
* `v1_defect_tests_FAILING.txt`: the regression tests run against the v1 instrument, where they fail
  as intended.
* `MANIFEST_2.2_sha256.txt`, `feasibility_protocol.sha256`: hashes at the 2.2 freeze, of the code and
  of `protocol/FEASIBILITY_PROTOCOL.md`. The manifest lists paths as they were in the research tree
  (`./timerbench/...`, `./docs/...`). Protocols that moved to `protocol/` are checked from there.
* `history_manifests/`: the Stage V-B package manifest, and the list of files the 2.2 patch left out.

A host preflight report (`env/preflight.py`) from my development machine is not included, because it
lists that machine's file paths. Its outcome is in `docs/decisions/PREFLIGHT_LEDGER.md` (item 5a).
