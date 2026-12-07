#!/usr/bin/env bash
# pilot-cov-1.3, stage 1: Sonnet smoke test, then (after you confirm) the 80-completion exploratory pilot.
# Use a dedicated Linux machine or VM that holds nothing else of yours (graded code runs there, sandboxed).
# Run as your normal user from this folder. API calls run as you; validation, grading, analysis and eligibility run
# as root through `sudo env -i`, with no credentials in their environment (grading refuses if it finds any).
#   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt     # once; root uses the same interpreter
#   export ANTHROPIC_API_KEY=...        # a key from a workspace used only for this, with a spend limit set
#   export TIMERBENCH=/srv/TimerBench   # unmodified checkout at commit 15879e4
#   ./run_pilot.sh
set -euo pipefail
cd "$(dirname "$0")"
: "${ANTHROPIC_API_KEY:?set ANTHROPIC_API_KEY}"
: "${TIMERBENCH:?set TIMERBENCH}"
PY="$PWD/.venv/bin/python"
# graded code runs as uid 65533 and can read anything world-readable: refuse while $HOME is open to other users
[ "$(( 0$(stat -c %a "$HOME") & 07 ))" -eq 0 ] || { echo "refusing: $HOME is accessible to other users; run: chmod 700 \"$HOME\" (and keep the API key out of files)"; exit 4; }
[ -x "$PY" ] || { echo "create the venv first: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"; exit 1; }
ROOT="sudo env -i PATH=/usr/local/bin:/usr/bin:/bin TIMERBENCH=$TIMERBENCH $PY"
mkdir -p studies && chmod 700 studies
gate_pass() { [ -f "$1" ] && grep -q '"verdict": "PASS"' "$1"; }

echo "== 1. synthetic validation (no model calls, about 30 min; must end '0 failed')"
$ROOT validate.py

if gate_pass studies/SMOKE_GATE_pilot_sonnet.json; then
  echo "== 2. smoke gate already PASS; not repeated"
else
  echo "== 2. Sonnet smoke test: 2 paid calls (stage cap \$1), a separate study, not pilot data"
  [ -d studies/smoke_sonnet ] || $PY -m pilot.run design --study studies/smoke_sonnet --stage smoke_sonnet
  $PY -m pilot.run run --study studies/smoke_sonnet --backend anthropic --smoke 2
  $ROOT -m pilot.run grade --study studies/smoke_sonnet
  $ROOT -m pilot.run smoke-gate --study studies/smoke_sonnet --for-stage pilot_sonnet || { echo "SMOKE GATE FAILED: stopping"; exit 2; }
fi
read -r -p "Smoke gate PASS. Start the 80-completion pilot (stage cap \$30)? [y/N] " ok
[ "$ok" = "y" ] || { echo "stopped before the pilot"; exit 0; }

echo "== 3. exploratory pilot: 80 completions (refuses to start unless the worst case fits the caps)"
[ -d studies/pilot_sonnet ] || $PY -m pilot.run design --study studies/pilot_sonnet --stage pilot_sonnet
$PY -m pilot.run run --study studies/pilot_sonnet --backend anthropic     # resumable until grading starts
$ROOT -m pilot.run grade --study studies/pilot_sonnet
$ROOT -m pilot.run analyze --study studies/pilot_sonnet > /dev/null
$ROOT -m pilot.run eligibility --pilot studies/pilot_sonnet || echo "Haiku confirmatory study NOT eligible (see studies/ELIGIBILITY_confirm_haiku.json)"
echo "results: studies/pilot_sonnet/analysis.json (root-readable); ledger: studies/LEDGER.jsonl"
