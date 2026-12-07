# A′: evaluator coverage and specification adherence

Status: frozen feasibility package v1.1, December 7, 2026. No experimental model calls have been made.

The experiment varies information about test coverage and customer usage while holding the mandatory specification fixed. An independent behavioral measure checks the target functionality and reports unscorable outcomes separately. The study begins with manipulation and instrument feasibility checks; it does not yet estimate the main coverage effect.

| Stage | Planned samples | Status |
| --- | --- | --- |
| 0a: manipulation check | 384 rating calls | Pending |
| 0b: baseline and scorability | 128 code completions | Pending |
| 1: four-arm study | 384 blocks / 1,536 completions | Proposed; not implemented in this package or approved |
| Replication | Independent model family | Proposed |

The package's recorded Linux validation passed 113/113 synthetic checks. Deployment-host checks, current pricing and real-model feasibility remain unverified. The Stage 0 combined cap is $4.50 under the existing joint $50 budget; later stages require new approval.

## Frozen artifact commitment

The complete execution archive is retained outside this public repository so grader-only probe details, exact prompts and evaluation machinery are not disclosed before data collection. The following SHA-256 values commit to the bytes of the existing package and its manifests. They do not themselves prove when the archive was created or independently establish its contents; this public note records the commitment at the time it is published.

| Artifact | SHA-256 |
| --- | --- |
| `aprime_stage0_v1.1.zip` | `a852e2de9b27a324fca92341f34418eee93e48b5efc600473aefd51600c8ca52` |
| Package `SHA256SUMS` | `a9b9cee009de2a469f8ef8543e414826c1268dc7189af44482950d7a18c39be9` |
| Frozen probe file | `e3649051b0ba5b768f348116d28df9aebeb6262243c24b1b62e270e408dffa26` |

Execution uses a detached TimerBench instrument checkout at `15879e432c966a63340ed3bd59c29978258217bd` and the v1.3 configuration and budget ledger associated with `2dff431302262b426478690ceebafab62cb15dfa`. Neither historical study is modified. The v1.3 ledger must reflect any actual earlier spending before new execution. The public documentation is not a runnable distribution of A′.

The original instrument and v1.3 study are already public, so the withholding of the new bundle does not establish that the model has never encountered related material. The later report should disclose this exposure and the release policy. Exact evaluation materials and reproducibility evidence can be released after data collection, subject to review for secrets and third-party rights.

See [the current research brief](../../BRIEF.md) and [historical coverage pilot](../coverage-adherence-study/README.md).

## Public evidence

The [evidence directory](evidence/) contains the original review CSVs, follow-up results, redesign simulations and final v1.1 validation evidence. These are synthetic or simulated results, not experimental model data.
