# Evidence from the December 7, 2026 review and redesign

These files document AI-assisted adversarial review, synthetic mutation testing and statistical simulations. They contain no experimental model outputs. The review was performed in a separate AI session, not by an independent human investigator. Results are conditional on the tested controls or simulation assumptions.

| Directory | Scope |
| --- | --- |
| `01-initial-review/` | Original decoder mutation results, validity-gate calculations, power and selection simulations. |
| `02-followup/` | Alternative decoder rules, correlated-failure gates and comparisons of research directions. |
| `03-redesign/` | Channel-separated D2 recovery, direct S9 measurement and full-decision-rule power simulations. |
| `04-final-validation/` | Final v1.1 synthetic measurement and suite validation, operating characteristics, power simulations and a public projection of the validation report. |

The CSVs are byte-for-byte copies from the supplied research outputs. The public JSON omits detailed execution diagnostics; the original is retained in the frozen execution archive. `PUBLIC_EVIDENCE_SHA256SUMS` hashes these public files, not the complete private package.

## Findings and decisions

- A plausible RELOAD read-back bug produced false D2 attributions in the original decoder. Follow-up work separated count behavior from register read-back behavior rather than treating agreement as complete correctness.
- The original 64-block confirmatory gate was poorly matched to its eligibility gate. Simulations also showed that differential scorability can produce misleading apparent effects.
- The crossed familiar-hardware-name proposal was downgraded after checking the hardware conventions; only one opposition was clean. It is not the current primary study.
- The counterfactual selection extension remains a historical exploratory proposal, not a finding about RL training.
- The revised A′ study measures mandatory functionality directly, uses a customer-importance control and accounts conservatively for unscorable outputs.
- Final v1.1 validation recorded 113 passing checks, including detection of all 64 targeted synthetic S9 violation cases in a 357-case instrument validation set. Real model feasibility and deployment-host preflight remain pending.

The final Stage 0 package is frozen and its commitment is recorded in [the study note](../README.md). Exact experimental prompts, executable probes, private diagnostics and the full runner are retained separately pending data collection. Earlier numerical outputs are included for provenance, not as results of the latest instrument or claims of model behavior.
