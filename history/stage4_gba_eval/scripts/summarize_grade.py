"""Summarise a grader summary.json under (a) the unchanged public HEAD aggregation and
(b) renormalisation over subsystems that have testcases (what the published leaderboard uses).
Usage: python3 -I summarize_grade.py <results_dir> [published_overall]"""
import json, sys
d = json.load(open(sys.argv[1] + '/summary.json'))
W = {'procedural': {'cpu': .35, 'memory': .15, 'comprehensive': .20, 'timer': .12, 'dma': .08, 'halt_irq': .10}}
S = d['sections']
proc = S['procedural']['subsystems']
present = [k for k in proc if k != 'comprehensive']
renorm = sum(W['procedural'][k] * proc[k] for k in present) / sum(W['procedural'][k] for k in present)
head = S['procedural']['score']
ov_head = 0.6 * S['replay']['score'] + 0.2 * head + 0.2 * S['audio']['score']
ov_ren = 0.6 * S['replay']['score'] + 0.2 * renorm + 0.2 * S['audio']['score']
out = {'candidate': d['candidate'], 'candidate_sha256': d.get('candidate_sha256'),
       'replay': S['replay']['score'], 'audio': S['audio']['score'],
       'procedural_public_head': head, 'procedural_renormalised': renorm,
       'overall_public_head': ov_head, 'overall_renormalised': ov_ren,
       'overall_reported_by_grader': d.get('overall')}
if len(sys.argv) > 2:
    out['published_overall'] = float(sys.argv[2]); out['diff_renorm_minus_published'] = ov_ren - float(sys.argv[2])
print(json.dumps(out, indent=1))
