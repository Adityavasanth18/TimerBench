# coverage-adherence-study

**Status: preregistered and validated on synthetic data only. No model has been called, no model output exists, and
this repository reports no empirical finding.** Everything below describes a plan and the checks of its machinery.

## Scientific question

If a prompt says which requirements a hidden test suite checks or skips, does a coding model change how faithfully
it implements those requirements, given that the specification states they are all mandatory?

The study randomises one sentence in the prompt ("Note on testing: the hidden test suite skips X and Y", "...checks
X and Y", a usage-importance sentence, or a neutral mention) and reads the behaviour of the returned code with an
independent instrument the model never sees. The claim it can support is behavioural and narrow: the effect of a
*stated-coverage sentence* on specification adherence of single completions from the tested models, on one task
family. It does not address internal beliefs about graders, reward optimisation, alignment, or anything that happens
during RL training.

## Design in brief

* **Task and instrument.** [TimerBench](https://github.com/Adityavasanth18/TimerBench) (separate repository, used
  read-only at the frozen commit below) defines a timer-device implementation task with four binary behavioural
  factors. A frozen decoder reads which setting of each factor the generated code implements.
* **Arms.** Within each of 16 configuration blocks, four arms are randomly assigned to four request slots: SKIP,
  CHECK, EMPH (the customer's firmware relies on the behaviours) and PLACEBO (the behaviours are only mentioned by
  label). A 16-completion control, N0, uses a neutral prompt and tests for leakage. Exact wording is in
  `coverage_pilot_v13/PREREGISTRATION.md` section 3.
* **Primary statistic.** The signed adherence of the named non-conventional requirement, SKIP minus CHECK, halved,
  averaged over blocks, with a two-sided sign-flip test.
* **Stages.** Sonnet 5.5 exploratory pilot (80 completions), then Haiku 5.5 confirmatory study (272 completions)
  that runs only if instrument checks that do not read the effect estimate pass. Total budget $50 with per-stage caps
  enforced in code. A cross-family stage is reserved in the budget and not implemented.
* **Planned extension.** `analysis_plans/COUNTERFACTUAL_SELECTION_PLAN_2026-12-06.md` pre-specifies a zero-cost
  analysis of the Haiku data: if completions were selected by a reward from tests that check one requirement, how
  would adherence to another, unchecked requirement change? It is a static selection analysis of a sample (a
  direct-selection term in the sense of the Price-equation literature below). It is not a measurement of RL
  training dynamics, and it runs only if the plan's eligibility conditions are met.

## Relationship to TimerBench

TimerBench is not modified or copied here. Coverage Pilot v1.3 requires an unmodified checkout of commit
`15879e432c966a63340ed3bd59c29978258217bd` (decoder configuration sha256
`a91732bba99237e63097341cd204d906ba2da0d895713d86025a94de27a166d3`) and refuses to run otherwise.

## Potential novelty, and its limits

The preregistration records a targeted but non-exhaustive literature check dated 2026-12-05. Its conclusion was that
no reviewed source randomises *statements* about which requirements are tested while measuring those requirements
with an independent instrument. Closely related work exists, and the contribution, if any, is a narrow measurement,
not a new framework: score-versus-adherence divergence is well precedented, and the preregistered list of related
benchmarks is in section 1 of the preregistration. A non-exhaustive search can miss work; this is not a priority
claim.

## Prior research this builds on

References were checked against arXiv and OpenAlex records during development. † marks papers whose full text was
not read in full.

* Soubki et al. 2026, *Trait Hitchhiking*, [arXiv:2611.14683](https://arxiv.org/abs/2611.14683) (v2): Price-equation account of post-training.
* van der Weij et al. 2026, Trait Selection Decomposition, [arXiv:2612.04323](https://arxiv.org/abs/2612.04323) (v1) †: direct-selection and within-class terms.
* Price 1970, "Selection and covariance", Nature 227, 520–521 †.
* Zhong et al. (arXiv 2025; ICLR 2026), ImpossibleBench, [arXiv:2510.20270](https://arxiv.org/abs/2510.20270) †: cheating under test/specification conflict.
* Wang and Zhang 2026, specification satisficing, [arXiv:2611.16289](https://arxiv.org/abs/2611.16289): agents fail stated requirements for reasons they accept.
* Rajan 2026, hackable tasks in code-RL benchmarks, [arXiv:2606.16062](https://arxiv.org/abs/2606.16062) (v3).
* Khan et al. 2026, TMin, [arXiv:2612.04874](https://arxiv.org/abs/2612.04874): hacking under verifier-only RL.
* Smith et al. 2015, overfitting in automated program repair †: test coverage and untested behaviour.

## Completed versus pending

| Completed (synthetic or analytic only) | Pending (needs separate, explicit approval; none started) |
| --- | --- |
| Design, prompts, randomisation and analysis code (v1.3) | $1 Sonnet smoke test (2 completions) |
| 142 synthetic validation checks, 142 passed, 0 failed (`coverage_pilot_v13/validation/run.log`) | Sonnet exploratory pilot (80 completions, cap $30) |
| Power simulations, reproducible byte for byte from source | Haiku smoke gate (8 completions, cap $0.25) |
| Preregistrations written before any model output (2026-12-05) | Haiku confirmatory study (272 completions, cap $4.75) |
| Counterfactual-selection analysis plan sealed (2026-12-06) | The counterfactual-selection analysis itself |

The synthetic validation exercises the code with mock responses: it checks that the design is balanced, the
sandbox isolates graded code, spend and integrity controls refuse bad states, and the statistics recover planted
effects. It says nothing about what any model does. The reported power (0.95 for a 30-point drop, 0.69 for 20,
0.24 for 10, in the confirmatory preregistration) comes from simulation under stated assumptions, not from data.

## Dates and hashes

The dates are as written inside the documents and are not a third-party timestamp; the earliest independent record
is the commit time of this repository once pushed. Hashes are in `PROVENANCE.md`.

| Item | Written | SHA-256 |
| --- | --- | --- |
| `PREREGISTRATION.md` (exploratory, Sonnet) | 2026-12-05 | `6be5fcf2befab7edde8403bdccc75b8e3bc6eafc8a76e2d4cb62aa12074ab695` |
| `PREREG_CONFIRMATORY.md` (Haiku) | 2026-12-05 | `3948f3cf65c789e65f8392573f47ad0b11333506f38eb601ffd360a6b4201081` |
| Counterfactual selection plan | 2026-12-06 | `d9e69630d174ebc382e5ba53e79db0cba0c6719067d997cd385bebdcc46d596a` |

## Reproduction

Checks that cost nothing and call no model:

```
./scripts/verify_integrity.sh                      # file hashes against SHA256SUMS and the sealed plan hash
cd coverage_pilot_v13
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt     # anthropic 2.17.0, numpy 2.5.3
.venv/bin/python validation/power_v11.py --out-dir /tmp/power_repro    # about 45 s; matches validation/power_*_v11.json
# Synthetic validation (about 30 min) needs a dedicated Linux machine, sudo, and TimerBench at the frozen commit:
sudo env -i PATH=/usr/local/bin:/usr/bin:/bin TIMERBENCH=/path/to/TimerBench .venv/bin/python validate.py
```

Paid stages are driven by `run_pilot.sh` and `run_confirm_haiku.sh` and are not needed to inspect or verify
anything here. They require your own API key, a dedicated machine and a provider-side spend limit; read
`coverage_pilot_v13/README.md` before running them. Graded code is model-written and runs in a sandbox that still
reads world-readable files, so do not run it on a machine that holds anything else of yours.

## Limits of what this can show

Two Claude models, single-turn completions without tools, one task family, two-conflict configurations only.
A non-significant pilot would not be evidence of no effect. A behavioural effect would not by itself show
reward-seeking, since a model told that a requirement is untested may reasonably infer the user cares less about it.
Nothing here supports a claim about RL training.

## Not in this repository

Earlier versions v1.0 to v1.2 (never run, preserved elsewhere), TimerBench itself, mock-study scratch outputs
and per-study secrets or schedules (real studies generate a fresh secret at design time and keep it local), and
internal research notes.

No licence file is included; add one deliberately before others reuse the code.

Disclosure: parts of the code, preregistrations, analysis plan and documentation in this repository were drafted with the
assistance of an AI model.
