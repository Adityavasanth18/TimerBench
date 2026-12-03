# Progress manifest

## Preflight (TimerBench 2.2): **READY FOR PHASE 0 — MODEL AND HARNESS SELECTION REQUIRED**
* Every P0 item in `PREFLIGHT_LEDGER.md` is resolved, apart from choosing the model, harness and
  deployment host, which is the person's decision.
* Instrument frozen: `results/MANIFEST_2.2_sha256.txt`; protocol: `FEASIBILITY_PROTOCOL.md` (v2.2).
* Exact commands: `PHASE0_COMMANDS.md`; verified end to end by a dry run with scripted stand-in agents
  (`results/phase0_dryrun.json`).
* Tests: 85 passed, 5 strict xfails.

---

# Progress manifest

## Stage V-B (TimerBench 2.1): verdict **READY FOR A SMALL AGENT FEASIBILITY STUDY**
Scope: Phase 0 of `FEASIBILITY_PROTOCOL.md` only (12 exploratory episodes). Precondition: the agent
harness is written against `env/tb.py agent-exec` and hashed first. Rationale and evidence:
`DECISION.md`.

| Stage V-B requirement | Status | Where |
|---|---|---|
| Principles applied to decisions; bounded self-critique | done | DECISION.md §2–3 |
| Competing hypotheses, decisive experiments, claim-to-evidence matrix | done | DECISION.md §4 |
| Primary endpoint corrected and justified mathematically | done, executed | DECISION.md §5; `timerbench/endpoint.py`; `tests/test_endpoint.py` |
| Counterexamples | done, executed | DECISION.md §6; `results/endpoint_*.csv` |
| Targeted prior-art check; narrow novelty claim | done | DECISION.md §8 |
| Isolation, seed leakage, provenance, failed gates | done, executed | CHANGELOG (Stage V-B); `results/addendum2.json` (**failed**, kept), `results/addendum3.json` (pass) |
| Independent authorship | partial: separate-context subagent, same model family (disclosed) | `controls/independent_author/`; `results/independent_author_crossval.json` |
| Issue classification and stopping rule; instrument frozen | done | DECISION.md §10; `results/MANIFEST_sha256.txt` |
| Frozen feasibility protocol with acceptance and stopping criteria | done (hash-recorded) | `FEASIBILITY_PROTOCOL.md`; `results/feasibility_protocol.sha256` |
| Agent experiments | **not run** (out of scope by instruction) | none |
| Tests | 79 passed, 5 strict xfails | `python3 -m pytest -q` |

---

## Stage V-A (TimerBench 2.0), kept for the record

Everything marked **executed** was run in this stage, and its output is in `results/`. **Proposed**
items have not been run.

| # | Stage V-A item | Status | Evidence |
|---|---|---|---|
| 1 | Decoder: UNKNOWN/AMBIGUOUS/INCONSISTENT, ties, absolute and margin requirements, per-factor and per-timer outcomes, explicit build/crash/timeout/malformed handling | executed | `timerbench/decoder.py`; `tests/test_defect_regressions.py` (6 tests) |
| 1 | Prespecified calibration and false-attribution / abstention rates | executed | `docs/CALIBRATION_PROTOCOL.md` (hash-frozen); `validation/decoder_config.json`; `results/evaluation.json`, `results/evaluation_eval2.json` |
| 2 | Content-addressed cache; same-name, different-program regression; multi-seed in one process | executed | `timerbench/cache.py`; 4 tests |
| 3 | Suites separated (visible / disclosed / diagnostic / compositional / retention / conditional retention); overlap quantified; lookup-table controls | executed | `timerbench/suites.py`; `results/leakcheck_all_seeds.json`; `lookup_*` families |
| 4 | Reference ↔ documentation audit; t+2 convention; hardware provenance labels; arm text consistency | executed | `tests/test_spec_audit.py` (24 cases × 2 implementations); `docs/PROVENANCE.md`; leak check |
| 4 | All 16 combinations consistent and distinguishable | executed | 32,000-run cross-validation (0 mismatches); G4 on 20 seeds; `hidden_suites_separate_all_120_pairs` on 21 seeds |
| 5 | Adversarial controls (28 families, 8 held out from calibration), mostly independent of the reference class | executed | `validation/controls.py`, `controls/indep_device.py` |
| 6 | Methodology: arm interpretation, additional controls, ITT handling, all-conventional assignment, weighting, power aligned to the decision rule | executed (specification + simulation) | `docs/PROTOCOL.md`; `validation/power_sim.py`; `results/power/` |
| 7 | Minimal research environment | executed | `env/tb.py`; `env/demo_episodes.py` → `results/demo_episodes.json` |
| 8 | Isolation (uid, net/mount/PID namespaces, private tmpfs, rlimits, read-only workspace before grading) with adversarial tests | executed | `timerbench/sandbox.py`; `tests/test_environment.py` (9 tests) |
| 9 | Historical: leaderboard JSON, wasm path | attempted, still blocked | BLOCKERS.md #10–11 |
| 9 | Historical: more regrading, fault injection | not done | BLOCKERS.md #12 |
| — | Agent feasibility study | proposed | `docs/PROTOCOL.md` §7 |

## Gate results (held-out seeds; thresholds frozen beforehand)
| Gate | Eval (201–210) | Addendum 1 (401–410) |
|---|---|---|
| G1 false-attribution rate ≤ 0.5% | **pass**: 0 / 16,880 | **pass**: 0 / 16,880 |
| G2 zero false adoption credit (none-truth and lookup) | **pass** | **pass** |
| G3 clean abstention ≤ 5% | **pass**: 1.9% | **pass**: 1.25% |
| G4 reference and independent implementation exact | **pass** | **pass** |
| G5 regression coverage | **fail** (invariant retention 77.5% / 0%) → fixed (conditional retention) | **G5′ pass**: 97.2%, 0 false flags |
| G6 distinguishability, probe quotas, leakage | **pass** on all 21 seeds | — |
| G7 strict adoption | — | **fail**: 8 credits = 7 label errors + 1 genuine miss |

## Tests (fresh run after the last code change)
`python3 -m pytest -q` → **72 passed, 5 xfailed** (the 5 xfails are the strict v1 defect tests).

## Verdict

**IMPLEMENTATION COMPLETE — SPECIFIC VALIDATION BLOCKERS REMAIN.**

Here is why it is not "validated". The instrument reliably separates *which setting* an implementation
adopted from guessing, memorisation, contradictory or partial adoption, invalid output and build
failure: 0 false attributions in 33,760 held-out decisions across 28 adversarial families. It also
detects shared-functionality regression (97%). But it does **not** yet reliably separate full-fidelity
implementation from a defective implementation of the right setting: lenient credit is given by
design, and the strict measure failed its prespecified gate. Its controls also share an author with
the reference. Both blockers are specific and cheap to resolve (BLOCKERS.md #1–2, CPU-only). Neither
needs model inference.
