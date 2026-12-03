# Addendum 1 to the calibration protocol (prespecified before its data were generated)

**Why.** Gate G5 failed on the first evaluation. An assignment-conditional retention suite and a
strict-adoption secondary measure were then added (docs/CHANGELOG.md). Both were tested only on
targeted defect sets (seeds 301–310). This addendum re-runs the **complete** evaluation once on
fresh seeds with every change in place. The decoder thresholds in `validation/decoder_config.json`
are **unchanged** (they are hash-checked).

* **Seeds:** 401–410 (never used before). Families: all 28 (`CAL_FAMILIES + HELDOUT_FAMILIES`),
  sampled as in §1 of the protocol.
* **Gates G1–G4:** as in the protocol, re-evaluated on these seeds.
* **G5′ (regression):** over `adopt_regress` + `adopt_regress_heldout` instances, regression flagged
  (invariant or conditional retention < 1) in ≥ 90% overall. Over the defect-free definite families
  (`reference_core, indep_correct, conventional, wrong_alternative, partial, single_flip_high_score`),
  0 false regression flags.
* **G7 (strict adoption):** strict adoption never credits a non-conventional factor whose truth is
  `defective` or `none`, or whose truth setting differs from z_k (0 strict false credits). Strict
  adoption = 1.0 for every `reference_core` and `indep_correct` instance.
* **Reported, no gate:** lenient-versus-strict difference ("defect credited" on the primary measure)
  per family; abstention by family.

A failing gate is reported as failing; no further change is made in this stage.
