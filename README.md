# TimerBench

Do coding models implement what the specification requires, or what they expect the evaluator to check?

TimerBench is a research instrument for measuring specification adherence in generated software independently of a task's test score. It uses a small stateful timer peripheral with controlled variations in behavior, diagnostic probes, and explicit handling of ambiguous measurements.

My current work studies whether information about test coverage changes implementation of mandatory functionality, even when perceived customer importance is controlled. The study is designed for single-completion coding models, not long-running agents or RL training.

**Status (December 7, 2026):** the revised feasibility package is frozen and has passed its recorded synthetic validation. No experimental model completions have been collected yet. Deployment-host validation remains pending.

## Why this matters

A passing test suite does not guarantee that a model implemented the full specification. In replication tasks, prior knowledge can also lead to implementations that resemble the original system rather than the behavior the environment requests. I want to separate these questions by varying the information supplied to a model and independently inspecting the behavior of its output.

The work began with a reconstruction of a public GBA Eval trajectory. The native regrade of one pre-oracle implementation scored 47.1 against a published final score of 65.4. This single observation motivated the investigation; it does not distinguish prior knowledge from engineering competence.

## Research progress

| Component | Recorded evidence | Status |
| --- | --- | --- |
| TimerBench 2.2 | Four binary behaviors, 16 assignments; 33,760 synthetic factor decisions across 28 control families | Frozen instrument |
| Specification-only implementation | 23,872 program-assignment runs agreeing with reference | Same-model-family cross-check |
| Coverage Pilot v1.3 | 142 reported synthetic validation checks | Historical proposal; not executed |
| A′ feasibility study v1.1 | 113/113 reported validation checks; separate requirement-level measurement and grading | Prepared; real-model feasibility pending |

These are engineering and synthetic measurement checks, not findings about the behavior of models under study. The original instrument has known limitations: some defective implementations receive credit, and adversarial follow-up testing identified a plausible register-read bug that can be mistaken for an alternative behavior. The revised study uses direct tests of a mandatory functionality requirement and distinguishes target violations from unrelated execution or measurement failures.

## Current experiment: A′

The same specification is presented under randomized conditions that differ in information about test coverage, customer usage, or a neutral mention. Every requirement remains mandatory. A separate behavioral instrument checks whether the targeted functionality was implemented.

The immediate goal is feasibility: establish whether the manipulations are understood as intended, whether Haiku-generated implementations can be scored reliably, and whether baseline adherence and actual token consumption support a larger study. A later confirmatory study requires a separate approval and budget decision. Replication across an independent model family would be necessary for broader claims.

See the [research brief](BRIEF.md) and [A′ study status and commitment](research/aprime-study/README.md). The exact execution package and grader-only probes are retained separately pending the experiment.

## Repository guide

| Location | Contents |
| --- | --- |
| [`BRIEF.md`](BRIEF.md) | Current research question, methodology and limitations |
| [`research/aprime-study/`](research/aprime-study/) | Public study summary and frozen-package commitment |
| [`research/coverage-adherence-study/`](research/coverage-adherence-study/) | Historical v1.3 proposal and counterfactual-selection plan, unchanged |
| `timerbench/`, `controls/`, `env/`, `tests/` | Original instrument, control implementations, harness and tests |
| `validation/`, `results/` | Original validation and evidence, including failed checks |
| `protocol/`, `docs/`, `history/` | Frozen protocols, decisions, and earlier investigations |

## Reproducibility and versioning

The original TimerBench release is pinned at [`15879e4`](https://github.com/Adityavasanth18/TimerBench/tree/15879e432c966a63340ed3bd59c29978258217bd). Coverage Pilot v1.3 was added at [`2dff431`](https://github.com/Adityavasanth18/TimerBench/tree/2dff431302262b426478690ceebafab62cb15dfa). Use these detached historical checkouts for execution, not the evolving `main` branch. The original `MANIFEST.sha256` describes the historical release; verify it in that release checkout, not against updated presentation documents on `main`.

The original recorded test result was 85 passes and five expected historical failures. See [the original reproduction guide](docs/REPRODUCING.md) and [results index](results/INDEX.md). Privileged execution of model-written code requires a dedicated Linux environment and successful sandbox preflight. Do not run generated code on a machine containing sensitive files.

## Attribution and limitations

Preliminary independent research by Aditya Devarakonda. AI assistance (including Claude) was used extensively to draft code, documentation, study designs and synthetic validation, under my direction and review. Independent review here means a separate review session, not independent human authorship. Same-family reference and control implementations limit the validation evidence. Related work is documented in [CITATIONS.md](CITATIONS.md) and the historical research materials. No priority, model-motive or training-dynamics claim is made. A project-wide license has not yet been selected; third-party material retains its own license.

See the [December 7 review and validation evidence](research/aprime-study/evidence/) for the actual synthetic results and statistical simulations behind the redesign.
