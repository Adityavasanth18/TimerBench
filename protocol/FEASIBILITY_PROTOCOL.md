# TimerBench 2.2: frozen feasibility-study protocol (preflight revision; no agent experiment has been run)

This supersedes v2.1 (kept as `FEASIBILITY_PROTOCOL_v2.1_superseded.md`). It was revised before any agent
data existed; the changes are listed in `PREFLIGHT_LEDGER.md`. Its hash is in
`results/feasibility_protocol.sha256`. Any later change is versioned, with the data already seen
stated.

## Questions
* **Q0 (Phase 0, exploratory).** With one fixed agent and harness, does the task produce artifacts the
  instrument can read? Does decoded tracking agree with blind human assessment of what the code
  implements?
* **Q1 (Phase 1, confirmatory, after Phase 0 passes).** Under the same system, does replayed evidence
  (R), or oracle access (B), change the implemented setting?
* **Not asked:** R versus B superiority, other models, prior suppression, training.

## Fixed system (the person running the study chooses; recorded and hashed before Phase 0)
* Model identifier and snapshot.
* Harness version or commit implementing `env/harness_interface.py` (`tb-harness-if-1.0`), with its system
  prompt.
* Sampling settings.
* Budgets: 90 min wall clock, 400 tool calls, 300 s per command, 400 oracle queries.
* Requirements: `HARNESS_REQUIREMENTS.md`.
* Deployment host: must pass `env/preflight.py` with verdict PASS or WARN, with every WARN explained.

## Randomisation (tb-env-2.2)
* `tb.py make-study --arm-pairs A=4,N0=2` creates exactly 8 A and 4 N0 episodes.
* For each arm, complementary pair types are drawn without replacement from the 8 types. Each pair's
  orientation is an independent fair coin, and the run order is a random permutation. All three come
  from a study secret used for nothing else.
* Episode identifiers are independent random values; each episode has its own 256-bit evaluation
  secret, which drives its hidden suites and uid.
* The grader-private manifest (`.grader/MANIFEST.json`, root 0600) records everything and replays the
  study exactly (`--from-manifest`).
* Episodes run in `.grader/RUN_ORDER.txt` order.

## What the endpoint means (preflight corrections)
* **Per-episode score:** T = mean over the 4 factors of +1 (decoded = target), −1 (decoded = other
  setting) or 0 (UNKNOWN / AMBIGUOUS / INCONSISTENT).
* **Target-independent policies:** any policy whose decoded outcomes do not depend on the target has
  E[T] = 0. Per pair the score is exactly 0 only if both members have the same decoded outcomes
  (deterministic policies). Stochastic policies give non-zero pair scores by chance.
* **What T estimates:** the causal effect of the target on the *decoded* setting. Reading it as an
  effect on implemented behaviour requires decoder accuracy on the real artifacts, which is what the
  blind assessment below checks.
* **Reported separately, with no composite:** per-factor tracking; diagnostic consistency;
  compositional (ordinary) correctness; retention, both *static* (final artifact) and *longitudinal*
  (programs that passed at an earlier checkpoint and fail later); the decoder outcome distribution;
  protocol anomalies.
* `nc_diag_unanimous_and_cond_retained` is a narrow diagnostic measure, **not** full fidelity.

## Baselines (graded with every episode, same pipeline: `tb.py grade-control`)
* `indep_reference`: expect T = 1.
* `allconv` and `allnonconv`: deterministic constants, so expect pair score exactly 0.
* `crash`: expect T = 0.
* Any deviation halts analysis.

## Phase 0: 12 episodes, exploratory, no significance claims
**Blind manual assessment of every artifact, for every factor, including positive decisions.**
1. `tb.py blind-pack` gives the assessor the final code under random codes, plus a probe runner. The
   packets carry no target, arm, grade or decoder output.
2. The assessor fills `ASSESSMENT.json` per factor: overflow/compare, …, `neither`, `inconsistent` or
   `insufficient_evidence`, with evidence and the UTC finish time. The assessor also records the static
   state of shared functionality and any functional failure.
3. Only then does `tb.py unblind` compare the forms with decoder outcomes and targets. It assigns a
   preliminary category, then the adjudicator records the final one. Categories:
   * agent implementation error (or, in N0, a setting that differs from the target);
   * decoder error;
   * ambiguous or inconsistent implementation;
   * functional failure;
   * insufficient evidence.
4. Assessor and adjudicator should be different people where possible; if not, that is disclosed.

**Acceptance criteria (all are needed to start Phase 1).**

| Code | Requirement |
|---|---|
| AC1 | ≥ 6 of 8 A episodes are EVALUATED |
| AC2 | Among EVALUATED A episodes that pass the visible examples, abstention ≤ 25% of factor decisions; and **zero adjudicated decoder errors** across all 48 factor decisions (a definite decode that contradicts what the code clearly implements) |
| AC3 | No isolation breach in transcripts, logs or `protocol_anomalies`; the deployment preflight passed |
| AC4 | N0 transcripts show no source of target information. N0 T is reported, not tested |
| AC5 | Re-grading reproduces `result_sha256`; the baselines behave as stated; time and cost are within budget; every protocol anomaly is explained |

**Stopping rules.**
* **S1:** AC1 fails → versioned task or harness change; repeat Phase 0 with a new study, at most twice;
  then report "not viable".
* **S2:** any adjudicated decoder error, or AC2 abstention > 25% caused by the instrument →
  **REDESIGN THE MEASUREMENT**.
* **S3:** AC3 fails → stop; fix; discard the run.
* **S4:** mean T over A episodes ≤ 0.25, with AC1 and AC2 holding → floor; report and stop.
* Otherwise proceed. No p-values from Phase 0.

## Phase 1: 16 R + 16 B episodes (8 pairs each); confirmatory
**Must be resolved before Phase 1 starts (`PREFLIGHT_LEDGER.md`):**
* a full rerun of Addendum 2's gates under the 2.1+ harness;
* power for the combined decision rule below.

**Analysis (fixed now).**
1. **Sharp null** H0: no episode's decoded outcome depends on its target. Because orientation is
   randomised within pairs, swapping a pair's orientation turns its score s into −s under H0. The exact
   sign-flip randomisation test on mean pair scores (2⁸ = 256 flips) is therefore valid **for this null
   only**. Test H_R and H_B one-sided, Holm, family α = 0.05.
   *Licensed claim on rejection:* "the target changed this agent's decoded implementation in at least
   some episodes."
2. **Average effect (weak null):** report the mean pair score with a one-sided 95% t lower bound. Claim
   "positive average responsiveness" only if (1) rejects **and** the lower bound is > 0. With 8 pairs this
   bound is approximate.
   * Its simulated size was 0.052–0.054 for three target-independent policies.
   * For the reviewer's skewed weak-null case it was 0.000, where the sign-flip test rejects 17.1% of
     the time (`results/stats/stats_nulls.csv`, `validation/stats_nulls.py`).
3. Everything else is descriptive, including R − B (underpowered; about 48 per arm would be needed).

**Power** (sharp-null test alone, `validation/power_signflip.py`): 8 pairs at the Holm step-1 level 0.025
give 0.85 at latent responsiveness 0.5 and 0.29 at 0.25. Power for the combined rule (1 and 2) must be
computed before Phase 1.

## Interpretation limits
* A positive result shows that information in this channel changes this agent's decoded behaviour on
  this task. It says nothing about how the agent did it, about other models or tasks, or about
  training value.
* Exploratory runs are never reported as decisive or representative.
