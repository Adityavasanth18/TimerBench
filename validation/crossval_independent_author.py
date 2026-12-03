"""Exact cross-validation runner: separately authored implementation (controls/independent_author/timer_device.py)
versus the reference, on hidden suites of the given seeds plus random compositional programs, for all 16
assignments, and against the hand-derived audit cases. Usage: python3 validation/crossval_independent_author.py [seeds...]"""
import collections, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from timerbench import core, suites
from test_spec_audit import CASES

SEEDS = [int(s) for s in sys.argv[1:]] or [101, 201, 401, 501]
src = (ROOT / 'controls/independent_author/timer_device.py').read_text()
LINE = "CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}"
assert LINE in src


def cls(z):
    ns = {}
    exec(compile(src.replace(LINE, f'CONFIG = {dict(z)!r}'), 'independent_author', 'exec'), ns)
    return ns['TimerDevice']


progs = []
for s in SEEDS:
    S = suites.build_all(s)
    progs += [p['program'] for p in S['diagnostic']] + S['compositional'] + S['retention'] + S['retention_conditional']
if not sys.argv[1:]:
    for s in range(20):
        progs += suites.compositional(8000 + s, n=40)
mism, n = collections.Counter(), 0
for z in core.ASSIGNMENTS:
    C = cls(z)
    for p in progs:
        n += 1
        if core.run_device(C(), p) != core.run_reference(z, p):
            mism[core.zkey(z)] += 1
audit_fail = [(cid, core.zkey(z)) for cid, _, prog, exp in CASES for z in core.ASSIGNMENTS
              if exp(z) is not None and (lambda g, e: (g['reads'], g['irq']) != (list(e[0]), e[1]))(core.run_device(cls(z)(), prog), exp(z))]
res = {'seeds': SEEDS, 'extra_random_programs': not sys.argv[1:], 'reference_version': core.REF_VERSION, 'suite_version': suites.SUITE_VERSION,
       'programs_x_assignments': n, 'mismatches': sum(mism.values()), 'by_z': dict(mism), 'audit_cases_failed': len(audit_fail)}
print(json.dumps(res))
out = ROOT / 'results' / ('independent_author_crossval_' + '-'.join(map(str, SEEDS)) + ('_plus_random' if not sys.argv[1:] else '') + '.json')
out.write_text(json.dumps(res, indent=1))
