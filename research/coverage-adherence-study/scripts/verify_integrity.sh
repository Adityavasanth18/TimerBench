#!/usr/bin/env bash
# Verifies this checkout against the recorded hashes. Reads files only; no network, no model calls.
set -euo pipefail
cd "$(dirname "$0")/.."
fail=0
echo "1. Repository file hashes (SHA256SUMS)"
sha256sum -c SHA256SUMS --quiet && echo "   all files match" || fail=1
echo "2. Hashes shipped inside Coverage Pilot v1.3 (coverage_pilot_v13/validation/SHA256SUMS.txt)"
(cd coverage_pilot_v13 && sha256sum -c validation/SHA256SUMS.txt --quiet) && echo "   all files match" || fail=1
echo "3. Sealed counterfactual-selection plan"
(cd analysis_plans && sha256sum -c COUNTERFACTUAL_SELECTION_PLAN_2026-12-06.sha256 --quiet) && echo "   matches" || fail=1
want=d9e69630d174ebc382e5ba53e79db0cba0c6719067d997cd385bebdcc46d596a
got=$(sha256sum analysis_plans/COUNTERFACTUAL_SELECTION_PLAN_2026-12-06.md | cut -d' ' -f1)
[ "$got" = "$want" ] && echo "   equals the hash recorded in README.md" || { echo "   MISMATCH with README hash"; fail=1; }
[ $fail -eq 0 ] && echo "INTEGRITY OK" || { echo "INTEGRITY FAILED"; exit 1; }
