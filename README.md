# TimerBench

When a coding agent is asked to rebuild a familiar system, how much of its implementation comes from the specification, and how much comes from what it already knows?

TimerBench is a small research instrument for studying that question. It varies the behavior of a timer peripheral and uses diagnostic probes to identify which behavior a submitted implementation actually follows. The current release contains instrument validation and a proposed experiment, not results from experimental agent runs.

## Motivation

This work began with [GBA Eval](https://github.com/mechanize-work/gba-eval), where agents reconstruct a Game Boy Advance emulator. In a local regrading of a public Grok 4.5 trajectory, the implementation just before its first reference-emulator query scored 47.1 in the native regrade, compared with the published final score of 65.4. It had read two short specification extracts by that point. This could reflect prior knowledge or general engineering competence; the observation alone cannot distinguish them.

Rather than infer the source of an implementation from its score, TimerBench changes the target behavior and measures whether the implementation changes with it. The [research brief](BRIEF.md) explains the motivation, related work and proposed study. The [GBA Eval investigation](history/stage4_gba_eval/REPORT.md) records the earlier analysis.

## Measurement design

The environment models four timers. Four binary choices produce 16 target assignments:

| Behavior | Setting A / Setting B |
|---|---|
| Period definition | Reload on overflow / count to a compare value |
| Reload writes while running | Buffered / immediate |
| Start latency | First count at t+2 / t+1 |
| Interrupt flag clearing | Write-one-to-clear / clear-on-read |

The agent receives information through a specification, recorded traces, an oracle, or no assignment-specific evidence. Hidden probes distinguish the two settings of each factor while varying the remaining factors. The decoder abstains when the evidence is ambiguous. A separate retention suite checks shared functionality.

The original score rewarded adoption of non-default behavior, so a fixed implementation that always chose the unusual settings could score perfectly. The replacement uses signed agreement (+1 for the assigned setting, −1 for its opposite, 0 for abstention) across complementary assignments. A fixed decoded behavior cancels within a pair. This measures how decoded behavior responds to the assignment, not the model's internal reasoning or overall implementation correctness.

See [specification](docs/SPEC.md), [calibration protocol](docs/CALIBRATION_PROTOCOL.md) and [decision record](docs/decisions/DECISION.md).

## What has been validated

| Check | Recorded result |
|---|---|
| Held-out decoder evaluations | 33,760 factor decisions; zero false attributions across 28 synthetic control families |
| Specification-only implementation cross-check | Agreement with reference on 23,872 program-assignment runs |
| Boundary cases | 24 expected-value checks |
| Episode workflow | End-to-end dry run with scripted stand-ins |
| Experimental model runs | None |

These are results from instrument validation, not measures of agent performance. The zero false attributions are relative to the existing synthetic-control labels; decisions share implementations and seeds and are not independent trials. In 243 factor decisions the decoder credited a setting despite a known defect (113 and 130 in the two evaluations). The reference and controls share an AI model family, so the cross-check is not independent authorship. Diagnostic probes exclude disclosed programs, but the separate retention suite has documented overlap with visible examples.

The stored outputs, including failed runs, are indexed in [results/INDEX.md](results/INDEX.md). Two validation gates remain formally failed. The proposed confirmatory average-effect decision rule is not adequate without revision, and deployment-host isolation remains unverified for a future study. See the [audit addendum](docs/decisions/PUBLICATION_AUDIT.md) for the statistical counterexample and open requirements. See [limitations](LIMITATIONS.md) and the [preflight ledger](docs/decisions/PREFLIGHT_LEDGER.md).

## Next experiment

The proposed pilot crosses 16 assignments with two names for the same technical specification: Game Boy Advance timer unit and fictional K7 timer unit. It calls for 32 single completions without tools and blind assessment of all submissions. A shift toward familiar GBA behavior would be evidence of a framing effect in the sampled completions, not proof of memorization. A ceiling effect or decoder failure could instead motivate redesign of the instrument.

The larger agent study is described in the frozen [feasibility protocol](protocol/FEASIBILITY_PROTOCOL.md); its Phase 1 inference rule is on hold pending revision. The pilot is exploratory and neither study has been run.

## Reproduction

Python 3.13 and the packages listed in `requirements.txt` were used for the recorded results. The complete workflow requires Linux; episode creation and sandbox tests additionally require root and util-linux (`unshare`, `setpriv`). Use a disposable Linux VM for privileged tests. GitHub upload does not require Linux.

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest -q
```

The original release records 85 passing tests and five expected historical failures. Reproduction commands, environment details and known output differences are in [docs/REPRODUCING.md](docs/REPRODUCING.md). Run commands that regenerate results in a separate copy, because they overwrite stored evidence.

## Repository layout

| Directory | Purpose |
|---|---|
| `timerbench/` | Reference, probe suites, decoder, score and harness |
| `controls/` | Alternative implementations and adversarial controls |
| `validation/` | Calibration, evaluation and statistical scripts |
| `env/` | Episode tooling, isolation and preflight |
| `tests/` | Regression and correctness checks |
| `protocol/`, `docs/` | Experimental protocols, specification and decisions |
| `results/` | Recorded validation outputs and raw evidence |
| `history/` | Earlier instrument and GBA Eval investigation |

## Attribution and status

TimerBench 2.2 is preliminary research by Aditya Devarakonda. AI assistance was used extensively: Claude generated most of the code and documentation and ran validations under my direction and review. This includes the reference and controls, and a specification-only implementation generated in a separate session by the same model family. This is a methodological limitation, not independent human authorship.

[References and third-party notices](CITATIONS.md) are provided. A project-wide license has not yet been selected. The included third-party license applies to the relevant third-party material. See [release notes](docs/RELEASE_PREPARATION.md) for changes made during preparation for GitHub.
