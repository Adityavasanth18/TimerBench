# Publication audit addendum — December 3, 2026

This documentation-only addendum was prepared before any experimental agent data existed. It qualifies the frozen feasibility protocol, without rewriting its historical text or hashes. It is not a new experimental result.

## Statistical limitation

The Phase 1 sign-flip randomisation test addresses the sharp null of no assignment response in any episode. The separate average-effect rule in the frozen protocol requires sharp-null rejection and a positive one-sided 95% Student t lower confidence bound. Eight pairs do not justify general weak-null error control for this conjunction.

Consider an illustrative independent-pair distribution of signed pair scores:

| Score | Probability |
|---|---:|
| +0.125 | 0.4 |
| +0.250 | 0.4 |
| -0.750 | 0.2 |

The mean is exactly zero: 0.4(0.125) + 0.4(0.250) - 0.2(0.750) = 0. With eight pairs, the probability that all eight scores are positive and both positive values occur is 0.8^8 - 2(0.4^8) = 0.16646144. On that event the one-sided sign-flip p-value is 1/256; even the first Holm cutoff of 0.025 is met. The one-sided 95% t lower bound is positive for each of the seven mixed-positive counts (n=8, df=7). Thus the conjunction can falsely claim a positive average effect with probability at least 16.65% in this illustrative distribution. This is a counterexample to general error control under independent skewed pair scores, not an assertion that this distribution is the actual sampling law of the finite complementary-pair design.

**Decision:** no confirmatory average-effect claim using this rule. Preserve the sharp-null test as a distinct test under its randomisation assumptions. Before Phase 1, define the finite-design estimand and target population, justify an average-effect procedure for that design, check error control and power, and freeze a revised protocol. Until then, report average scores descriptively. The two formally failed Addendum 2 gates also remain open.

## What may be concluded now

- The held-out decoder evaluations recorded zero false attributions under existing synthetic-control labels in 33,760 factor decisions. These decisions are dependent and do not establish general error rates. The 243 defect-credited decisions show why setting identification is not full correctness.
- Reference and control implementations share AI authorship; the separate-session cross-check is not independent human authorship.
- Every assignment is a constructed composite; twelve have weakest provenance inspired, four synthetic. The legacy hardware label is not evidence of a documented device.
- Prior work on counterfactual tasks and program reconstruction motivates the proposed combination. Priority and novelty are not established by the targeted search.
- The historical GBA Eval observation is a native regrade before the first oracle call, compared with a published final score; it is motivation, not proof of memorisation.

## Next research step

The proposed 32-completion identity-framing pilot is exploratory, with no tools and blinded assessment. It has not been executed or frozen as an operational pilot protocol. Before collecting data, specify model, sampling, exact prompts, assignment order, blind assessment procedure and descriptive outcomes. A framing contrast would not identify the mechanism of memorisation. The current results do not support conclusions about long-horizon agents, training, or generalisation.

Deployment-host preflight, stronger candidate execution isolation, exact citation verification where still open, and licensing/redistribution review remain outstanding. See the original [preflight ledger](PREFLIGHT_LEDGER.md) and [limitations](../../LIMITATIONS.md).
