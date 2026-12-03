# TimerBench

When a coding agent is asked to rebuild a familiar system, how much of what it writes comes from the specification, and how much from what it already knows?

TimerBench is a small research instrument for studying that question. It varies the behavior of a timer peripheral, then uses diagnostic probes to work out which behavior a submitted implementation actually follows. So far the repository holds validation of the instrument and a proposed experiment. No agent has been run as an experimental subject yet.

## Motivation

This started with GBA Eval, where agents reconstruct a Game Boy Advance emulator. I reconstructed Grok 4.5's implementation as it stood just before its first query to the reference emulator. In a native regrade it scored 47.1, against a published final score of 65.4, and by that point it had read two short specification extracts. That could be prior knowledge or plain engineering competence, and one observation can't tell the two apart.

So instead of guessing where an implementation came from by looking at its score, TimerBench changes the target behavior and checks whether the implementation changes with it. The research brief covers the motivation, related work and the proposed study. The GBA Eval investigation has the earlier analysis.

## Measurement design

The environment models four timers. Four binary choices give 16 target assignments:

| Behavior                    | Setting A / Setting B                         |
| --------------------------- | --------------------------------------------- |
| Period definition           | Reload on overflow / count to a compare value |
| Reload writes while running | Buffered / immediate                          |
| Start latency               | First count at t+2 / t+1                      |
| Interrupt flag clearing     | Write-one-to-clear / clear-on-read            |

The agent learns the assignment from a specification, from recorded traces or through an oracle, or gets no assignment-specific evidence at all. Hidden probes tell the two settings of each factor apart while the other factors vary, and the decoder abstains when the evidence is ambiguous. A separate retention suite checks the functionality that all assignments share.

My first score rewarded adopting non-default behavior, so a fixed implementation that always picked the unusual settings could score perfectly. I replaced it with signed agreement across complementary assignments: +1 for the assigned setting, −1 for its opposite, 0 when the decoder abstains. A fixed decoded behavior cancels out within a pair. The score tells you how the decoded behavior responds to the assignment. It says nothing about the model's internal reasoning or about whether the implementation is correct overall.

The details are in the specification, the calibration protocol and the decision record.

## What has been validated

| Check                                         | Recorded result                                                                       |
| --------------------------------------------- | ------------------------------------------------------------------------------------- |
| Held-out decoder evaluations                  | 33,760 factor decisions; zero false attributions across 28 synthetic control families |
| Specification-only implementation cross-check | Agreement with reference on 23,872 program-assignment runs                            |
| Boundary cases                                | 24 expected-value checks                                                              |
| Episode workflow                              | End-to-end dry run with scripted stand-ins                                            |
| Experimental model runs                       | None                                                                                  |

Everything in this table validates the instrument; none of it measures agents. Some caveats on the numbers. "Zero false attributions" is relative to the labels the synthetic controls already carry, and the decisions share implementations and seeds, so they aren't independent trials. In 243 factor decisions (113 and 130 in the two evaluations) the decoder credited a setting even though the implementation had a known defect. The reference and the controls come from the same AI model family, so the cross-check isn't independent authorship. And while the diagnostic probes exclude every disclosed program, the separate retention suite has a documented overlap with the visible examples.

Every stored output, failed runs included, is indexed in results/INDEX.md. Two validation gates are still formally failed. The proposed confirmatory decision rule for average effects needs revising before it can be used, and isolation on the deployment host hasn't been verified for a future study. The audit addendum has the statistical counterexample and the open requirements, and LIMITATIONS.md and the preflight ledger cover the rest.

## Next experiment

The pilot I'm proposing crosses the 16 assignments with two names for the same technical specification: "Game Boy Advance timer unit" and a fictional "K7 timer unit". It calls for 32 single completions without tools, and blind assessment of every submission. If completions drift toward familiar GBA behavior under the GBA name, that is evidence of a framing effect in those sampled completions. It wouldn't prove memorization. If agreement hits a ceiling, or the decoder fails, that would be a reason to redesign the instrument instead.

The larger agent study is described in the frozen feasibility protocol. Its Phase 1 inference rule is on hold until it has been revised. The pilot is exploratory, and neither study has been run.

## Reproduction

The recorded results used Python 3.13 and the packages in `requirements.txt`. The full workflow needs Linux. Creating episodes and running the sandbox tests also need root and util-linux (`unshare`, `setpriv`), so run the privileged tests in a disposable Linux VM.

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest -q
```

The original release recorded 85 passing tests and five expected historical failures. docs/REPRODUCING.md has the reproduction commands, environment details and known output differences. Commands that regenerate results overwrite the stored evidence, so run them in a separate copy.

## Repository layout

| Directory            | Purpose                                              |
| -------------------- | ---------------------------------------------------- |
| `timerbench/`        | Reference, probe suites, decoder, score and harness  |
| `controls/`          | Alternative implementations and adversarial controls |
| `validation/`        | Calibration, evaluation and statistical scripts      |
| `env/`               | Episode tooling, isolation and preflight             |
| `tests/`             | Regression and correctness checks                    |
| `protocol/`, `docs/` | Experimental protocols, specification and decisions  |
| `results/`           | Recorded validation outputs and raw evidence         |
| `history/`           | Earlier instrument and GBA Eval investigation        |

## Attribution and status

TimerBench 2.2 is preliminary research by Aditya Devarakonda. I used AI assistance heavily: Claude wrote most of the code and documentation and ran the validations, under my direction and review. That includes the reference, the controls and the specification-only implementation, which the same model family produced in a separate session. This limits the cross-check, because there is no independently written human implementation to compare against.

References and third-party notices are in CITATIONS.md. I haven't chosen a project-wide license yet. Third-party material is covered by its own included license. The release notes list the changes made while preparing the repository for GitHub.
