# Addendum 3 (prespecified): load-independence of grading after the tb-exec-2.1.0 harness change

**Why.** Addendum 2 failed G5″ and G7′ only through 3 false regression flags on `indep_correct`
(seed 503). The flags did not reproduce on re-run, and per-instance statuses had not been recorded.
The only nondeterministic element was the wall-clock per-program timeout. The harness now limits CPU
time instead (wall clock is kept only as a 20× backstop).

* **Seeds:** 511–515 (fresh). **Families:** `reference_core`, `indep_correct`; all 16 assignments.
  Each instance's status counts are recorded.
* **Run under deliberate load:** 3 busy processes on a 2-CPU host, plus 2 workers.
* **Gate G8:** 0 non-`ok` program statuses; 0 regression flags; strict adoption 1.0 (or None for the
  all-conventional assignment); T = 1.0 for every instance.
* Addendum 2's failure stays recorded as a failure. A pass here supports, but cannot prove, that the
  wall-clock limit caused it.
