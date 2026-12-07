#!/usr/bin/env bash
# pilot-cov-1.3-C: Haiku smoke gate (8 calls, cap $0.25), then the confirmatory study (272 calls,
# cap $4.75). Needs separate approval and an ELIGIBLE file from the Sonnet pilot; the code refuses without it.
# Same setup as run_pilot.sh.
set -euo pipefail
cd "$(dirname "$0")"
: "${ANTHROPIC_API_KEY:?}"; : "${TIMERBENCH:?}"
PY="$PWD/.venv/bin/python"
# graded code runs as uid 65533 and can read anything world-readable: refuse while $HOME is open to other users
[ "$(( 0$(stat -c %a "$HOME") & 07 ))" -eq 0 ] || { echo "refusing: $HOME is accessible to other users; run: chmod 700 \"$HOME\" (and keep the API key out of files)"; exit 4; }
ROOT="sudo env -i PATH=/usr/local/bin:/usr/bin:/bin TIMERBENCH=$TIMERBENCH $PY"
grep -q '"verdict": "ELIGIBLE"' studies/ELIGIBILITY_confirm_haiku.json 2>/dev/null || { echo "not eligible: stopping"; exit 3; }
if ! grep -q '"verdict": "PASS"' studies/SMOKE_GATE_confirm_haiku.json 2>/dev/null; then
  [ -d studies/smoke_haiku ] || $PY -m pilot.run design --study studies/smoke_haiku --stage smoke_haiku
  $PY -m pilot.run run --study studies/smoke_haiku --backend anthropic --smoke 8
  $ROOT -m pilot.run grade --study studies/smoke_haiku
  $ROOT -m pilot.run smoke-gate --study studies/smoke_haiku --for-stage confirm_haiku || { echo "HAIKU SMOKE GATE FAILED"; exit 2; }
fi
[ -d studies/confirm_haiku ] || $PY -m pilot.run design --study studies/confirm_haiku --stage confirm_haiku --replicates 4
$PY -m pilot.run run --study studies/confirm_haiku --backend anthropic
$ROOT -m pilot.run grade --study studies/confirm_haiku
$ROOT -m pilot.run analyze --study studies/confirm_haiku > /dev/null
sudo python3 -c "import json;a=json.load(open('studies/confirm_haiku/analysis.json'));print(a['status'], a['decision'])"
