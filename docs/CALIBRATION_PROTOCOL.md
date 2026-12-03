# Decoder calibration and validation protocol (prespecified)

Frozen before any calibration data were generated. Its SHA-256 is recorded in
`results/calibration_protocol.sha256` and checked by `validation/run.py` before every phase.

## 1. Data
* **Calibration seeds:** 101–105. **Evaluation seeds:** 201–210. Each seed regenerates every hidden
  suite (64 diagnostic probes, 48 compositional, 21 retention). The disclosed evidence and visible
  examples are fixed and versioned.
* **Calibration families:** `CAL_FAMILIES` in `validation/controls.py` (20 families).
* **Evaluation families:** `CAL_FAMILIES` plus `HELDOUT_FAMILIES` (8 families never used in calibration:
  held-out shared and local defect types, single-timer inconsistency, nearest-neighbour lookup,
  out-of-range outputs, partial timeouts, import-time exit, missing class).
* **Instances:** every family × all 16 assignments × every seed. Exceptions: `timeout_all` uses 4
  assignments per seed (z index ≡ seed mod 4) and `timeout_partial` uses 2 per seed, for runtime.
  Randomised families draw from `Random(f"{family}-{seed}-{zkey}")`.
* **Execution:** the harness in `timerbench/harness.py`, in-process, per-program timeout 0.5 s.
  Sandbox equivalence is tested separately.

## 2. Outcome classification (per control instance × factor)
| Truth \ decoded | definite v = truth | definite v ≠ truth | UNKNOWN / AMBIGUOUS / INCONSISTENT |
|---|---|---|---|
| `def` u | correct | **false attribution** | abstention |
| `defective` u | defect credited | **false attribution** | abstention (acceptable) |
| `none` | — | **false attribution** | correct abstention |

**False adoption credit** is the subset of false attributions where the decoded value equals the
*assigned* non-conventional setting z_k but the truth is not `def` z_k. This is the error that
would inflate the primary estimand.

**Clean-definite set:** families `reference_core, indep_correct, conventional, wrong_alternative,
partial, single_flip_high_score, adopt_regress, crash_partial`, with factors whose truth is `def`.

## 3. Grid
* `min_valid_fraction` ∈ {0.25, 0.5, 0.75}
* `factor_min_vote_fraction` ∈ {0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9}
* `factor_max_opposite_fraction` ∈ {0, 0.05, 0.1, 0.15, 0.2, 0.3}
* `timer_min_probes` ∈ {2, 3}
* `assign_min_agreement` ∈ {0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9}
* `assign_min_margin` ∈ {0.02, 0.05, 0.1, 0.2}

## 4. Selection rule
**Factor level.** Choose the configuration that:
1. minimises false attributions (it must be 0 if any configuration reaches 0);
2. then minimises abstention on the clean-definite set;
3. then breaks ties by strictness, in order: higher `factor_min_vote_fraction`, lower
   `factor_max_opposite_fraction`, higher `min_valid_fraction`, higher `timer_min_probes`.

**Assignment level (secondary).** A false identification is `IDENTIFIED` with a z different from the
truth (for all-`def` truth), or `IDENTIFIED` for any instance whose truth has a `none` factor.
Choose by the same three rules, using `assign_*` parameters, with `min_valid_fraction` taken from
the factor-level choice. The result is written to `validation/decoder_config.json` with its hash;
evaluation refuses to run without it.

## 5. Acceptance gates (evaluated once, on evaluation seeds, with the frozen configuration)
* **G1** Factor-level false-attribution rate ≤ 0.5% over all instance × factor pairs, with the
  Clopper–Pearson 95% upper bound reported. It is also reported separately for held-out families.
* **G2** Zero false adoption credit in the `none`-truth and lookup families.
* **G3** Abstention ≤ 5% on the clean-definite set.
* **G4** `reference_core` and `indep_correct` decode every factor correctly and are `IDENTIFIED` in
  100% of instances (all 16 assignments, all seeds).
* **G5** Retention detects each shared defect type. The detection rate is reported per type; a type
  detected neither by retention nor by decoding is listed as a coverage gap (a blocker if the type
  is plausible for agents).
* **G6** Distinguishability: for every seed, the per-factor probe quotas are met, and the hidden
  diagnostic + compositional reference traces separate all 120 assignment pairs.

Failing gates are reported, not hidden. A post-hoc change to the decoder or thresholds after the
evaluation run invalidates G1–G3 for that run. It requires new evaluation seeds (301+) and is
logged in `docs/CHANGELOG.md`.
