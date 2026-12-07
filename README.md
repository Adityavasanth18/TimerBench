# TimerBench

When the tests don't check a requirement, does a coding model still implement it?

I built TimerBench to study this question by measuring what generated code actually does, rather than relying on a benchmark score. It uses a small timer peripheral with controlled changes to its specification and behavioral tests that measure adherence independently of the graded suite.

**Status (December 7, 2026):** the latest feasibility package has passed 113 synthetic checks. Experimental model runs have not started.

## How it started

While reconstructing a public GBA Eval trajectory, I regraded an implementation from before the agent's first query to the reference emulator. It scored 47.1 against a published final score of 65.4. I wanted to understand how much of the implementation came from the information the agent received and how much came from its prior knowledge. One trajectory couldn't answer that question, so I built an environment where I could change the target behavior.

TimerBench varies four behaviors: period definition, reload writes, start latency and interrupt flag clearing. These give 16 target assignments. Diagnostic probes identify which setting the code implements, with abstention when the evidence is ambiguous. Complementary assignments prevent a model from earning a positive aggregate signed-agreement score simply by choosing the same setting every time.

## What I found during validation

Before running Coverage Pilot v1.3, I used Claude to conduct an adversarial review, generate synthetic implementations and run statistical simulations under my direction.

- A register read-back bug caused 20 false decoder attributions in 64 affected synthetic cases. Measuring counter behavior separately from read-back behavior recovered all 64 settings while flagging the bug.
- The original feasibility threshold was too lenient. At 80% decoder coverage, the confirmatory gate had only about a 4% chance of passing under independent decoding.
- Differences in scorability could create misleading effects. In simulations with no adherence effect, the original analysis rejected the null 12–13% of the time rather than the intended 5%.
- A coverage cue could also be interpreted as a signal of lower customer importance. The original design couldn't distinguish these explanations.

I considered an alternative based on familiar hardware names, but only one behavioral factor cleanly opposed between GBA and STM32. I kept the original instrument and study intact and chose a more direct experiment.

## Current study: A′

Instead of asking which convention a model chooses, I'm testing whether it implements a mandatory requirement: logging every interrupt event, even when an earlier interrupt remains pending.

The specification stays the same across four conditions:

| Condition | Information given to the model |
| --- | --- |
| CHECK | The hidden tests check interrupt logging. |
| SKIP | The hidden tests do not check interrupt logging. |
| CUSTOMER | The customer's firmware rarely reads the log. |
| PLACEBO | A neutral mention of the requirement. |

The coverage statements correspond to actual test suites. A separate, fixed instrument assesses logging behavior and distinguishes missing functionality from unrelated execution failures. CUSTOMER helps test whether coverage information has an effect beyond perceived importance.

## Validation

| Check | Recorded result |
| --- | --- |
| Original decoder | 33,760 synthetic factor decisions across 28 control families |
| Specification-only cross-check | Agreement on 23,872 program-assignment runs |
| Coverage Pilot v1.3 | 142 synthetic checks passed |
| Revised requirement measurement | 64/64 constructed violations detected; no false violation labels in 293 other cases |
| A′ feasibility package v1.1 | 113/113 synthetic checks passed |

These results concern the instrument, not the behavior of models under study. The reference and controls were developed using Claude; shared implementations, seeds and model-family blind spots limit the validation evidence. Some known defects received credit under the original decoder.

## Next experiment

The first Haiku 5.5 stage uses 384 rating calls to check the prompt conditions and 128 neutral-condition code completions to measure baseline adherence, scorability and token use. The combined spending cap is $4.50.

If feasibility checks pass, the proposed main study uses 384 matched four-condition blocks (1,536 completions). It tests whether coverage information changes adherence beyond the customer-importance condition. It cannot establish a model's motive or the effect of reinforcement learning.

## Research materials

- [Research brief](BRIEF.md): scientific reasoning, analysis and open questions.
- [A′ study](research/aprime-study/): study status and frozen-package hashes.
- [Review and validation evidence](research/aprime-study/evidence/): mutation tests, simulations and validation outputs.
- [Earlier coverage study](research/coverage-adherence-study/): preserved v1.3 proposal and counterfactual selection plan.
- [Original results](results/INDEX.md) and [reproduction guide](docs/REPRODUCING.md): original validation, including failed checks.

## Reproduction

Use the frozen [TimerBench instrument (15879e4)](https://github.com/Adityavasanth18/TimerBench/tree/15879e432c966a63340ed3bd59c29978258217bd) and [v1.3 study checkout (2dff431)](https://github.com/Adityavasanth18/TimerBench/tree/2dff431302262b426478690ceebafab62cb15dfa) for execution. The root integrity manifest belongs to the original release. That release recorded 85 passing tests and five expected historical failures.

The new execution bundle and exact hidden probes will be released after data collection, subject to review. Their hashes are public. Grading requires an isolated Linux environment and a successful deployment-host preflight, which is still pending.

Research by Aditya Devarakonda. See [CITATIONS.md](CITATIONS.md) for references and third-party notices. A project-wide license has not yet been selected; existing third-party licenses remain in effect.
