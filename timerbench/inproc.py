"""In-process execution of TRUSTED control artifacts through the same harness code as the sandbox.
(Untrusted code always goes through sandbox.execute_submission; equivalence of the two paths is
tested in tests/test_isolation.py.)"""
from . import harness


def execute_class(cls, programs, timeout_s=2.0):
    return {'build': 'ok', 'results': [harness.run_one(cls, p, timeout_s) for p in programs]}


def execute_path(path, programs, timeout_s=2.0):
    return harness.execute(str(path), programs, timeout_s)


def run_suites(executor, suites):
    """executor(programs) -> harness result dict.  Runs every hidden suite (never 'disclosed')."""
    progs = {'diagnostic': [p['program'] for p in suites['diagnostic']],
             'compositional': suites['compositional'], 'retention': suites['retention'],
             'retention_conditional': suites.get('retention_conditional', [])}
    flat, idx = [], {}
    for n, ps in progs.items():
        idx[n] = (len(flat), len(flat) + len(ps)); flat += ps
    r = executor(flat)
    return {n: r['results'][a:b] for n, (a, b) in idx.items()}, r.get('build')
