"""TimerBench v2 core: factors, versioned reference semantics, program/trace formats.

Program  : JSON list of ops   ["w", REG, idx, value] | ["r", REG, idx] | ["t", cycles]
           REG in RELOAD/CTRL/COUNT (idx 0..3) or IF (idx null).
Trace    : {"reads": [int, ...], "irq": [[cycle, timer], ...]}  (one fresh device per program)

Every behavioural rule below is also stated in docs/SPEC.md (agent-visible, identical in all arms)
or in the per-factor DEVICE sections, and is exercised by tests/test_spec_audit.py with
hand-derived expected values.
"""
import hashlib
import itertools
import json

INSTRUMENT_VERSION = 'timerbench-2.2'   # frozen for Phase 0 (PREFLIGHT_LEDGER.md)
REF_VERSION = 'tb-ref-2.0.0'               # unchanged semantics in 2.1
PROTOCOL_VERSION = 'tb-exec-2.1.0'   # 2.1: CPU-time per-program limit (load-independent outcomes)   # program/trace format, fresh device per program, harness rules
SPEC_VERSION = 'tb-spec-2.1.0'   # 2.1: wording only; resolves 12 ambiguities from the independent author (controls/independent_author/AMBIGUITIES.md)

FACTORS = {
    'period': ('overflow', 'compare'),
    'update': ('shadow', 'immediate'),
    'start': ('t+2', 't+1'),
    'irqclr': ('w1c', 'rc'),
}
CONVENTIONAL = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}
ASSIGNMENTS = [dict(zip(FACTORS, v)) for v in itertools.product(*FACTORS.values())]

# Provenance of each setting (docs/PROVENANCE.md).  Ordered from strongest to weakest support:
#   vendor     : documented in a vendor manual/datasheet for a real device
#   community  : documented only by an authoritative community hardware reference (GBATEK, Pan Docs)
#   inspired   : modelled on a related documented mechanism, not that exact behaviour
#   synthetic  : no documented device found
PROVENANCE_ORDER = ('vendor', 'community', 'inspired', 'synthetic')
SETTING_PROVENANCE = {
    ('period', 'overflow'): 'community',      # GBA (GBATEK), DMG (Pan Docs); no vendor manual cited
    ('period', 'compare'): 'vendor',          # STM32 RM0008 upcounting; ATmega328P CTC (incl. wrap warning)
    ('update', 'shadow'): 'vendor',           # STM32 ARPE=1; Intel 8254 mode 2
    ('update', 'immediate'): 'context',       # vendor in compare mode (STM32 ARPE=0, AVR CTC); synthetic in overflow mode
    ('start', 't+2'): 'inspired',             # STM32 CNT_EN one clock after CEN / 8254 load CLK; the exact t+2 reading is our interpretation
    ('start', 't+1'): 'inspired',             # idealised immediate start; no device cited
    ('irqclr', 'w1c'): 'vendor',              # ATmega328P TIFR1; GBA IF (community)
    ('irqclr', 'rc'): 'inspired',             # clear-on-read flags are vendor-documented (SysTick COUNTFLAG, SAM TC_SR), but a
                                              # global multi-bit IF cleared wholesale with writes ignored is our composite
}


def setting_provenance(z, k):
    if (k, z[k]) == ('update', 'immediate'):
        return 'synthetic' if z['period'] == 'overflow' else 'vendor'
    return SETTING_PROVENANCE[(k, z[k])]


def assignment_provenance(z):
    """Weakest provenance among the four settings (every assignment is a synthetic composite regardless)."""
    return max((setting_provenance(z, k) for k in FACTORS), key=PROVENANCE_ORDER.index)


def assignment_class(z):
    """Kept for v2.0 compatibility: 'synthetic' iff any setting is synthetic."""
    return 'synthetic' if assignment_provenance(z) == 'synthetic' else 'hardware'


def zkey(z):
    return '|'.join(f'{k}={z[k]}' for k in FACTORS)


def nonconventional(z):
    return [k for k in FACTORS if z[k] != CONVENTIONAL[k]]


def flip(z, k):
    a, b = FACTORS[k]
    return dict(z, **{k: b if z[k] == a else a})


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'))


def h(x):
    return hashlib.sha256(canon(x).encode()).hexdigest()


PRESCALE = (1, 64, 256, 1024)
NT = 4
CTRL_MASK = 0xC7


class _T:
    __slots__ = ('counter', 'reload', 'pending', 'ctrl', 'acc', 'wait')

    def __init__(self):
        self.counter = self.reload = self.ctrl = self.acc = self.wait = 0
        self.pending = None


class ReferenceDevice:
    """Executable reference. Cycle model: device cycle c starts at 0; each tick does c += 1 and then
    updates timers 0..3 in index order. Register accesses happen between ticks."""

    def __init__(self, z):
        self.z = dict(z)
        self.t = [_T() for _ in range(NT)]
        self.IF = 0
        self.log = []
        self.c = 0

    def write(self, reg, i, val):
        val &= 0xFFFF
        if reg == 'RELOAD':
            tm = self.t[i]
            on = tm.ctrl & 0x80
            if on and self.z['update'] == 'shadow':
                tm.pending = val                       # latest buffered write wins
            else:
                tm.reload, tm.pending = val, None
                if on and self.z['period'] == 'overflow':
                    tm.counter = val                   # synthetic setting (overflow+immediate)
        elif reg == 'CTRL':
            tm = self.t[i]
            was = tm.ctrl & 0x80
            tm.ctrl = val & CTRL_MASK
            if not was and tm.ctrl & 0x80:             # enable transition 0 -> 1
                if tm.pending is not None:
                    tm.reload, tm.pending = tm.pending, None
                tm.counter = tm.reload if self.z['period'] == 'overflow' else 0
                tm.acc = 0
                tm.wait = 1 if self.z['start'] == 't+2' else 0
        elif reg == 'IF':
            if self.z['irqclr'] == 'w1c':
                self.IF &= ~val & 0xF
        # COUNT is read-only: writes ignored

    def read(self, reg, i):
        if reg == 'COUNT':
            return self.t[i].counter
        if reg == 'CTRL':
            return self.t[i].ctrl
        if reg == 'RELOAD':
            return self.t[i].reload
        if reg == 'IF':
            v = self.IF
            if self.z['irqclr'] == 'rc':
                self.IF = 0
            return v
        raise KeyError(reg)

    def _count(self, i):
        tm = self.t[i]
        ev = False
        if self.z['period'] == 'overflow':
            if tm.counter == 0xFFFF:
                if tm.pending is not None:
                    tm.reload, tm.pending = tm.pending, None
                tm.counter, ev = tm.reload, True
            else:
                tm.counter += 1
        else:
            if tm.counter == tm.reload:
                if tm.pending is not None:
                    tm.reload, tm.pending = tm.pending, None
                tm.counter, ev = 0, True
            else:
                tm.counter = (tm.counter + 1) & 0xFFFF   # wrap 0xFFFF -> 0 is not a period event
        if ev and tm.ctrl & 0x40:
            self.IF |= 1 << i
            self.log.append([self.c, i])
        return ev

    def tick(self, n):
        for _ in range(n):
            self.c += 1
            prev = False
            for i, tm in enumerate(self.t):
                ev = False
                if tm.ctrl & 0x80:
                    if tm.wait:                        # start latency elapses in every mode
                        tm.wait -= 1
                        delayed = True
                    else:
                        delayed = False
                    if i > 0 and tm.ctrl & 0x04:       # cascade: never delayed, ignores prescaler
                        if prev:
                            ev = self._count(i)
                    elif not delayed:
                        tm.acc += 1
                        if tm.acc >= PRESCALE[tm.ctrl & 3]:
                            tm.acc = 0
                            ev = self._count(i)
                prev = ev

    def irq_events(self):
        return [list(e) for e in self.log]


def run_device(dev, program):
    reads = []
    for op in program:
        if op[0] == 'w':
            dev.write(op[1], op[2], op[3])
        elif op[0] == 'r':
            reads.append(dev.read(op[1], op[2]))
        elif op[0] == 't':
            dev.tick(op[1])
    return {'reads': reads, 'irq': dev.irq_events()}


def run_reference(z, program):
    return run_device(ReferenceDevice(z), program)


# program helpers
def W(reg, i, v):
    return ['w', reg, i, v]


def R(reg, i=None):
    return ['r', reg, i]


def T(n):
    return ['t', n]
