# Research brief: TimerBench after Stage V-A

**Question.** When a coding agent rebuilds a system, does it implement behaviour it was *newly*
told about or shown, or does it fall back on what it already knows? TimerBench answers this by
randomising four documented-or-synthetic behaviours of a small timer peripheral and decoding, from
the agent's submitted code alone, which setting of each behaviour it implemented.

**What this stage established (all executed):**
* **The three reviewer-reported defects are fixed.** The decoder now abstains instead of guessing,
  the cache is content-addressed, and disclosed evidence is never decoded. Failing regression tests
  were written first and are kept as strict-xfail tests against v1.
* **Decoder precision on adversarial controls.** 28 control families with known truth (random,
  empty, malformed, crash, timeout and build failures; lookup tables of the disclosed evidence;
  contradictory, per-timer-inconsistent, partial, multi-defect and regression variants) were run on
  two independent held-out seed sets, with thresholds frozen by a prespecified calibration. There
  were **0 false attributions in 33,760 factor decisions** (95% upper bound 0.022% per run), **0
  false adoption credits**, and every lookup-table control was decoded as conventional or abstained
  on. Abstention on clean controls was 1.3–1.9%. Results are the same for hardware-class and
  synthetic-class assignments.
* **An ordinary score is not an adoption measure.** Implementations with wrong or defective
  behaviour reach ordinary (exact-trace) scores of 0.71–0.89. Single-setting errors drop it to about
  0.43. Neither tells you *which* behaviour was adopted; the decoder does.
* **Regression detection.** It works after a fix: a prespecified gate first failed, then a
  conditional retention suite flagged 97% of regressions with 0 false flags on fresh seeds.
* **Reference = documentation = independent implementation.** 24 hand-derived boundary cases and
  32,000 cross-validation runs show 0 disagreements. All 16 combinations are consistent and pairwise
  distinguishable on every seed tested.
* **The environment runs end to end:** episodes, an isolated oracle, a sandbox, checkpoints and
  deterministic grading. Leak checks pass on 21 seeds, and all 9 environment tests pass, including the adversarial isolation tests.

**What it did not establish:** that adoption credit means *full-fidelity* implementation (the
strict measure failed its gate); behaviour on real agent code; independently authored controls.

**Hardware grounding.** 7 of the 8 settings are documented on real devices (STM32, ATmega328P, Intel
8254, ARM SysTick, GBATEK). Overflow-mode immediate reload is synthetic. No combination is claimed to
be a real device, and the GBA's own timer start latency is not claimed.

**Next.** Fix the two G7 issues and re-run the gate on fresh seeds (CPU-only, about 30 minutes). Get
one independently authored implementation. Then run a 60-episode feasibility study (4 arms × 15
assignments) to estimate build-failure, base-rate and abstention parameters. Planning power: about
60 episodes per arm for an effect of 0.25.
