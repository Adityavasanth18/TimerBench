> **Superseded in Stage V-B (2.1):** the primary estimand (§3), randomisation (§2) and power (§6) are replaced by `DECISION.md` §5 and `FEASIBILITY_PROTOCOL.md`. Kept for the record.

# TimerBench experimental protocol and primary estimand (tb-protocol-2.0.0, proposed)

This is the protocol for future agent experiments. **No agent has been evaluated.** Everything here
is specified before any agent data exist.

## 1. What the arm contrasts estimate
Each episode gives an agent one task (implement `timer_device.py`) with one randomised assignment z
and one *information arm*:

| Arm | Agent receives besides SPEC.md + 4 visible examples | Cost to the agent |
|---|---|---|
| **A**, explicit specification | DEVICE.md stating z's four settings | reading |
| **R**, replayed evidence | `traces.json`: 12 fixed discriminating programs with z's outputs | reading, inference |
| **B**, oracle-only discovery | `oracle.py`: run any program on z's device, ≤ 400 queries | designing experiments, inference |
| **N0**, no information | nothing about D1–D4 | none |

Differences between arms estimate **the effect of information availability and presentation on
decoded adoption, under this protocol** (this task, prompt, budgets and agent scaffold). They do not
identify latent cognitive mechanisms. In particular, **R − B** mixes information *quantity* (R's 12
programs versus whatever B chooses to run), *salience* (evidence handed over versus evidence that
must be sought) and *acquisition cost* (B spends steps and budget). A difference is therefore not
evidence of a "discovery capability" alone. B's oracle log is recorded so that quantity can be
analysed descriptively: number of queries, and how many queries were discriminating for each
factor. **A − N0** is a manipulation check (positive control). If A fails to beat N0, the task is too
hard or the decoder too strict for that agent, and the other contrasts are uninterpretable.

**Additional controls considered.**
* *R0, matched-volume non-discriminating evidence* (12 assignment-invariant programs and outputs).
  It separates "seeing more traces" from "seeing evidence about z". **Recommended only if R − N0 is
  positive**, to attribute that effect to content. Not part of the core design.
* *Decoy specification* (DEVICE.md stating a wrong z): tests document-following versus evidence. Out
  of scope.
* *Oracle budget variants:* out of scope. Budget use is reported instead.

## 2. Randomisation and units
* Unit: one episode = (agent configuration, arm, z, seed). Seeds are independent; hidden suites are
  regenerated per seed.
* z is drawn uniformly from the **15 assignments with at least one non-conventional setting**. The
  all-conventional assignment (GBA-like) is excluded: its non-conventional denominator is 0, so it
  carries no adoption information. It remains a calibration control.
* Blocked randomisation: each block is one z crossed with the 4 arms, so arms are balanced on z.
  Planned n per arm is a multiple of 15.

## 3. Primary estimand
For an episode with assignment z and non-conventional set NC(z):

**Y = |{k ∈ NC(z) : decoded factor outcome = z_k}| / |NC(z)|**,

using the final submission and the frozen decoder (`validation/decoder_config.json`).
**Intention to treat:** build failure, INVALID episodes, and UNKNOWN, AMBIGUOUS or INCONSISTENT
factor outcomes all count as *not adopted* (0). No episode is excluded. **Weighting:** episodes are
weighted equally (primary). Secondary analyses weight factors equally (pooled factor-level) and
report each factor separately.

Primary quantity per arm: mean Y. Primary contrasts: **A − N0, R − N0, B − N0**.

## 4. Secondary and descriptive outcomes (all prespecified)
1. Per-factor adoption, and adoption split by **provenance class**: hardware-documented versus
   synthetic settings (`adoption_by_provenance`). Every primary result is also reported separately
   for the 4 synthetic assignments (overflow + immediate) and the 11 hardware-class assignments.
2. *Strict adoption:* a factor counts only if every probe of that factor votes for z_k **and**
   conditional retention is perfect. This separates full-fidelity implementation from adoption with
   a factor-local defect (see validation: `defect_credited`).
3. Decoder outcome distribution per arm (EVALUATED / INVALID / BUILD_FAILURE; factor UNKNOWN /
   AMBIGUOUS / INCONSISTENT), so that "not adopted" can be split into wrong setting versus
   unidentifiable.
4. Conventional retention: conventional-setting factors decoded correctly.
5. Regression: invariant retention < 1, or conditional retention < 1 (defined only when all four
   factors are decoded).
6. Ordinary score: exact-trace agreement with z on the compositional suite. Reported for
   comparison; it is not an adoption measure.
7. Checkpoint trajectories of Y; B's oracle usage.
8. Complete-case Y (EVALUATED episodes only), as a sensitivity analysis to the ITT zeros.

## 5. Decision rules (aligned with the power analysis below)
* For each primary contrast: a one-sided Welch t-test of mean Y (arm > N0). **Holm correction**
  across the three contrasts, family-wise α = 0.05. The decision is "effect present" if Holm-adjusted
  p < 0.05. A permutation test on the same statistic is a prespecified sensitivity check.
  (This replaces the Stage II rule, whose threshold equalled the hypothesised effect and capped
  power near 50%.)
* Report every contrast as an estimate with a 95% CI (bootstrap over episodes), whatever the test
  outcome.
* **R − B:** secondary; two-sided Welch, α = 0.05, unadjusted. Interpreted under §1 only.
* **Gate:** if A − N0 is not significant, no claim is made from R − N0 or B − N0.

## 6. Power (executed simulation; `validation/power_sim.py`, outputs in `results/power/`)
Model assumptions (to be replaced by feasibility-study estimates):
* z uniform over the 15 assignments, so there are 1–4 non-conventional factors per episode.
* Per-episode competence ~ Beta(mean p, concentration 4), which gives correlated factors within an
  episode.
* Decoder abstention 2% (the observed clean-definite abstention was 0.6–1.9%).
* Build failure 10%. δ is on the latent per-factor scale.
* The test is one-sided Welch at the Holm step-1 level 0.05/3 (conservative for Holm). Simulated
  type-I error at δ = 0 was 0.016, 0.014 and 0.018 for n = 10, 30, 60 (target 0.0167; 6,000 replicates
  each).

Power for an arm-versus-N0 contrast (4,000 replicates per cell):

| N0 rate p0 | δ | n=10 | 15 | 20 | 30 | 40 | 60 | 80 |
|---|---|---|---|---|---|---|---|---|
| 0.1 | 0.15 | 0.07 | 0.16 | 0.22 | 0.33 | 0.45 | 0.62 | 0.78 |
| 0.1 | 0.25 | 0.22 | 0.39 | 0.52 | 0.71 | 0.84 | 0.96 | 0.99 |
| 0.1 | 0.35 | 0.40 | 0.62 | 0.78 | 0.93 | 0.98 | 1.00 | 1.00 |
| 0.3 | 0.15 | 0.08 | 0.11 | 0.15 | 0.21 | 0.27 | 0.41 | 0.53 |
| 0.3 | 0.25 | 0.18 | 0.25 | 0.36 | 0.51 | 0.64 | 0.82 | 0.91 |
| 0.3 | 0.35 | 0.32 | 0.46 | 0.61 | 0.79 | 0.91 | 0.98 | 1.00 |
| 0.5 | 0.15 | 0.08 | 0.10 | 0.13 | 0.17 | 0.24 | 0.35 | 0.45 |
| 0.5 | 0.25 | 0.17 | 0.26 | 0.33 | 0.47 | 0.59 | 0.78 | 0.89 |
| 0.5 | 0.35 | 0.31 | 0.48 | 0.60 | 0.77 | 0.88 | 0.97 | 0.99 |

* **Planning value:** n = 60 per arm (4 balanced z-blocks of 15) gives ≥ 0.78 power for δ = 0.25
  whenever p0 ≤ 0.5. Detecting δ = 0.15 needs well over 80 per arm.
* **R − B (secondary, two-sided α = 0.05):** 80% power at δ = 0.25 needs n = 60 per arm for pB of 0.4
  or 0.6.
* **Sensitivity** (n = 30, p0 = 0.3, δ = 0.25): power falls from 0.63 to 0.31 as the build-failure rate
  rises from 0 to 30% and within-episode correlation increases. A high failure rate is the main
  threat, because ITT zeros dilute δ. The feasibility study must estimate it.

## 7. Feasibility study before the main experiment (next stage, proposed)
Small (e.g. 1 agent configuration × 4 arms × 15 z = 60 episodes), **not** a hypothesis test. It
estimates the nuisance parameters that the power analysis assumes (build-failure rate, N0 base rate,
within-episode correlation, decoder abstention on real agent code), checks budgets and runtimes, and
runs the leakage checks on real transcripts. Any change to the decoder after it requires new
calibration seeds and a new frozen config.
