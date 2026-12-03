# Preflight resolution ledger (TimerBench 2.2)

Status values: **Resolved (executed)** means changed and tested in this preflight. **Clarified**
means wording or protocol only. Classes: **P0** = required before Phase 0; **P1** = required before
Phase 1; **NB** = non-blocking limitation; **FR** = future research.

| # | Issue (reviewer item) | Class | Resolution | Evidence |
|---|---|---|---|---|
| 1a | Pair cancellation was stated as exact in general | P0 | Resolved: exact only for fixed decoded outcomes; zero *expectation* for target-independent stochastic policies; symmetric under randomised orientation | `endpoint.py` (1)–(4); DECISION §5; `test_fixed_outcomes_cancel_exactly_but_stochastic_policies_only_in_expectation` |
| 1b | Effect of decoder errors | P0 | Resolved: they cannot create expected T for target-independent policies; they can attenuate or inflate T for target-dependent ones | `test_decoder_errors_cannot_create_tracking_...` (inflation example gives 0.5 with no correct implementation) |
| 1c | Decoded versus implemented behaviour | P0 | Clarified: T is an effect on the *decoded* setting; the implementation reading needs Phase 0 blind assessment | DECISION §5; FEASIBILITY "What the endpoint means" |
| 2 | "Strict adoption" is not full fidelity (reviewer counterexample, seed 98765) | P0 | Resolved: renamed `nc_diag_unanimous_and_cond_retained`; `diagnostic_consistency` added; Phase 0 reports tracking, diagnostic consistency, compositional correctness and retention separately, with no composite | `test_COUNTEREXAMPLE_diagnostic_unanimity_is_not_full_fidelity` reproduces T = 1, narrow = 1, compositional = 0, UNKNOWN |
| 3a | `make_episode` still used the seed-derived 15-assignment design | P0 | Resolved: `pick_z` refuses without an explicit dev/test index; experimental episodes only through `make-study`; `origin` recorded | `test_make_episode_deterministic_and_never_conventional` |
| 3b | Orientation fixed by canonical ordering; run order not randomised | P0 | Resolved: fair-coin orientation per pair; random run order; separate secrets for assignment, ids and evaluation | `test_schedule_orientation_and_order_are_randomised` (400 schedules) |
| 3c | Phase 0 command must give exactly 8 A + 4 N0 | P0 | Resolved: `make-study --arm-pairs A=4,N0=2` | `test_phase0_study_manifest_and_replay`; dry run |
| 3d | Repeated 8-byte "secret" | P0 | Resolved: `os.urandom(32)` per episode; the length is enforced | the same test checks 12 distinct 32-byte secrets |
| 3e | Grader-private manifest and deterministic replay | P0 | Resolved: `.grader/MANIFEST.json` (root 0600) plus `--from-manifest` | replay test: identical z, secrets, uids, suites, agent files |
| 4a | Which null the sign-flip test identifies | P1 | Clarified and executed: exact for the *sharp* no-response null, valid only because orientation is now randomised; invalid for the weak null (reviewer example rejects 17.1%) | `validation/stats_nulls.py` → `results/stats/stats_nulls.csv` |
| 4b | Average-effect claims | P1 | Specified: sharp-null rejection **and** t lower bound > 0; approximate with 8 pairs | FEASIBILITY Phase 1 |
| 4c | Power for that combined rule | P1 | Open: compute before Phase 1 | none |
| 4d | Missing power-generating code | P0 (reproducibility) | Resolved: exact code saved; all 4 CSVs regenerate byte-identically | `validation/power_tracking.py`, `power_signflip.py` |
| 5a | Deployment isolation not reproduced by the reviewer (no namespaces there) | P0 | Partly resolved: `env/preflight.py` must pass (PASS or explained WARN) **on the chosen deployment host**. On this dev host: all hard checks PASS; WARN for 2,002 unrelated readable files | `results/preflight_this_dev_host.json`; HARNESS_REQUIREMENTS §5 |
| 5b | TimerBench material readable by the agent on the dev host | P0 | Resolved: old package zips and the independent author's directory locked; preflight now FAILs on readable TimerBench material (shown with a negative control) | preflight negative control |
| 5c | Candidate code shares the harness interpreter; result-protocol manipulation | P0 detection; P1 stronger design | Detection resolved: host-side trace re-validation, marker, count and trailing-output checks, `protocol_anomalies` → manual review. Fresh child per program with a host parent is listed for P1 | `test_result_protocol_manipulation_is_detected` (forger and patcher) |
| 5d | Harness without unrestricted tools; credentials outside the sandbox | P0 | Specified and implemented as an interface (no model client) | `env/harness_interface.py`; HARNESS_REQUIREMENTS |
| 5e | Model and harness selection, deployment host | P0 | **Open: the person's decision.** No paid model was chosen or run | PHASE0_COMMANDS step 1 |
| 6 | Manual assessment of every decoded factor, blind; disagreement classes; static versus longitudinal | P0 | Resolved: `blind-pack`, `ASSESSMENT.json`, `unblind` with 5 categories plus adjudication; `summarize-study` reports static and longitudinal retention; AC2 requires zero adjudicated decoder errors | dry run: 48 factor decisions categorised |
| 7a | `example_programs_no_outputs.json` missing | P0 (repro) | Resolved: restored with the author's inputs; `selfcheck.py`: 0 failures | `controls/independent_author/` |
| 7b | Cross-validation runner missing | P0 (repro) | Resolved: `validation/crossval_independent_author.py`; reproduces 0/23,872 and the reviewer's 0/2,768 on seed 98765 | `results/independent_author_crossval_*.json` |
| 7c | `run.py` recorded `raw_eval.jsonl`'s hash for eval2 | P0 (repro) | Resolved: the hash of the dataset actually evaluated is recorded; corrected `evaluation_eval2.corrected-v2.json` (identical except the hash fields); original kept | the diff shows only those fields |
| 7d | Addendum 3 described as resolving Addendum 2 | P0 (wording) | Clarified: a narrower clean-control load-stability test; Addendum 2's gates stay formally failed | DECISION §7, §10 |
| 7e | Full rerun of Addendum 2's gates under the 2.1+ harness | P1 | Open | none |
| — | Decoder accuracy on real agent code | NB (it is Phase 0's question) | Measured by Phase 0 AC2; not a prerequisite | none |
| — | Lenient factor credit for factor-local defects; same-family independent author; external validity; oracle timing channel; historical leaderboard and wasm | NB | Unchanged; disclosed | DECISION §10 |
| — | Prior-framing factor; second environment; checkpoint branching; R0 control; human-authored implementation | FR | none | DECISION §10 |

**Stopping rule applied.** Every P0 item is resolved except 5e, which is the person's decision by
design. The instrument is frozen as **TimerBench 2.2** (`results/MANIFEST_2.2_sha256.txt`). No further
instrument development happens before Phase 0. After that, any change gets a version bump and an
effect statement, and Phase 0 data are used to find out whether the task and measures work on real
artifacts.

**Tests:** 85 passed and 5 strict xfails, after the last code change.
