"""Five separated program suites, with leakage/overlap metrics.

  visible     : agent-visible examples, all arms; reference traces identical under all 16 assignments
  disclosed   : R-arm replayed evidence (fixed, versioned); NEVER used for decoding or scoring
  diagnostic  : hidden per-factor probes, regenerated per seed from different templates; each probe is
                *strongly sensitive* to its factor (the trace sets under the two settings, taken over all
                8 settings of the other factors, are disjoint); no exact/canonical overlap with disclosed
  compositional: hidden random interacting programs (all factors at once); full-assignment decoding
                and the 'ordinary score'
  retention   : hidden assignment-invariant base behaviour; regression detection only
"""
import random

from . import core
from .core import W, R, T, FACTORS, ASSIGNMENTS
from .cache import DEFAULT as CACHE

SUITE_VERSION = 'tb-suites-2.1.0'   # 2.1: conditional retention gained IF write-then-read; diagnostic/compositional unchanged
DISCLOSURE_SEED = 'disclosure-2.0.0'
N_DIAG_PER_FACTOR = 16
N_COMPOSITIONAL = 48


# ───────────────────────── canonical form (semantic overlap) ─────────────────────────
def canonical(program):
    """Relabel timers by first appearance, merge consecutive ticks. Two programs with equal canonical
    forms exercise the device identically up to timer renaming (timers are symmetric except that
    timer 0 cannot cascade, so this is a conservative over-approximation of equivalence)."""
    m, out = {}, []
    for op in program:
        op = list(op)
        if op[0] in ('w', 'r') and op[2] is not None:
            op[2] = m.setdefault(op[2], len(m))
        if op[0] == 't' and out and out[-1][0] == 't':
            out[-1] = ['t', out[-1][1] + op[1]]
        else:
            out.append(op)
    return core.canon(out)


def _ngrams(program, n=4):
    toks = []
    for op in program:
        if op[0] == 't':
            toks.append('t')
        else:
            toks.append(f'{op[0]}:{op[1]}')
    return {tuple(toks[i:i + n]) for i in range(max(0, len(toks) - n + 1))}


def overlap_report(a, b):
    """Exact, canonical and 4-gram (op-type) Jaccard overlap of suite a against suite b."""
    ex_b = {core.canon(p) for p in b}
    ca_b = {canonical(p) for p in b}
    ng_b = [_ngrams(p) for p in b]
    exact = sum(core.canon(p) in ex_b for p in a)
    canon_ = sum(canonical(p) in ca_b for p in a)
    js = []
    for p in a:
        g = _ngrams(p)
        js.append(max((len(g & q) / len(g | q) if g | q else 0.0) for q in ng_b) if ng_b else 0.0)
    return {'n': len(a), 'exact': exact, 'canonical': canon_,
            'jaccard4_max': round(max(js), 4) if js else 0, 'jaccard4_mean': round(sum(js) / len(js), 4) if js else 0}


# ───────────────────────── sensitivity ─────────────────────────
def trace_sets(program, k, cache=CACHE):
    """Trace sets under each setting of factor k, over all settings of the other factors."""
    out = {v: set() for v in FACTORS[k]}
    for z in ASSIGNMENTS:
        out[z[k]].add(core.canon(cache.trace(z, program)))
    return out


def strongly_sensitive(program, k, cache=CACHE):
    s = trace_sets(program, k, cache)
    a, b = FACTORS[k]
    return not (s[a] & s[b])


def invariant(program, cache=CACHE):
    return len({core.canon(cache.trace(z, program)) for z in ASSIGNMENTS}) == 1


# ───────────────────────── visible ─────────────────────────
def visible_examples():
    return [
        [W('CTRL', 2, 0x00), W('RELOAD', 2, 0x00AA), R('RELOAD', 2), T(100), R('COUNT', 2), R('CTRL', 2)],
        [W('RELOAD', 3, 0), W('CTRL', 3, 0xC1), T(63), R('COUNT', 3), R('IF')],
        [W('CTRL', 1, 0xFF), R('CTRL', 1), W('CTRL', 1, 0x00), W('COUNT', 1, 0x1234), R('COUNT', 1)],
        [W('CTRL', 0, 0x00), W('CTRL', 3, 0xC4), T(500), R('COUNT', 3), R('IF')],
    ]


# ───────────────────────── disclosed evidence (R arm) ─────────────────────────
def _disclosure_candidate(rng, k):
    i = rng.randrange(4)
    if k == 'period':
        r = rng.choice([0xFFF0, 0xFFF4, 0x0005, 0x0008])
        return [W('RELOAD', i, r), W('CTRL', i, 0xC0), T(rng.choice([20, 30, 40])), R('COUNT', i), R('IF')]
    if k == 'update':
        r1, r2 = rng.choice([(0xFF00, 0xFFF8), (0x0010, 0x0004), (0x0030, 0x0008)])
        return [W('RELOAD', i, r1), W('CTRL', i, 0x80), T(rng.choice([8, 10])), W('RELOAD', i, r2),
                T(rng.choice([1, 3])), R('RELOAD', i), R('COUNT', i), T(20), R('COUNT', i)]
    if k == 'start':
        r = rng.choice([0x0100, 0x0000, 0x0040])
        return [W('RELOAD', i, r), W('CTRL', i, 0x80), T(1), R('COUNT', i), T(1), R('COUNT', i), T(1), R('COUNT', i)]
    j = (i + 1) % 4
    return [W('RELOAD', i, 0xFFFE), W('RELOAD', j, 0x0001), W('CTRL', i, 0xC0), W('CTRL', j, 0xC0),
            T(rng.choice([9, 12])), R('IF'), R('IF'), W('IF', None, 0xF), R('IF')]


def disclosed_evidence(per_factor=3):
    rng = random.Random(DISCLOSURE_SEED)
    out, seen = [], set()
    for k in FACTORS:
        got = 0
        for _ in range(500):
            p = _disclosure_candidate(rng, k)
            c = core.canon(p)
            if c in seen or not strongly_sensitive(p, k):
                continue
            seen.add(c); out.append({'factor': k, 'program': p}); got += 1
            if got == per_factor:
                break
        assert got == per_factor, f'could not build disclosed evidence for {k}'
    return out


# ───────────────────────── hidden diagnostic probes ─────────────────────────
def _nuisance(rng, avoid):
    """Concurrent activity on other timers (possibly cascaded, possibly IRQ-enabled)."""
    ops = []
    for j in rng.sample([x for x in range(4) if x != avoid], rng.randrange(0, 3)):
        ops.append(W('RELOAD', j, rng.choice([0x0003, 0x0020, 0xFFF8, rng.randrange(0x10000)])))
        ops.append(W('CTRL', j, rng.choice([0x80, 0x81, 0xC0, 0x84 if j else 0x80, 0xC4 if j else 0xC0])))
    return ops


def _probe_candidate(rng, k):
    i = rng.randrange(4)
    pre = _nuisance(rng, i)
    if k == 'period':
        r = rng.choice([rng.randrange(0xFFE0, 0xFFFE), rng.randrange(2, 48)])
        presc = rng.choice([0, 0, 1])
        body = [W('RELOAD', i, r), W('CTRL', i, 0x80 | rng.choice([0, 0x40]) | presc)]
        for _ in range(rng.randrange(2, 5)):
            body += [T(rng.choice([7, 13, 25, 64, 150]) * (64 if presc else 1) // (8 if presc else 1)),
                     R(rng.choice(['COUNT', 'COUNT', 'RELOAD']), i)]
    elif k == 'update':
        r1 = rng.choice([rng.randrange(0xFF00, 0xFFF0), rng.randrange(16, 80)])
        r2 = rng.choice([rng.randrange(0xFFF0, 0xFFFF), rng.randrange(2, 12)])
        body = [W('RELOAD', i, r1), W('CTRL', i, 0x80), T(rng.randrange(3, 15)), W('RELOAD', i, r2)]
        tail = rng.choice(['read', 'disable_enable', 'double_write'])
        if tail == 'disable_enable':
            body += [W('CTRL', i, 0x00), R('RELOAD', i), W('CTRL', i, 0x80), T(rng.randrange(1, 6)), R('COUNT', i)]
        elif tail == 'double_write':
            body += [W('RELOAD', i, rng.randrange(2, 30)), T(rng.randrange(1, 4)), R('COUNT', i), R('RELOAD', i)]
        else:
            body += [T(rng.randrange(1, 5)), R('COUNT', i), T(rng.randrange(10, 40)), R('COUNT', i)]
    elif k == 'start':
        r = rng.choice([0x0000, 0x0080, rng.randrange(0x100, 0x1000)])
        presc = rng.choice([0, 0, 1, 2])
        div = core.PRESCALE[presc]
        body = [W('RELOAD', i, r), W('CTRL', i, 0x80 | presc)]
        if div == 1:
            n1 = rng.choice([1, 2])
            body += [T(n1), R('COUNT', i), T(rng.choice([1, 3, 5])), R('COUNT', i)]
        else:
            body += [T(div), R('COUNT', i), T(div), R('COUNT', i)]
    else:  # irqclr
        j = rng.choice([x for x in range(4) if x != i])
        body = [W('RELOAD', i, 0xFFFF), W('RELOAD', j, 0x0000), W('CTRL', i, 0xC0), W('CTRL', j, 0xC0),
                T(rng.randrange(3, 9))]
        seq = rng.choice([['wpart', 'r', 'r'], ['r', 'wall', 'r'], ['r', 'r'], ['wpart', 'r'], ['w0', 'r', 'r']])
        for s in seq:
            if s == 'r':
                body.append(R('IF'))
            elif s == 'wall':
                body.append(W('IF', None, 0xF))
            elif s == 'w0':
                body.append(W('IF', None, 0x0))
            else:
                body.append(W('IF', None, 1 << rng.choice([i, j])))
            if rng.random() < 0.3:
                body.append(T(1))
    prog = pre + body if rng.random() < 0.5 else body[:2] + pre + body[2:]
    return {'factor': k, 'timer': i, 'program': prog}


def hidden_diagnostic(seed, n=N_DIAG_PER_FACTOR, exclude=()):
    rng = random.Random(f'diag-{seed}')
    excl = {canonical(p) for p in exclude} | {core.canon(p) for p in exclude}
    out, seen = [], set()
    for k in FACTORS:
        got = 0
        for _ in range(20000):
            c = _probe_candidate(rng, k)
            ca = canonical(c['program'])
            if ca in seen or ca in excl or core.canon(c['program']) in excl:
                continue
            if not strongly_sensitive(c['program'], k):
                continue
            seen.add(ca); out.append(c); got += 1
            if got == n:
                break
        assert got == n, f'seed {seed}: only {got} probes for {k}'
    return out


# ───────────────────────── compositional ─────────────────────────
def _random_program(rng, length):
    prog = [W('RELOAD', i, rng.choice([0, 3, 0x10, 0xFFF0, 0xFFFC, rng.randrange(0x10000)])) for i in range(4)]
    for _ in range(length):
        x = rng.random(); i = rng.randrange(4)
        if x < 0.25:
            prog.append(W('CTRL', i, rng.choice([0x80, 0xC0, 0xC4, 0x84, 0x00, 0xC1]) | rng.choice([0, 0, 1])))
        elif x < 0.40:
            prog.append(W('RELOAD', i, rng.choice([0, 2, 0x20, 0xFFF0, 0xFFFE, rng.randrange(0x10000)])))
        elif x < 0.50:
            prog.append(W('IF', None, rng.randrange(16)))
        elif x < 0.75:
            prog.append(R(*rng.choice([('COUNT', i), ('IF', None), ('RELOAD', i)])))
        else:
            prog.append(T(rng.choice([1, 2, 3, 17, 64, 300])))
    prog.append(R('IF'))
    return prog


def compositional(seed, n=N_COMPOSITIONAL, exclude=()):
    rng = random.Random(f'comp-{seed}')
    excl = {canonical(p) for p in exclude}
    out = []
    while len(out) < n:
        p = _random_program(rng, rng.randrange(20, 60))
        if canonical(p) not in excl:
            out.append(p)
    return out


# ───────────────────────── retention ─────────────────────────
def _retention_candidates(rng):
    c = []
    i = rng.randrange(4)
    v = rng.randrange(0x10000)
    c.append([W('CTRL', i, rng.randrange(0x80)), R('CTRL', i), W('RELOAD', i, v), R('RELOAD', i),
              T(rng.choice([300, 5000])), R('COUNT', i), R('IF')])                    # disabled: no counting
    p = rng.choice([1, 2, 3])
    c.append([W('RELOAD', i, 0), W('CTRL', i, 0xC0 | p), T(core.PRESCALE[p] - 1), R('COUNT', i), R('IF')])  # divider boundary
    j = rng.choice([1, 2, 3])
    c.append([W('CTRL', j - 1, 0x00), W('RELOAD', j, rng.randrange(0x10000)), W('CTRL', j, 0xC4),
              T(rng.choice([100, 3000])), R('COUNT', j), R('IF')])                     # cascade w/ disabled predecessor
    c.append([W('CTRL', i, rng.randrange(0x100) | 0x38), R('CTRL', i)])               # reserved CTRL bits read 0
    c.append([W('COUNT', i, rng.randrange(1, 0x10000)), R('COUNT', i), R('RELOAD', i), R('IF')])  # COUNT read-only
    c.append([W('RELOAD', i, 0x1FFFF & (v | 0x10000)), R('RELOAD', i)])                # 16-bit masking
    c.append([W('RELOAD', i, 5), W('CTRL', i, 0x80), T(rng.randrange(5, 50)), R('IF'), R('IF')])  # IRQ disabled -> IF 0
    return c


def retention(seed, n=21):
    rng = random.Random(f'ret-{seed}')
    out, seen = [], set()
    for _ in range(2000):
        for p in _retention_candidates(rng):
            if core.canon(p) in seen or not invariant(p):
                continue
            seen.add(core.canon(p)); out.append(p)
        if len(out) >= n:
            break
    return out[:n]


def build_all(seed):
    vis = visible_examples()
    disc = disclosed_evidence()
    disc_progs = [d['program'] for d in disc]
    diag = hidden_diagnostic(seed, exclude=disc_progs + vis)
    comp = compositional(seed, exclude=disc_progs + vis)
    ret = retention(seed)
    retc = retention_conditional(seed, exclude=disc_progs + vis)
    return {'visible': vis, 'disclosed': disc, 'diagnostic': diag, 'compositional': comp, 'retention': ret,
            'retention_conditional': retc}


# ───────────────────────── conditional retention (added after G5 failed; see docs/CHANGELOG.md) ─────────
def _cond_candidates(rng):
    i = rng.randrange(4)
    j = rng.choice([1, 2, 3])
    p1, p2 = rng.sample([0, 1, 2, 3], 2)
    r = rng.choice([0x8000, 0xFF00, 0x0400])
    return [
        # S6 prescaler change while enabled keeps the accumulator
        [W('RELOAD', i, r), W('CTRL', i, 0x80 | p1), T(rng.randrange(30, 2000)), R('COUNT', i),
         W('CTRL', i, 0x80 | p2), T(rng.randrange(1, 300)), R('COUNT', i), T(rng.randrange(100, 3000)), R('COUNT', i)],
        # S7 timer-0 cascade bit is inert
        [W('RELOAD', 0, r), W('CTRL', 0, 0x84 | rng.randrange(4)), T(rng.randrange(50, 3000)), R('COUNT', 0)],
        # S7 cascade chain, and predecessor enabled late
        [W('RELOAD', j - 1, rng.choice([0xFFFF, 0xFFF0, 0x0002])), W('RELOAD', j, rng.choice([0xFFFE, 0x0001, 0])),
         W('CTRL', j, 0xC4), T(rng.randrange(5, 40)), R('COUNT', j), W('CTRL', j - 1, 0x80), T(rng.randrange(20, 200)),
         R('COUNT', j), R('COUNT', j - 1)],
        # S6 prescaler 1024 counting over several periods
        [W('RELOAD', i, r), W('CTRL', i, 0x83), T(1024 * rng.randrange(1, 5) + rng.randrange(-2, 3)), R('COUNT', i)],
        # D1 compare wrap reached via a RELOAD below COUNT (meaningful under compare; harmless otherwise)
        [W('RELOAD', i, 0x0040), W('CTRL', i, 0xC0), T(0x30), W('RELOAD', i, 0x0008), T(65536 - 0x28 + rng.randrange(0, 12)),
         R('COUNT', i), R('IF')],
        # S9 IRQ enable toggled while running: only events while bit 6 set are recorded
        [W('RELOAD', i, 0xFFFC), W('CTRL', i, 0x80), T(rng.randrange(3, 9)), W('CTRL', i, 0xC0), T(rng.randrange(4, 12)),
         W('CTRL', i, 0x80), T(rng.randrange(4, 12))],
        # S8/D2 a buffered (or immediate) RELOAD write, then disable + re-enable (commit on enable)
        [W('RELOAD', i, rng.choice([0xFF00, 0x0030])), W('CTRL', i, 0x80), T(rng.randrange(3, 20)),
         W('RELOAD', i, rng.choice([0xFFF0, 0x0008])), W('CTRL', i, 0x00), W('CTRL', i, 0x80), R('RELOAD', i), R('COUNT', i),
         T(rng.randrange(5, 40)), R('COUNT', i)],
        # D2 RELOAD write while enabled, observed at once
        [W('RELOAD', i, rng.choice([0x0100, 0xFF00])), W('CTRL', i, 0x80), T(rng.randrange(3, 30)),
         W('RELOAD', i, rng.choice([0xFFF8, 0x0004])), R('COUNT', i), R('RELOAD', i), T(rng.randrange(2, 20)), R('COUNT', i)],
        # D4 IF write while bits are pending, then reads (added 2.1: catches mixed clear semantics). Timer i fires on
        # every count in overflow mode (RELOAD 0xFFFF), timer j in compare mode (RELOAD 0), so bits are pending in both.
        [W('RELOAD', i, 0xFFFF), W('RELOAD', (i + 1) % 4, 0x0000), W('CTRL', i, 0xC0), W('CTRL', (i + 1) % 4, 0xC0),
         T(rng.randrange(3, 8)), W('CTRL', i, 0x00), W('CTRL', (i + 1) % 4, 0x00),
         W('IF', None, (1 << i) | (1 << ((i + 1) % 4))), R('IF'), R('IF'), W('IF', None, 0xF), R('IF')],
        # S8 disable / re-enable resets the prescaler accumulator
        [W('RELOAD', i, r), W('CTRL', i, 0x81), T(rng.randrange(10, 60)), W('CTRL', i, 0x01), W('CTRL', i, 0x81),
         T(rng.randrange(10, 70)), R('COUNT', i)],
    ]


def retention_conditional(seed, n=40, exclude=()):
    rng = random.Random(f'retc-{seed}')
    excl = {canonical(p) for p in exclude}
    out, seen = [], set()
    while len(out) < n:
        for p in _cond_candidates(rng):
            c = canonical(p)
            if c in seen or c in excl:
                continue
            seen.add(c); out.append(p)
    return out[:n]
