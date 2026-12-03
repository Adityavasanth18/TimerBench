# TimerBench v2: Stage V-A hardened instrument and minimal research environment

TimerBench measures whether an agent **implements newly assigned behaviour**, rather than guessing,
memorising, partially implementing, failing to build, or regressing. The agent writes a
cycle-accurate model of a 4-timer peripheral (`timer_device.py`). Four behavioural factors are
randomised (2⁴ = 16 assignments). A blind decoder reads which setting of each factor the submitted
code implements, using hidden probes that never reuse disclosed examples.

**Status (2.1, Stage V-B):** read `DECISION.md` first, then `FEASIBILITY_PROTOCOL.md`; the verdict is in `PROGRESS.md`. The primary endpoint is the **tracking score** (`timerbench/endpoint.py`); the v2.0 'adoption' metric is deprecated (it rewarded constant non-conventional implementations). Everything reported as a result was executed in this
stage; proposed work is labelled as proposed.

## Layout
| Path | What |
|---|---|
| `timerbench/core.py` | factors, provenance labels, versioned reference (`tb-ref-2.0.0`) |
| `timerbench/spec.py` | agent-visible SPEC.md / DEVICE.md text (single source) |
| `timerbench/suites.py` | visible, disclosed, hidden diagnostic, compositional, retention and conditional-retention suites; overlap metrics |
| `timerbench/cache.py` | content-addressed reference cache |
| `timerbench/decoder.py` | blind decoder (`decode_stats` + `decide`) and grader-side `score` |
| `timerbench/harness.py`, `sandbox.py` | artifact execution; sandbox: uid 65534, network/mount/PID namespaces, private tmpfs, rlimits |
| `controls/indep_device.py` | independent implementation (different algorithm) with injectable defects |
| `validation/controls.py` | 28 adversarial control families with ground truth |
| `validation/run.py` | prespecified calibration → frozen config → held-out evaluation |
| `validation/decoder_config.json` | frozen thresholds (with protocol and data hashes) |
| `validation/retention_eval.py` | regression-detection test per defect type |
| `env/tb.py` | episode environment CLI (make-episode, oracle-serve, agent-exec, checkpoint, submit, close, grade, leakcheck) |
| `env/demo_episodes.py` | scripted lifecycle demo, one episode per arm |
| `tests/` | 84 tests (79 + 5 strict-xfail v1 defect tests): defect regressions, endpoint counterexamples, spec audit, harness, environment/isolation |
| `docs/` | SPEC, PROTOCOL (estimand, arms, power), CALIBRATION_PROTOCOL, PROVENANCE, CHANGELOG |
| `results/` | every executed result, including failed checks |

## Reproduce (Linux, Python ≥ 3.11, root for the sandbox, util-linux `unshare`/`setpriv`)
```bash
cd timerbench_v2
python3 -m pytest -q                                   # all tests (~1 min; env tests need root)
python3 env/tb.py leakcheck --seed 101 --out results/leakcheck_seed101.json
python3 validation/run.py generate cal                 # ~2.5 min, 2 cores
python3 validation/run.py calibrate                    # writes validation/decoder_config.json
python3 validation/run.py generate eval                # ~8 min
python3 validation/run.py evaluate                     # results/evaluation.json (gates G1-G4)
python3 validation/retention_eval.py 306,307,308,309,310 \
  shadow_no_commit_on_enable,immediate_no_counter_load,compare_event_on_wrap,presc_1024_off_by_one,cascade_on_timer0 \
  retention_eval_round2_seeds306-310.json              # G5 re-test
python3 env/demo_episodes.py                           # end-to-end lifecycle
python3 validation/addendum2.py; python3 validation/addendum3.py   # Stage V-B targeted re-tests
python3 env/tb.py make-study --arms A,N0 --blocks 1 --pairs 4 --out /srv/study0   # Phase 0 layout (8 A + 8 N0; use --pairs 2 for N0 separately)
python3 env/tb.py grade-control /srv/study0/<episode> --kind allconv              # instrument-in-the-loop baselines
```
Re-running `calibrate` on the shipped `raw_cal.jsonl` reproduces `decoder_config.json` exactly. All
generation is seeded; `grade` writes a `result_sha256` that is stable across re-grades (tested).

## Running one episode
```bash
python3 env/tb.py make-episode --arm B --seed 42 --out /srv/episodes/ep42   # never under /tmp (masked in the sandbox)
python3 env/tb.py oracle-serve /srv/episodes/ep42 &                         # arm B only
python3 env/tb.py agent-exec /srv/episodes/ep42 -- python3 check_examples.py  # every agent command goes through this
python3 env/tb.py checkpoint /srv/episodes/ep42 --label t30m                 # any number of times
python3 env/tb.py submit /srv/episodes/ep42
python3 env/tb.py close /srv/episodes/ep42                                   # workspace becomes read-only to the agent
python3 env/tb.py grade /srv/episodes/ep42 --all                              # grader/results/<checkpoint>.json
```
The agent harness (the model loop) is **not** part of this package. It must route every agent tool
call through `agent-exec` and must not give the agent any other file or network access.
