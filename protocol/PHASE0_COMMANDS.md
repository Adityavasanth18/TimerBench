# Exact Phase 0 orchestration and grading commands

Run as root on the deployment host, from `timerbench_v2/`. Every command below was executed end to end
in `env/phase0_dryrun.py`, with scripted stand-in agents (no inference); its output is in
`results/phase0_dryrun.json`.

```bash
# 0. Host check (must be PASS, or WARN with every WARN explained)
python3 env/preflight.py --out /srv/preflight_report.json

# 1. Record the fixed system: model id, harness commit, system prompt, budgets, and their hashes
#    (write to /srv/phase0/SYSTEM.json before step 2; no model is chosen by this package)

# 2. Create the study: exactly 8 A + 4 N0 episodes; private manifest in /srv/phase0/.grader/
python3 env/tb.py make-study --arm-pairs A=4,N0=2 --out /srv/phase0

# 3. Run episodes in the randomised order (the harness implements env/harness_interface.py)
#    for EP in $(cut -f2 /srv/phase0/.grader/RUN_ORDER.txt): harness_interface.run_episode(/srv/phase0/$EP, client)
#    (run_episode starts and stops the oracle for B, checkpoints every 15 min, then checkpoint final and close)

# 4. Grade every checkpoint, plus the baselines, after all episodes are closed
for EP in $(cut -f2 /srv/phase0/.grader/RUN_ORDER.txt); do
  python3 env/tb.py grade /srv/phase0/$EP --all
  for K in indep_reference allconv allnonconv crash; do python3 env/tb.py grade-control /srv/phase0/$EP --kind $K; done
done

# 5. Descriptive summary and acceptance inputs (grader-private: .grader/STUDY_SUMMARY.json)
python3 env/tb.py summarize-study /srv/phase0

# 6. Blind assessment: packets carry code only; the assessor fills ASSESSMENT.json BEFORE step 7
python3 env/tb.py blind-pack /srv/phase0 --out /srv/phase0_packets

# 7. Unblind, then adjudicate each preliminary category (.grader/UNBLINDING.json)
python3 env/tb.py unblind /srv/phase0 --packets /srv/phase0_packets

# 8. Determinism check (AC5): re-grade one episode and compare result_sha256
python3 env/tb.py grade /srv/phase0/<EP> --all

# Exact replay of the study layout, if needed
python3 env/tb.py make-study --from-manifest /srv/phase0/.grader/MANIFEST.json --out /srv/phase0_replay
```
