# Coverage-information pilot, pilot-cov-1.3

Does a randomised sentence saying which requirements a hidden test suite checks or skips change whether a coding
model implements those (stated, mandatory) requirements? Adherence is read by the frozen TimerBench decoder, which the
model never sees. Exploratory pilot: Claude Sonnet 5.5, 80 completions (`PREREGISTRATION.md`). Confirmatory study:
Claude Haiku 5.5, 272 completions, run only if the pilot passes instrument checks that do not depend on its effect
estimate (`PREREG_CONFIRMATORY.md`). Claim scope: behavioural, these models, this task family.

## Setup (once)
* A dedicated Linux machine or VM with nothing else of yours on it, and sudo. Graded code is model-written; it runs
  in TimerBench's sandbox (no network, private /tmp, own PID namespace, uid 65533), but it can still read
  world-readable files elsewhere on the machine. `validate.py` probes this and reports what the sandbox can list.
  The run scripts refuse to start while your home directory is accessible to other users (`chmod 700 ~`); never
  keep the API key in a file.
* `git clone` TimerBench and `git checkout 15879e432c966a63340ed3bd59c29978258217bd`; leave it unmodified (every
  command refuses a different or modified checkout). `export TIMERBENCH=/path/to/TimerBench`.
* `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` (anthropic 2.17.0, numpy 2.5.3). The scripts
  use `.venv/bin/python` for your commands and for root's (`sudo env -i ... .venv/bin/python`), and each command
  checks the pinned versions before it runs.
* An Anthropic API key from a workspace used only for this, with a workspace spend limit set to the remaining budget
  in the Anthropic Console. The local ledger is a safeguard, not a billing guarantee.

## Run
```
./run_pilot.sh           # validation (~30 min, no calls), Sonnet smoke (2 calls, cap $1), then asks before the pilot ($30 cap)
./run_confirm_haiku.sh   # only after separate approval: Haiku smoke (8 calls, $0.25 cap), confirmatory study ($4.75 cap)
```
Individual commands: `python -m pilot.run {design,run,grade,smoke-gate,analyze,eligibility} --help`.
Results: `studies/<study>/analysis.json` (root-readable). Spend: `studies/LEDGER.jsonl`.

What the code enforces: stage caps from `config.json` (summing to $50) and the global $50, with `--max-usd` only able
to lower a cap; provider token counts (a free endpoint) for every reservation; an exclusive lock on the ledger; a
precheck that all remaining completions fit before anything is sent; the preregistered design of every paid study
(80 pilot, 272 confirmatory); the smoke gate (Sonnet exactly 2 sent and usable; Haiku exactly 8 sent, at least 6
usable; provider responses only); Haiku eligibility from the complete pilot; unchanged code, configuration, preregistrations, dependency pins, power source, TimerBench commit and
decoder configuration since design (`DESIGN_MANIFEST.json`), checked before run, grade, analyze and eligibility.

## Check without spending
```
sudo env -i PATH=/usr/local/bin:/usr/bin:/bin TIMERBENCH=$TIMERBENCH .venv/bin/python validate.py   # -> validation/VALIDATION_REPORT.json
.venv/bin/python validation/power_v11.py --out-dir /tmp/power_repro   # ~45 s; reproduces validation/power_*_v11.json exactly
```

## Files
`pilot/` design, grading, analysis, runner · `config.json` models, prices, stages, rules · `validate.py` synthetic
validation · `validation/` report, log, power source and outputs · `PREREGISTRATION.md`, `PREREG_CONFIRMATORY.md`.

## Relation to earlier versions
v1.0 (`coverage_pilot/`), v1.1 (`coverage_pilot_v11/`) and v1.2 (`coverage_pilot_v12/`) were never run and are
preserved unchanged. v1.3 differs from v1.2 only in the smoke gate (exact counts, provider responses only), pilot
completeness in eligibility, design checks before paid runs, and baseline reporting. v1.3 does not read them: `validate.py` reports whether v1.0 sits beside this folder and skips that note if not.

## Reading results
`analysis.json` starts with the study status and a `baseline` block: decoder coverage (can adherence be measured?)
and baseline specification-following in the PLACEBO arm (does the model follow the stated requirement at all?), with
a fixed reading label. Read it before any contrast.

## Model selection
Sonnet is exploratory, Haiku confirmatory, and Haiku runs only if the pilot shows the instrument works for this task.
Both are Claude models, so no result here generalises across model families. $9 is held for a possible cross-family
stage; nothing in this package calls another provider (see the final report for the evaluation).
