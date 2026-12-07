# Measuring specification adherence beyond test scores

Research brief | Aditya Devarakonda | December 7, 2026

## Research question

Does information about what an evaluator checks change which mandatory requirements a coding model implements? Can we distinguish that effect from a change in perceived customer importance?

Replication and coding evaluations typically assign a score to the finished artifact. A high score need not imply that every required behavior is implemented, and a low score need not identify why a particular behavior failed. TimerBench is an attempt to obtain more specific behavioral evidence by varying the target and independently testing the generated artifact.

## From the original instrument to the current study

TimerBench models a small stateful timer peripheral. Four binary behavioral factors yield 16 target assignments. Diagnostic probes distinguish which setting an implementation exhibits, and a decoder abstains when the evidence is ambiguous. The original signed-agreement score counterbalances complementary assignments rather than rewarding unusual settings alone.

The original evaluation recorded 33,760 synthetic factor decisions across 28 control families and agreement on 23,872 runs with a separately generated specification-only implementation. Those are not independent trials or independent human implementations. Some known defects received credit, and the historical validation gates and caveats remain preserved in the repository.

A subsequent coverage-information proposal (v1.3) applied this instrument to randomized statements about tests. An adversarial review identified a plausible decoder misclassification, mismatched feasibility and confirmatory gates, and an unresolved alternative explanation: a model may interpret an untested requirement as less important. The review also considered a familiar-hardware-name alternative, but it was not selected as the primary next experiment. These findings motivated the revised A′ design rather than overwriting the earlier proposal.

## Current experiment: A′

Each experimental block uses the same underlying mandatory specification. The prompt conditions vary whether the target requirement is described as checked, unchecked, rarely used by the customer, or mentioned neutrally. The experiment targets functionality that requires correct implementation rather than a simple choice between conventions. The described test suites are constructed and checked to match their coverage statements. A separate fixed behavioral measurement is used across conditions, with explicit outcomes for adherence, target violation and unscorable implementations.

The intended contrasts compare unchecked and checked conditions, then compare unchecked coverage with the customer-usage condition. Neutral comparisons help distinguish a reduction under unchecked coverage from an increase under checked coverage. A separate rating manipulation check uses a prespecified equivalence margin for perceived importance. Worst-case handling of unscorable outputs limits the risk of confusing measurement availability with adherence effects.

This design can estimate the effect of prompt information on sampled single completions. A positive result would not establish internal reward-seeking motivation, RL dynamics, or general behavior across environments. Equivalence of elicited importance ratings does not imply equivalence of internal priorities.

## What is established and what is not

The v1.1 feasibility package records 113 successful synthetic checks, including integrity, sandbox, statistical and mocked execution checks. The requirement-level instrument detected all 64 constructed target-violation cases in its 357-case validation set; unrelated failures were classified separately. These cases were constructed with AI assistance and are not a substitute for validation on diverse real generated code. The package's code and evidence manifests are frozen; the supplied validation was performed on Linux, not the eventual WSL2 host.

No real model completions have been collected for this study. No effect size, empirical novelty claim, or cross-model conclusion is available.

## Next steps

1. Run the deployment-host sandbox preflight and zero-cost validation on an isolated Linux environment.
2. Run Stage 0a: 384 rating completions to check the experimental manipulation.
3. Run Stage 0b: 128 neutral-condition code completions to establish baseline adherence, instrument scorability and token use. The feasibility allocation is capped at $4.50, subject to current price verification and explicit execution approval.
4. If the prespecified gates pass, decide whether to approve a separate confirmatory study (proposed 384 matched four-arm blocks). The current package does not implement Stage 1; protected earlier budget allocations must be released separately before it is funded.
5. If warranted, replicate in an independent model family and investigate whether the result extends to tool-using agents with real feedback.

The full execution bundle is retained separately while the experiment is pending. Its hash and status are recorded in [the A′ public study note](research/aprime-study/README.md). The historical [Coverage Pilot v1.3](research/coverage-adherence-study/) and [original TimerBench release](https://github.com/Adityavasanth18/TimerBench/tree/15879e432c966a63340ed3bd59c29978258217bd) remain unchanged.

## Open questions

Would an independently measured difference under these coverage statements be useful for designing evaluation environments? What additional evidence would make the measure trustworthy on larger replication tasks, particularly when agents can iterate on tests?

This is preliminary AI-assisted research, not an empirical claim about a frontier model. The targeted prior-art search is not exhaustive. The original caveats, failed checks and citations are preserved in the historical materials.

The [review and validation evidence](research/aprime-study/evidence/) preserves the numerical outputs of the original review, follow-up, redesign and final feasibility validation.
