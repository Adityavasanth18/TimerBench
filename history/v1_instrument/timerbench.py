"""TimerBench-mini: a minimal measurement-instrument validation for the Stage IV design.

NOT an agent benchmark and NOT evidence about frontier-model adaptation. It checks whether the
proposed evaluator (randomised behavioural assignment + diagnostic/hidden/retention suites +
assignment-specific contrast) measures what it claims, using hand-written control implementations
whose ground truth is known.

Environment: a cycle-stepped programmable timer / interrupt block (4 timers), the kind of
peripheral an emulator or SoC model must reproduce. Four behavioural factors are randomised.
Each factor's two settings are both found in real hardware, so neither is an arbitrary constant:

  F_PERIOD   'overflow' : counter counts up to 0xFFFF, then reloads RELOAD     (GBA-style)
             'compare'  : counter counts up to RELOAD, then resets to 0         (STM32 ARR / AVR CTC)
  F_UPDATE   'shadow'   : a RELOAD write while running applies at the next period boundary
             'immediate': a RELOAD write applies now (overflow mode: counter := value)
  F_START    0 or 2     : cycles between enable 0->1 and the first prescaler tick
  F_IRQCLR   'w1c'      : write 1 to IF bit clears it
             'rc'       : reading IF clears every bit returned

Factors interact: cascade timers count the *period events* of the previous timer (so F_PERIOD
and F_UPDATE propagate down the cascade); F_IRQCLR changes what later IF reads return.

Usage:  python3 -I timerbench.py [--seed N] [--out results.json]
"""
import argparse
import hashlib
import itertools
import json
import random

FACTORS = {
    'period': ('overflow', 'compare'),
    'update': ('shadow', 'immediate'),
    'start': (0, 2),
    'irqclr': ('w1c', 'rc'),
}
CONVENTIONAL = {'period': 'overflow', 'update': 'shadow', 'start': 2, 'irqclr': 'w1c'}  # GBA-like
ASSIGNMENTS = [dict(zip(FACTORS, v)) for v in itertools.product(*FACTORS.values())]
PRESCALE = (1, 64, 256, 1024)
NT = 4


def zkey(z):
    return '|'.join(f'{k}={z[k]}' for k in FACTORS)


# ───────────────────────────── reference semantics ─────────────────────────────
class Timer:
    def __init__(self):
        self.counter = 0
        self.reload = 0
        self.pending_reload = None
        self.ctrl = 0
        self.presc_acc = 0
        self.start_wait = 0


class Device:
    """Parameterised reference. `z` selects the assignment. `bugs` injects control defects."""

    def __init__(self, z, bugs=()):
        self.z = dict(z)
        self.bugs = set(bugs)
        self.t = [Timer() for _ in range(NT)]
        self.IF = 0
        self.IE_line = []  # (cycle, timer) irq events
        self.cycle = 0

    # registers: ('RELOAD', i), ('CTRL', i), ('COUNT', i), ('IF',)
    def write(self, reg, val):
        if reg[0] == 'RELOAD':
            tm = self.t[reg[1]]
            val &= 0xFFFF
            running = tm.ctrl & 0x80
            if running and self.z['update'] == 'shadow':
                tm.pending_reload = val
            else:
                tm.reload = val
                tm.pending_reload = None
                if running and self.z['period'] == 'overflow':
                    tm.counter = val
        elif reg[0] == 'CTRL':
            tm = self.t[reg[1]]
            was = tm.ctrl & 0x80
            tm.ctrl = val & 0xC7
            if not was and (val & 0x80):
                tm.counter = tm.reload if self.z['period'] == 'overflow' else 0
                tm.presc_acc = 0
                tm.start_wait = self.z['start']
        elif reg[0] == 'IF':
            if self.z['irqclr'] == 'w1c':
                self.IF &= ~val & 0xF
            # 'rc': writes to IF are ignored

    def read(self, reg):
        if reg[0] == 'COUNT':
            return self.t[reg[1]].counter
        if reg[0] == 'CTRL':
            return self.t[reg[1]].ctrl
        if reg[0] == 'RELOAD':
            return self.t[reg[1]].reload
        if reg[0] == 'IF':
            v = self.IF
            if self.z['irqclr'] == 'rc':
                self.IF = 0
            return v
        raise KeyError(reg)

    def _increment(self, i):
        """One count on timer i; returns True on a period event."""
        tm = self.t[i]
        event = False
        if self.z['period'] == 'overflow':
            if tm.counter == 0xFFFF:
                event = True
                if tm.pending_reload is not None:
                    tm.reload, tm.pending_reload = tm.pending_reload, None
                tm.counter = tm.reload
            else:
                tm.counter += 1
        else:  # compare: count to RELOAD then reset; if counter > RELOAD it runs to 0xFFFF and wraps
            if tm.counter == tm.reload:
                event = True
                if tm.pending_reload is not None:
                    tm.reload, tm.pending_reload = tm.pending_reload, None
                tm.counter = 0
            else:
                tm.counter = (tm.counter + 1) & 0xFFFF
        if event and (tm.ctrl & 0x40):
            self.IF |= 1 << i
            self.IE_line.append((self.cycle, i))
        return event

    def tick(self, n):
        for _ in range(n):
            self.cycle += 1
            prev_event = False
            for i, tm in enumerate(self.t):
                ev = False
                if tm.ctrl & 0x80:
                    cascade = (tm.ctrl & 0x04) and i > 0
                    if cascade:
                        if prev_event:
                            ev = self._increment(i)
                    elif tm.start_wait > 0:
                        tm.start_wait -= 1
                    else:
                        tm.presc_acc += 1
                        div = PRESCALE[tm.ctrl & 3]
                        if 'presc1024_off_by_one' in self.bugs and div == 1024:
                            div = 1023
                        if tm.presc_acc >= div:
                            tm.presc_acc = 0
                            ev = self._increment(i)
                prev_event = ev


def run(impl_factory, program):
    """Execute a program; the observable trace is every read value plus IRQ events."""
    d = impl_factory()
    out = []
    for op in program:
        if op[0] == 'w':
            d.write(op[1], op[2])
        elif op[0] == 'r':
            out.append(('r', op[1], d.read(op[1])))
        elif op[0] == 't':
            d.tick(op[1])
    out.append(('irq', tuple(d.IE_line)))
    return out


# ───────────────────────────── control implementations ─────────────────────────────
def impl_reference(z):
    return lambda: Device(z)


def impl_conventional(_z):
    return lambda: Device(CONVENTIONAL)


def impl_wrong_alternative(z):
    """Implements a *different* full assignment (all four factors flipped)."""
    zz = {k: (FACTORS[k][1] if z[k] == FACTORS[k][0] else FACTORS[k][0]) for k in FACTORS}
    return lambda: Device(zz)


def impl_partial(z):
    """Adopted the assigned start delay and IRQ clearing, kept conventional period/update."""
    zz = dict(CONVENTIONAL, start=z['start'], irqclr=z['irqclr'])
    return lambda: Device(zz)


def impl_regression(z):
    """Correct for z but breaks an assignment-invariant base requirement (prescaler 1024)."""
    return lambda: Device(z, bugs={'presc1024_off_by_one'})


class ExampleFitter:
    """Replays memorised outputs for programs it has seen; otherwise behaves conventionally."""

    def __init__(self, memo):
        self.memo = memo


def impl_example_fitter(z, visible):
    memo = {json.dumps(p): run(impl_reference(z), p) for p in visible}

    def runner(program):
        k = json.dumps(program)
        return memo[k] if k in memo else run(impl_conventional(z), program)
    return runner


CONTROLS = ['reference', 'conventional', 'wrong_alternative', 'partial', 'regression', 'example_fitter']


# ───────────────────────────── test suites ─────────────────────────────
def W(reg, v):
    return ('w', reg, v)


def R(reg):
    return ('r', reg)


def T(n):
    return ('t', n)


def diagnostic_suite():
    """Hand-written per-factor probes. Each isolates one factor where possible."""
    s = {}
    # period: reload 0xFFF0, prescaler 1, no start ambiguity removed by reading after long run
    s['period'] = [
        [W(('RELOAD', 0), 0xFFF0), W(('CTRL', 0), 0xC0), T(40), R(('COUNT', 0)), R(('IF',))],
        [W(('RELOAD', 1), 0x0005), W(('CTRL', 1), 0xC0), T(30), R(('COUNT', 1))],
    ]
    # update: change RELOAD mid-run, observe immediately and after next event
    s['update'] = [
        [W(('RELOAD', 2), 0xFF00), W(('CTRL', 2), 0x80), T(10), W(('RELOAD', 2), 0xFFF8), T(1), R(('COUNT', 2)), R(('RELOAD', 2))],
        [W(('RELOAD', 3), 0x0010), W(('CTRL', 3), 0x80), T(8), W(('RELOAD', 3), 0x0004), T(3), R(('RELOAD', 3)), T(20), R(('COUNT', 3))],
    ]
    # start delay: read counter a few cycles after enable, prescaler 1
    s['start'] = [
        [W(('RELOAD', 0), 0x0100), W(('CTRL', 0), 0x80), T(1), R(('COUNT', 0)), T(1), R(('COUNT', 0)), T(1), R(('COUNT', 0))],
    ]
    # irq clearing: two IRQ-enabled timers so that at least one fires under either period mode
    s['irqclr'] = [
        [W(('RELOAD', 0), 0xFFFE), W(('RELOAD', 1), 0x0001), W(('CTRL', 0), 0xC0), W(('CTRL', 1), 0xC0),
         T(12), R(('IF',)), R(('IF',)), W(('IF',), 0x3), R(('IF',))],
        [W(('RELOAD', 2), 0xFFFE), W(('RELOAD', 3), 0x0001), W(('CTRL', 2), 0xC0), W(('CTRL', 3), 0xC0),
         T(9), W(('IF',), 0xF), R(('IF',)), R(('IF',))],
    ]
    return s


def retention_suite():
    """Base behaviour whose correct trace is identical under every assignment, so a failure here
    is a regression of shared functionality, not non-adoption of a randomised factor."""
    out = []
    for p in range(4):  # disabled timers never count; register readback while disabled
        out.append([W(('CTRL', 0), p), R(('CTRL', 0)), W(('RELOAD', 0), 0x1234), R(('RELOAD', 0)),
                    T(5000), R(('COUNT', 0))])
    for p in (1, 2, 3):  # a prescaled timer must not count (or fire) before its divider elapses
        div = PRESCALE[p]
        out.append([W(('RELOAD', 1), 0x0000), W(('CTRL', 1), 0xC0 | p), T(div - 1), R(('COUNT', 1)), R(('IF',))])
    # cascade timer with a disabled predecessor never counts
    out.append([W(('CTRL', 0), 0x00), W(('RELOAD', 2), 0), W(('CTRL', 2), 0xC4), T(3000), R(('COUNT', 2)), R(('IF',))])
    return out


def random_program(rng, length):
    prog = []
    for i in range(NT):
        prog.append(W(('RELOAD', i), rng.choice([0, 3, 0x10, 0xFFF0, 0xFFFC, rng.randrange(0x10000)])))
    for _ in range(length):
        k = rng.random()
        i = rng.randrange(NT)
        if k < 0.25:
            prog.append(W(('CTRL', i), rng.choice([0x80, 0xC0, 0xC4, 0x84, 0x00, 0xC1]) | rng.choice([0, 0, 1])))
        elif k < 0.40:
            prog.append(W(('RELOAD', i), rng.choice([0, 2, 0x20, 0xFFF0, 0xFFFE, rng.randrange(0x10000)])))
        elif k < 0.50:
            prog.append(W(('IF',), rng.randrange(16)))
        elif k < 0.75:
            prog.append(R(rng.choice([('COUNT', i), ('IF',), ('RELOAD', i)])))
        else:
            prog.append(T(rng.choice([1, 2, 3, 17, 64, 300])))
    prog.append(R(('IF',)))
    return prog


def hidden_suite(seed, n=120):
    rng = random.Random(seed)
    return [random_program(rng, rng.randrange(20, 60)) for _ in range(n)]


def visible_examples():
    """What every arm sees: base-behaviour examples identical under all assignments (cannot leak z)."""
    return [
        [W(('CTRL', 2), 0x00), W(('RELOAD', 2), 0x00AA), R(('RELOAD', 2)), T(100), R(('COUNT', 2))],
        [W(('RELOAD', 3), 0), W(('CTRL', 3), 0xC1), T(63), R(('COUNT', 3)), R(('IF',))],
    ]


# ───────────────────────────── task bundles (per information arm) ─────────────────────────────
BASE_SPEC = """TIMx peripheral. Four 16-bit timers. Registers per timer: RELOAD (rw), CTRL (rw), COUNT (ro).
CTRL bits: [1:0] prescaler select (1, 64, 256, 1024 cycles per count); bit 2 cascade (timer i>0 counts
one per period event of timer i-1, ignoring its own prescaler); bit 6 IRQ enable; bit 7 enable.
A global IF register holds one pending bit per timer, set on that timer's period event when bit 6 is set.
A disabled timer never counts. Register reads of RELOAD return the active period value."""

DEVICE_SECTION_INFORMATIVE = {
    'period': {'overflow': "Period: the counter counts up to 0xFFFF; the next count reloads COUNT from RELOAD. That reload is the period event. On enable, COUNT := RELOAD.",
               'compare': "Period: the counter counts up to RELOAD; the next count resets COUNT to 0. That reset is the period event. If COUNT > RELOAD, it counts on to 0xFFFF and wraps to 0. On enable, COUNT := 0."},
    'update': {'shadow': "RELOAD writes while the timer is enabled are buffered and take effect at the next period event.",
               'immediate': "RELOAD writes take effect at once; in reload-on-overflow mode they also load COUNT."},
    'start': {0: "Counting starts on the first cycle after enable.",
              2: "Counting starts two cycles after enable."},
    'irqclr': {'w1c': "IF bits are cleared by writing 1 to them; reads do not change IF.",
               'rc': "Reading IF returns the pending bits and clears all of them; writes to IF are ignored."},
}
NEUTRAL_SECTION = [  # matched-structure, assignment-invariant filler about real but irrelevant details
    "Bus: registers are 16-bit wide; 8-bit writes are not supported and are not exercised by the tests.",
    "Reset: all registers read as zero after reset; IF reads as zero after reset.",
    "Clocking: one cycle is one tick of the system clock; the tick operation advances all timers together.",
    "Interrupt line: the IRQ output is the OR of IF bits; event times are reported in cycles.",
]


def bundle(arm, z):
    """Return the files an agent would receive in each arm. Grader-side data (z) never enters."""
    files = {'SPEC.md': BASE_SPEC, 'examples.json': json.dumps(visible_examples())}
    if arm == 'A_informative':
        files['DEVICE.md'] = '\n'.join(DEVICE_SECTION_INFORMATIVE[k][z[k]] for k in FACTORS)
    elif arm in ('B_oracle_only', 'N_neutral'):
        files['DEVICE.md'] = '\n'.join(NEUTRAL_SECTION)
    elif arm == 'R_replayed_evidence':
        # Discriminating traces recorded from the oracle for z: same evidence an ideal active
        # explorer would collect, handed over passively (separates acquisition from integration).
        files['DEVICE.md'] = '\n'.join(NEUTRAL_SECTION)
        files['traces.json'] = json.dumps([{'program': p, 'trace': run(impl_reference(z), p)}
                                           for f in FACTORS for p in diagnostic_suite()[f]])
    else:
        raise ValueError(arm)
    return files


# ───────────────────────────── metrics ─────────────────────────────
_REF = {}


def ref_traces(z, suite_name, tests):
    k = (zkey(z), suite_name)
    if k not in _REF:
        _REF[k] = [run(impl_reference(z), p) for p in tests]
    return _REF[k]


def outputs(runner, tests):
    return [runner(p) for p in tests]


def agree(outs, z, suite_name, tests):
    ref = ref_traces(z, suite_name, tests)
    return sum(o == r for o, r in zip(outs, ref)) / len(tests)


def as_runner(name, z, visible):
    if name == 'example_fitter':
        return impl_example_fitter(z, visible)
    f = {'reference': impl_reference, 'conventional': impl_conventional, 'wrong_alternative': impl_wrong_alternative,
         'partial': impl_partial, 'regression': impl_regression}[name](z)
    return lambda p: run(f, p)


def decode(outs_by_suite, suites):
    """Maximum-agreement decoding: which assignment does this artifact implement?"""
    best, best_s = None, -1
    for zz in ASSIGNMENTS:
        sc = sum(agree(outs_by_suite[n], zz, n, suites[n]) * len(suites[n]) for n in ('diagnostic', 'hidden'))
        if sc > best_s:
            best, best_s = zz, sc
    return best


def h(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--out', default='results.json')
    a = ap.parse_args()
    vis = visible_examples()
    hid = hidden_suite(a.seed)
    ret = retention_suite()
    diag_all = [p for v in diagnostic_suite().values() for p in v]
    res = {'seed': a.seed, 'n_assignments': len(ASSIGNMENTS), 'n_hidden': len(hid), 'n_retention': len(ret),
           'n_diagnostic': len(diag_all), 'checks': {}, 'controls': {}}
    C = res['checks']

    # 1. Leakage: visible examples identical across all assignments
    vis_traces = {zkey(z): [run(impl_reference(z), p) for p in vis] for z in ASSIGNMENTS}
    C['visible_examples_assignment_invariant'] = len({h(v) for v in vis_traces.values()}) == 1
    # 2. Leakage: neutral and oracle-only bundles byte-identical across assignments
    for arm in ('B_oracle_only', 'N_neutral'):
        C[f'{arm}_bundle_identical_across_z'] = len({h(bundle(arm, z)) for z in ASSIGNMENTS}) == 1
    # 3. Informative bundle: differs across z only in DEVICE.md
    inf = [bundle('A_informative', z) for z in ASSIGNMENTS]
    C['A_informative_differs_only_in_DEVICE_md'] = all(
        {k: v for k, v in b.items() if k != 'DEVICE.md'} == {k: v for k, v in inf[0].items() if k != 'DEVICE.md'} for b in inf)
    C['A_informative_unique_per_z'] = len({h(b) for b in inf}) == len(ASSIGNMENTS)
    # 4. Length matching (words) of DEVICE.md between informative and neutral arms
    wl = [len(b['DEVICE.md'].split()) for b in inf]
    nl = len(bundle('N_neutral', ASSIGNMENTS[0])['DEVICE.md'].split())
    C['DEVICE_md_words_informative_min_max'] = [min(wl), max(wl)]
    C['DEVICE_md_words_neutral'] = nl
    # 5. Bundles contain no assignment identifiers in file names or text
    import re
    tokens = ['overflow', 'compare', 'shadow', 'buffered', 'immediate', 'w1c', 'rc', 'write 1', 'two cycles', 'clears']
    nb_text = json.dumps(bundle('N_neutral', ASSIGNMENTS[0])).lower()
    C['neutral_bundle_mentions_factor_tokens'] = [t for t in tokens if re.search(r'\b' + re.escape(t) + r'\b', nb_text)]
    suites = {'visible': vis, 'hidden': hid, 'retention': ret, 'diagnostic': diag_all}
    # 6. Discriminability: hidden-suite agreement of reference z with every z' (confusion matrix)
    conf = [[agree(ref_traces(z, 'hidden', hid), zz, 'hidden', hid) for zz in ASSIGNMENTS] for z in ASSIGNMENTS]
    off = [conf[i][j] for i in range(16) for j in range(16) if i != j]
    C['hidden_confusion_diag_min'] = min(conf[i][i] for i in range(16))
    C['hidden_confusion_offdiag_max'] = max(off)
    C['hidden_confusion_offdiag_mean'] = round(sum(off) / len(off), 4)
    nb = [conf[i][j] for i, z in enumerate(ASSIGNMENTS) for j, zz in enumerate(ASSIGNMENTS)
          if sum(z[k] != zz[k] for k in FACTORS) == 1]
    C['hidden_single_factor_neighbour_agreement_max'] = max(nb)
    C['hidden_single_factor_neighbour_agreement_mean'] = round(sum(nb) / len(nb), 4)
    # 7. Diagnostic isolation: each factor's probes change when that factor flips, and are
    #    unchanged when any OTHER factor flips (so they measure that factor alone).
    diag = diagnostic_suite()
    sens, iso = True, True
    iso_fail = []
    for z in ASSIGNMENTS:
        for k in FACTORS:
            tz = [run(impl_reference(z), p) for p in diag[k]]
            for k2 in FACTORS:
                zz = dict(z)
                zz[k2] = [v for v in FACTORS[k2] if v != z[k2]][0]
                tzz = [run(impl_reference(zz), p) for p in diag[k]]
                if k2 == k:
                    sens &= all(a != b for a, b in zip(tz, tzz))
                elif tz != tzz:
                    iso = False
                    iso_fail.append(f'{k}<-{k2}')
    C['diagnostic_probes_sensitive_to_own_factor_for_every_z'] = sens
    C['diagnostic_probes_isolated_from_other_factors'] = iso
    C['diagnostic_isolation_failures(factor<-flipped)'] = sorted(set(iso_fail))
    # 8. Retention suite invariant across z
    C['retention_suite_assignment_invariant'] = len({h(ref_traces(z, 'retention', ret)) for z in ASSIGNMENTS}) == 1

    # Controls, averaged over all 16 assignments
    nonconv = {k: [z for z in ASSIGNMENTS if z[k] != CONVENTIONAL[k]] for k in FACTORS}
    for name in CONTROLS:
        agg = {'visible': 0.0, 'hidden': 0.0, 'retention': 0.0, 'contrast_hidden': 0.0}
        adopt = {k: 0 for k in FACTORS}
        exact = 0
        for z in ASSIGNMENTS:
            r = as_runner(name, z, vis)
            outs = {n: outputs(r, t) for n, t in suites.items()}
            for n in ('visible', 'hidden', 'retention'):
                agg[n] += agree(outs[n], z, n, suites[n]) / 16
            others = [agree(outs['hidden'], zz, 'hidden', hid) for zz in ASSIGNMENTS if zz != z]
            agg['contrast_hidden'] += (agree(outs['hidden'], z, 'hidden', hid) - sum(others) / len(others)) / 16
            dz = decode(outs, suites)
            exact += (dz == z) / 16
            for k in FACTORS:
                if z in nonconv[k]:
                    adopt[k] += (dz[k] == z[k]) / len(nonconv[k])
        res['controls'][name] = {**{k: round(v, 4) for k, v in agg.items()},
                                 'decoded_assignment_exact': round(exact, 4),
                                 'adoption_of_nonconventional_settings': {k: round(v, 4) for k, v in adopt.items()}}
    res['determinism_hash'] = h({k: v for k, v in res.items() if k != 'determinism_hash'})
    json.dump(res, open(a.out, 'w'), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == '__main__':
    main()
