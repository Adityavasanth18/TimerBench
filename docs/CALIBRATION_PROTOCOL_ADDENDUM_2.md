# Addendum 2 (prespecified): targeted re-test of strict fidelity (G7′) and regression (G5″) after 2.1 fixes

**Changes under test.**
* The `compare_event_on_wrap` activity predicate is corrected; it was a ground-truth label error.
* Conditional retention gains an IF write-then-read program that has pending bits in both period
  modes (the `rc_also_w1c` miss).

Decoder thresholds and diagnostic/compositional suites are unchanged, so G1–G4 evidence carries over
and is not re-run (Stage V-B §6: scale only what the uncertainty requires).

* **Seeds:** 501–505 (fresh). **Families:** `reference_core, indep_correct, adopt_regress,
  adopt_regress_heldout, defect_combo, defect_combo_heldout, per_timer_single`. All 16 assignments.
* **G7′:** 0 strict false credits (strict credit for a factor whose truth is not `def` with the target
  setting), and strict adoption = 1.0 for every `reference_core` and `indep_correct` instance.
* **G5″:** regression flagged in ≥ 90% of `adopt_regress*` instances, and 0 false flags on
  `reference_core` and `indep_correct`.
* A failure is reported as a failure. No further fix is made before the feasibility study; a fix
  would become a versioned change, documented against these results.
