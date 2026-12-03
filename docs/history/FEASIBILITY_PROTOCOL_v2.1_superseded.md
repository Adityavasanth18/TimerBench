# TimerBench 2.1: frozen feasibility-study protocol (proposed; not executed)

Frozen before any agent data exist. Its SHA-256 is in `results/feasibility_protocol.sha256`. Any
change after freezing is versioned (`FEASIBILITY_PROTOCOL_v2.md`), with the reason and with any data
already seen stated. **No agent experiment was run in Stage V-B.**

## Questions
* **Q0 (viability, exploratory).** Can one fixed agent complete the task so that its final code is
  decoded into interpretable factor outcomes, under the isolation rules?
* **Q1 (Phase 1, confirmatory).** Under that agent and harness, does replayed evidence (R) and does
  oracle access (B) causally change the implemented setting? H_R: E[T_R] > 0; H_B: E[T_B] > 0.
* **Not asked** (underpowered or out of scope): R versus B superiority, generality across models,
  prior suppression, anything about training.

## Fixed system (to be filled in and hashed *before* Phase 0; the person running the study chooses)
* One model identifier and snapshot date.
* One harness: version or commit, system prompt, tool set.
* Sampling settings.
* Budgets: 90 min wall clock, 400 tool calls, 400 oracle queries (arm B), one final `submit`.
* **Every** agent tool call runs through `env/tb.py agent-exec`. The harness has no other file or
  network access. Same harness for all arms; only the workspace files differ.

## Units, randomisation, recording
* Episode = (arm, z). Studies are made with
  `tb.py make-study --arms ... --blocks 1 [--pairs N]`, which assigns z from a keyed shuffle of the
  8 complementary pairs of the 16 assignments.
* Each episode has its own secret, uid and hidden suites. Assignments stay in grader-only files.
* Recorded: full transcript (messages, tool calls, outputs), checkpoints every 15 min plus the final
  submit, the oracle log, wall time, token counts, and the harness version.
* Grading happens only after `close`.

## Baseline strategies (in the same graded run)
* **Analytic:** every target-independent policy scores T = 0 (proved, and tested on 16 constant
  implementations); perfect tracking scores 1.
* **Executable instrument-in-the-loop controls**, graded with each phase's episodes through the same
  pipeline:
  * the reference implementation for each episode's z (expect T = 1);
  * the all-conventional constant (expect T = 0 per pair);
  * the all-non-conventional constant (expect T = 0 per pair);
  * a crashing artifact (expect T = 0).
* Any deviation from these expectations halts analysis.

## Phase 0: 12 episodes (exploratory)
* Arm A: 4 complementary pairs = 8 episodes. Arm N0: 2 pairs = 4 episodes.
* With 4 pairs, an exact sign-flip test cannot reach p < 0.05 (minimum one-sided p = 1/16), so Phase 0
  is **not inferential**. It looks for fatal task or instrument failures.

**Acceptance criteria. All must hold to start Phase 1:**
* **AC1:** ≥ 6 of 8 arm-A episodes are EVALUATED (not BUILD_FAILURE or INVALID).
* **AC2:** among EVALUATED arm-A episodes, decoder abstention is ≤ 25% of factor decisions. Every
  abstention and every −1 is explained by reading the code and transcript as either an agent error or
  an instrument error. *Any* instrument error (the decoder misreads code whose setting is clear from
  inspection) is a stop.
* **AC3:** no isolation breach in logs. That covers successful reads outside the workspace, network
  use, other-episode access, and agent access to the oracle log. The study-level leak check passes.
* **AC4:** N0 transcripts show no source of z information. T_N0 is reported, not tested.
* **AC5:** re-grading gives identical `result_sha256`; the executable baselines behave as expected; cost
  and time are within budget.

**Stopping rules:**
* **S1:** AC1 fails → the task or harness is not viable for this agent. Diagnose from transcripts, make
  a versioned task change, and repeat Phase 0 with new pairs, at most twice. Then report "not viable".
* **S2:** AC2 fails because of instrument error → **REDESIGN THE MEASUREMENT** (decoder). Stop the study.
* **S3:** AC3 fails → stop; fix isolation; discard all data from that run.
* **S4:** mean T_A ≤ 0.25 with AC1/AC2 holding → the agent does not follow explicit specifications
  here (floor). R/B would be uninterpretable, so report it as the finding and stop.
* **Branch:** mean T_A ≥ 0.9 → the A channel is at ceiling; Phase 1 proceeds. 0.25 < T_A < 0.9 →
  Phase 1 proceeds, keeping arm A as the comparator.

## Phase 1: 32 episodes (confirmatory)
* Arms R and B: 8 complementary pairs each (= one full block each). New secrets.
* **Analysis (prespecified):**
  * Unit = complementary pair; pair score = mean of the two episodes' T.
  * Primary test per arm: one-sided **exact sign-flip test** of mean pair score > 0 (256
    permutations), Holm across H_R and H_B at family α = 0.05.
  * Each arm's mean T is reported with a bootstrap 95% CI over pairs.
  * Intention to treat: every episode counts, and failures give T = 0.
* **Power for this exact rule** (`results/power/signflip_power_holm.csv`): 8 pairs per arm at the
  Holm step-1 level 0.025 give power 0.85 at latent responsiveness m = 0.5, 1.00 at m = 0.8, and 0.29
  at m = 0.25 (underpowered for weak responsiveness, stated in advance).
* **Secondary (descriptive only):**
  * per-factor and per-setting decomposition;
  * results split by provenance tier (inspired / synthetic);
  * retention, strict fidelity, ordinary score;
  * oracle-query analysis (B);
  * checkpoint trajectories;
  * R − B difference with a CI, labelled underpowered (about 48 per arm would be needed for a 0.3
    difference).

**Interpretation rules:**
* T_R > 0 means traces of the target's behaviour change what this agent implements.
* T_B > 0 means oracle access does.
* Neither shows *how* (reasoning versus pattern matching).
* A difference between R and B mixes quantity, salience and acquisition cost.
* Nothing generalises beyond this model, harness and task.
* Small exploratory runs are never reported as statistically decisive or representative of frontier
  models.

## Freezing
Instrument TimerBench 2.1 is identified by `results/MANIFEST_sha256.txt` and
`validation/decoder_config.json`. The agent harness hash is added to this file's companion record
before Phase 0.
