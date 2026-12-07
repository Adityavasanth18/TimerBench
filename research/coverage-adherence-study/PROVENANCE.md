# Provenance

Contents of `coverage_pilot_v13/` are byte-identical to the delivered archive `coverage_pilot_v13.zip`
(sha256 `601d3c1ec1c25148847f3fe2db935690328a3955c9503b8802137e3683aae492`, 20 files), which passed its synthetic
validation (142 of 142 checks). Files were extracted and copied without edits, and the extracted tree was compared
with the validation working tree before publication (all 20 files identical). The archive is not republished
because zip bytes are not reproducible; the per-file hashes are in `SHA256SUMS`.

| Item | Value |
| --- | --- |
| Design version | `pilot-cov-1.3` |
| Exploratory preregistration | written 2026-12-05, sha256 `6be5fcf2befab7edde8403bdccc75b8e3bc6eafc8a76e2d4cb62aa12074ab695` |
| Confirmatory preregistration | written 2026-12-05, sha256 `3948f3cf65c789e65f8392573f47ad0b11333506f38eb601ffd360a6b4201081` |
| `config.json` | `490f97c1d802d126f2046a953ee9cc1093cc9e56ae3c39e102aef163c585ca60` |
| `requirements.txt` | `c92fbe7ce99a9bd2d055b32aff91b2e5ba48003d9a11f0c9105575bc39e929b9` (anthropic 2.17.0, numpy 2.5.3) |
| `validation/power_v11.py` | `aa82ff14f373955445e0d5a2b97f2bde7bc4c577ea9923d6f99003608d0463c5` |
| Counterfactual selection plan | dated 2026-12-06, sha256 `d9e69630d174ebc382e5ba53e79db0cba0c6719067d997cd385bebdcc46d596a` |
| TimerBench commit (frozen, not included) | `15879e432c966a63340ed3bd59c29978258217bd` |
| TimerBench decoder configuration | sha256 `a91732bba99237e63097341cd204d906ba2da0d895713d86025a94de27a166d3` |

## What was deliberately left out

* `validation/studies/` working directory of the validation run: mock studies, each with its own `.grader/SECRET`,
  randomisation schedules, prompts and graded outputs. They are synthetic, were never in the delivered archive, and
  are excluded so that no schedule or secret from any study is published. Real studies draw a fresh 256-bit secret
  at design time (`os.urandom`), so the validation constants in `validate.py` (`'ab'*32`, `'cd'*32`) do not
  reproduce any real study's assignments.
* Earlier package versions (v1.0 to v1.2), TimerBench, and internal research notes.

## Known features of the published files (left unedited to preserve hashes)

* `validation/run.log` and `validation/VALIDATION_REPORT.json` contain the validation machine's working paths
  (`/home/claude/...`) and the probe addresses used in the sandbox network test (`1.1.1.1`, `api.anthropic.com`,
  `pypi.org`). No personal data.
* `validate.py` sets `ANTHROPIC_API_KEY` to the dummy string `sk-ant-DUMMY-PROBE-VALUE` to test that grading
  refuses to run with credentials in the environment. It is not a key.
* The preregistration dates are self-declared inside the documents. The first third-party timestamp is the commit
  time of this repository.
