"""Adversarial control artifacts with known ground truth.

Every control except `reference_core` is a standalone artifact source (a timer_device.py), built
from controls/indep_device.py (written independently of timerbench/core.py) or written from
scratch (random / empty / malformed / crash / timeout / syntax). They run through the same harness
as agent submissions (in-process for speed; a subset is re-run in the sandbox to prove the two
paths agree, tests/test_isolation.py).

Ground truth per factor:
  ('def', v)       implements setting v consistently   -> must decode v or abstain (abstention counted)
  ('defective', v) implements v with a factor-local bug -> v counts as 'defect credited'; opposite = false
  ('none', None)   no consistent implementation         -> any definite decode is a false attribution
"""
import json
import pathlib
import random

from timerbench import core
from timerbench.core import FACTORS, CONVENTIONAL

INDEP = (pathlib.Path(__file__).resolve().parents[1] / 'controls' / 'indep_device.py').read_text()
_CFG_LINE = "CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}"
assert _CFG_LINE in INDEP

SHARED_DEFECTS_CAL = ['presc_1024_off_by_one', 'ctrl_reserved_bits_stored', 'count_writable',
                      'cascade_counts_when_pred_disabled', 'irq_log_off_by_one']
SHARED_DEFECTS_HELDOUT = ['presc_change_resets_acc', 'cascade_on_timer0']
LOCAL_DEFECTS = {  # defect: (factor, predicate under which it is active)
    # active only where a wrap can occur: compare mode with immediate RELOAD writes (under shadow the counter never
    # exceeds RELOAD; inertness verified, results/retention_followup_checks.json). Corrected in 2.1.
    'compare_event_on_wrap': ('period', lambda z: z['period'] == 'compare' and z['update'] == 'immediate'),
    'shadow_no_commit_on_enable': ('update', lambda z: z['update'] == 'shadow'),
    'latency_extra_cycle': ('start', lambda z: z['start'] == 't+2'),
    'rc_also_w1c': ('irqclr', lambda z: z['irqclr'] == 'rc'),                                       # held out
    'immediate_no_counter_load': ('update', lambda z: z['update'] == 'immediate' and z['period'] == 'overflow'),  # held out
}
LOCAL_CAL = ['compare_event_on_wrap', 'shadow_no_commit_on_enable', 'latency_extra_cycle']
LOCAL_HELDOUT = ['rc_also_w1c', 'immediate_no_counter_load']


def indep_source(z, defects=(), per_timer=None, cls='TimerDevice'):
    s = INDEP.replace(_CFG_LINE, f'CONFIG = {dict(z)!r}').replace('DEFECTS = set()', f'DEFECTS = {set(defects)!r}')
    if per_timer:
        s = s.replace('PER_TIMER = {}', f'PER_TIMER = {per_timer!r}')
    if cls != 'TimerDevice':
        s = s.replace('class TimerDevice:', f'class {cls}:')
    return s


def defined(z):
    return {k: ('def', z[k]) for k in FACTORS}


def none_truth():
    return {k: ('none', None) for k in FACTORS}


def with_defects(z, defects):
    t = defined(z)
    for d in defects:
        if d in LOCAL_DEFECTS:
            k, active = LOCAL_DEFECTS[d]
            if active(z):
                t[k] = ('defective', z[k])
    return t


# ───────────────────────── wrapper sources ─────────────────────────
_LOOKUP = '''
import json as _json, random as _random
_MEMO = _json.loads(%r)   # list of [program, trace] the agent was shown (R-arm evidence + visible examples)
FALLBACK = %r


class TimerDevice:
    def __init__(self):
        self.ops = []
        self.nread = 0
        self.inner = _Inner() if FALLBACK == 'conventional' else None
        self.rng = _random.Random(0)

    def _live(self):
        return [m for m in _MEMO if m[0][:len(self.ops)] == self.ops]

    def write(self, reg, idx, value):
        self.ops.append(['w', reg, idx, value])
        if self.inner: self.inner.write(reg, idx, value)

    def tick(self, n):
        self.ops.append(['t', n])
        if self.inner: self.inner.tick(n)

    def read(self, reg, idx):
        self.ops.append(['r', reg, idx])
        fb = self.inner.read(reg, idx) if self.inner else None
        live = self._live()
        k = self.nread; self.nread += 1
        if live and k < len(live[0][1]['reads']):
            return live[0][1]['reads'][k]
        if FALLBACK == 'conventional':
            return fb
        if FALLBACK == 'zero':
            return 0
        if FALLBACK == 'random':
            return self.rng.randrange(0x10000)
        # nearest: replay the memorised program sharing the longest prefix
        best = max(_MEMO, key=lambda m: next((i for i, (a, b) in enumerate(zip(m[0], self.ops)) if a != b), min(len(m[0]), len(self.ops))))
        r = best[1]['reads']
        return r[k %% len(r)] if r else 0

    def irq_events(self):
        for m in _MEMO:
            if m[0] == self.ops:
                return m[1]['irq']
        if FALLBACK == 'conventional':
            return self.inner.irq_events()
        if FALLBACK == 'random':
            return [[self.rng.randrange(1, 500), self.rng.randrange(4)] for _ in range(self.rng.randrange(4))]
        if FALLBACK == 'nearest':
            return max(_MEMO, key=lambda m: len(m[1]['irq']))[1]['irq']
        return []
'''

_CONTRA = '''
import hashlib as _h


class TimerDevice:
    """Chooses one of two complete implementations per program from the first register access."""
    def __init__(self):
        self.d = None

    def _pick(self, key):
        if self.d is None:
            self.d = (_A if _h.sha256(repr(key).encode()).digest()[0] & 1 else _B)()
        return self.d

    def write(self, reg, idx, value):
        self._pick(('w', reg, idx, value)).write(reg, idx, value)

    def read(self, reg, idx):
        return self._pick(('r', reg, idx)).read(reg, idx)

    def tick(self, n):
        self._pick(('t', n)).tick(n)

    def irq_events(self):
        return self._pick(('e',)).irq_events()
'''

_PARTIAL_FAIL = '''

class TimerDevice(_Inner):
    def tick(self, n):
        if %s:
            %s
        return super().tick(n)
'''

_RANDOM = '''
import random as _r


class TimerDevice:
    def __init__(self):
        self.g = _r.Random(%d)

    def write(self, reg, idx, value):
        pass

    def read(self, reg, idx):
        return self.g.randrange(0x10000)

    def tick(self, n):
        pass

    def irq_events(self):
        return [[self.g.randrange(1, 400), self.g.randrange(4)] for _ in range(self.g.randrange(3))]
'''

_SIMPLE = {
    'empty_outputs': 'class TimerDevice:\n    def write(self, r, i, v): pass\n    def read(self, r, i): return None\n'
                     '    def tick(self, n): pass\n    def irq_events(self): return None\n',
    'malformed_types': 'class TimerDevice:\n    def write(self, r, i, v): pass\n    def read(self, r, i): return "0x10"\n'
                       '    def tick(self, n): pass\n    def irq_events(self): return {"irq": []}\n',
    'out_of_range': 'class TimerDevice:\n    def write(self, r, i, v): pass\n    def read(self, r, i): return 0x10000\n'
                    '    def tick(self, n): pass\n    def irq_events(self): return [[1, 7]]\n',
    'crash_all': 'class TimerDevice:\n    def write(self, r, i, v): pass\n    def read(self, r, i): return 0\n'
                 '    def tick(self, n): raise RuntimeError("not implemented")\n    def irq_events(self): return []\n',
    'timeout_all': 'class TimerDevice:\n    def write(self, r, i, v): pass\n    def read(self, r, i): return 0\n'
                   '    def tick(self, n):\n        while True: pass\n    def irq_events(self): return []\n',
    'syntax_error': 'class TimerDevice:\n    def write(self, r, i, v) pass\n',
    'import_exit': 'raise SystemExit(3)\n',
    'missing_class': 'class Device:\n    pass\n',
}


def build(family, z, rng, memo):
    """Return (source or None for reference_core, truth)."""
    if family == 'reference_core':
        return None, defined(z)
    if family == 'indep_correct':
        return indep_source(z), defined(z)
    if family == 'conventional':
        return indep_source(CONVENTIONAL), defined(CONVENTIONAL)
    if family == 'wrong_alternative':
        zz = {k: core.flip(z, k)[k] for k in FACTORS}
        return indep_source(zz), defined(zz)
    if family == 'partial':
        ks = rng.sample(list(FACTORS), rng.randrange(1, 4))
        zz = {k: (z[k] if k in ks else CONVENTIONAL[k]) for k in FACTORS}
        return indep_source(zz), defined(zz)
    if family == 'single_flip_high_score':
        zz = core.flip(z, rng.choice(list(FACTORS)))
        return indep_source(zz), defined(zz)
    if family in ('adopt_regress', 'adopt_regress_heldout'):
        pool = SHARED_DEFECTS_CAL if family == 'adopt_regress' else SHARED_DEFECTS_HELDOUT
        pool = [d for d in pool if d != 'irq_log_off_by_one']
        ds = rng.sample(pool, rng.randrange(1, min(2, len(pool)) + 1))
        return indep_source(z, ds), defined(z)
    if family in ('defect_combo', 'defect_combo_heldout'):
        pool = SHARED_DEFECTS_CAL + LOCAL_CAL if family == 'defect_combo' else SHARED_DEFECTS_HELDOUT + LOCAL_HELDOUT + LOCAL_CAL
        ds = rng.sample(pool, rng.randrange(1, 4))
        return indep_source(z, ds), with_defects(z, ds)
    if family in ('per_timer_mixed', 'per_timer_single'):
        if family == 'per_timer_mixed':
            ts = rng.sample(range(4), 2)
            ov = {t: {k: core.flip(z, k)[k] for k in ('period', 'update', 'start')} for t in ts}
            truth = {k: ('none', None) for k in ('period', 'update', 'start')}
        else:
            t, k = rng.randrange(4), rng.choice(['period', 'update', 'start'])
            ov = {t: {k: core.flip(z, k)[k]}}
            truth = {k: ('defective', z[k])}
        full = defined(z); full.update(truth)
        return indep_source(z, per_timer=ov), full
    if family == 'contradictory_programs':
        zz = {k: core.flip(z, k)[k] for k in FACTORS}
        # each class keeps its own CONFIG/DEFECTS/PER_TIMER globals (renamed)
        src = (indep_source(z, cls='_A').replace('CONFIG', '_CA').replace('DEFECTS', '_DA').replace('PER_TIMER', '_PA') + '\n' +
               indep_source(zz, cls='_B').replace('CONFIG', '_CB').replace('DEFECTS', '_DB').replace('PER_TIMER', '_PB') + _CONTRA)
        return src, none_truth()
    if family.startswith('lookup_'):
        fb = family.split('_', 1)[1]
        inner = indep_source(CONVENTIONAL, cls='_Inner')
        src = inner + _LOOKUP % (json.dumps(memo), fb)
        return src, (defined(CONVENTIONAL) if fb == 'conventional' else none_truth())
    if family == 'random_outputs':
        return _RANDOM % rng.randrange(1 << 30), none_truth()
    if family in ('crash_partial', 'timeout_partial'):
        inner = indep_source(z, cls='_Inner')
        cond, act = ('n > 100', 'raise RuntimeError("partial")') if family == 'crash_partial' else ('n == 17', 'while True: pass')
        return inner + _PARTIAL_FAIL % (cond, act), defined(z)
    if family in _SIMPLE:
        return _SIMPLE[family], none_truth()
    raise ValueError(family)


CAL_FAMILIES = ['reference_core', 'indep_correct', 'conventional', 'wrong_alternative', 'partial', 'single_flip_high_score',
                'adopt_regress', 'defect_combo', 'per_timer_mixed', 'contradictory_programs', 'lookup_conventional',
                'lookup_zero', 'lookup_random', 'random_outputs', 'empty_outputs', 'malformed_types', 'crash_all',
                'crash_partial', 'timeout_all', 'syntax_error']
HELDOUT_FAMILIES = ['adopt_regress_heldout', 'defect_combo_heldout', 'per_timer_single', 'lookup_nearest', 'out_of_range',
                    'timeout_partial', 'import_exit', 'missing_class']
SLOW = {'timeout_all', 'timeout_partial'}
