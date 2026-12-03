"""Recompute Opus 4.8's published section/overall scores from its published subsystem scores,
under (a) the public HEAD grader.yaml (includes 'comprehensive': 0.20 with no testcases) and
(b) renormalisation over the subsystems present. Inputs are values transcribed from
https://gba-eval.com/results/leaderboard.json on 2026-12-01 via WebFetch (raw file not
preservable here: the sandbox egress proxy blocks gba-eval.com)."""
pub = {  # claude-opus-4-8, sections.procedural.subsystems
    'cpu': 0.8888908202921519, 'dma': 0.5000207436283912, 'halt_irq': 1.4636172764406895e-14,
    'memory': 0.5000002007170228, 'timer': 2.827829665139551e-13}
pub_proc, pub_replay, pub_audio, pub_overall = 0.5326418458751416, 0.7739918695047002, 0.6906075769285213, 0.7090450062635527
W = {'cpu': 0.35, 'memory': 0.15, 'comprehensive': 0.20, 'timer': 0.12, 'dma': 0.08, 'halt_irq': 0.10}
num = sum(W[k] * pub[k] for k in pub)
head = num / sum(W.values())                                   # public code: comprehensive avg=0 but weight counted
renorm = num / sum(W[k] for k in pub)                           # weights of present subsystems only
print(f"procedural published      {pub_proc:.6f}")
print(f"procedural renormalised   {renorm:.6f}   (matches published: {abs(renorm-pub_proc)<1e-9})")
print(f"procedural public-HEAD    {head:.6f}")
ov = 0.6 * pub_replay + 0.2 * pub_proc + 0.2 * pub_audio
print(f"overall recomputed        {ov:.6f}   published {pub_overall:.6f}  match={abs(ov-pub_overall)<1e-9}")
print(f"overall under public HEAD {0.6*pub_replay+0.2*head+0.2*pub_audio:.6f}  (delta {100*0.2*(head-pub_proc):+.2f} points)")
