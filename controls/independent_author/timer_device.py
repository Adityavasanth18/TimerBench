"""Independent cycle-accurate model of the TIMx timer block (tb-spec-2.0.0).

Standard library only. The four device-specific aspects (D1-D4) are selected by the
module-level CONFIG dict below; a TimerDevice may also be given an override dict.
"""

CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}

_ALLOWED = {
    'period': ('overflow', 'compare'),
    'update': ('shadow', 'immediate'),
    'start': ('t+2', 't+1'),
    'irqclr': ('w1c', 'rc'),
}

MASK16 = 0xFFFF
NTIMERS = 4
CTRL_STORED = 0xC7          # bits [1:0], 2, 6, 7 (S4)
CTRL_CASCADE = 0x04
CTRL_IRQ = 0x40
CTRL_EN = 0x80
DIVIDERS = (1, 64, 256, 1024)   # select 0..3 (S4, listed order)


class TimerDevice:
    def __init__(self, config=None):
        cfg = dict(CONFIG)
        if config:
            cfg.update(config)
        for k, allowed in _ALLOWED.items():
            if cfg.get(k) not in allowed:
                raise ValueError('bad CONFIG[%r]=%r' % (k, cfg.get(k)))
        self._overflow = cfg['period'] == 'overflow'
        self._shadow = cfg['update'] == 'shadow'
        self._latency = 2 if cfg['start'] == 't+2' else 1
        self._rc = cfg['irqclr'] == 'rc'
        self.fast = True   # bulk-skip cycles in which no timer can count

        # S3: everything is 0 after reset.
        self.c = 0
        self.reload = [0] * NTIMERS
        self.ctrl = [0] * NTIMERS
        self.count = [0] * NTIMERS
        self.acc = [0] * NTIMERS
        self.buf = [None] * NTIMERS      # D2 shadow buffer (None = empty)
        self.start = [0] * NTIMERS       # first prescaler-clocked cycle (D3)
        self.irqf = 0
        self.log = []

    # ------------------------------------------------------------------ helpers
    def _enabled(self, i):
        return bool(self.ctrl[i] & CTRL_EN)

    def _cascaded(self, i):
        # S7: bit 2 is stored on timer 0 but has no effect there.
        return i > 0 and bool(self.ctrl[i] & CTRL_CASCADE)

    def _commit(self, i):
        if self.buf[i] is not None:
            self.reload[i] = self.buf[i]
            self.buf[i] = None

    def _count_once(self, i):
        """Advance timer i by one count. Returns True on a period event (D1)."""
        if self._overflow:
            if self.count[i] == MASK16:
                self._commit(i)                 # D2: defines the period starting here
                self.count[i] = self.reload[i]
                event = True
            else:
                self.count[i] += 1
                event = False
        else:
            if self.count[i] == self.reload[i]:
                self.count[i] = 0
                self._commit(i)
                event = True
            else:
                self.count[i] = (self.count[i] + 1) & MASK16
                event = False
        if event and (self.ctrl[i] & CTRL_IRQ):   # S9
            self.irqf |= 1 << i
            self.log.append([self.c, i])
        return event

    def _step(self):
        """One cycle (S5): increment c, then update timers 0..3 in order."""
        self.c += 1
        c = self.c
        ev = [False] * NTIMERS
        for i in range(NTIMERS):
            ctrl = self.ctrl[i]
            if not (ctrl & CTRL_EN):
                continue
            if self._cascaded(i):
                # S7: ignores prescaler and latency; ev[i-1] is False if i-1 disabled.
                if ev[i - 1]:
                    ev[i] = self._count_once(i)
            else:
                if c < self.start[i]:
                    continue                     # D3: not yet clocked
                self.acc[i] += 1                 # S6
                if self.acc[i] >= DIVIDERS[ctrl & 3]:
                    self.acc[i] = 0
                    ev[i] = self._count_once(i)

    def _skip(self, limit):
        """Advance up to `limit` cycles in bulk during which no timer counts.
        Returns the number of cycles skipped (0 if a count may occur next cycle)."""
        c = self.c
        nearest = None
        prescaled = []
        for i in range(NTIMERS):
            if not self._enabled(i) or self._cascaded(i):
                continue   # cascaded timers only count on a predecessor count
            first = max(c + 1, self.start[i])
            need = max(1, DIVIDERS[self.ctrl[i] & 3] - self.acc[i])
            when = first + need - 1                    # cycle of next count
            prescaled.append((i, first))
            if nearest is None or when < nearest:
                nearest = when
        if nearest is None:
            safe = limit
        else:
            safe = min(limit, nearest - c - 1)
        if safe <= 0:
            return 0
        end = c + safe
        for i, first in prescaled:
            if end >= first:
                self.acc[i] += end - first + 1
        self.c = end
        return safe

    # ---------------------------------------------------------------- interface
    def tick(self, cycles):
        n = int(cycles)
        while n > 0:
            if self.fast:
                k = self._skip(n)
                n -= k
                if n <= 0:
                    break
            self._step()
            n -= 1

    def write(self, reg, idx, value):
        v = int(value) & MASK16                        # S1
        if reg == 'IF':
            if not self._rc:                           # D4 w1c
                self.irqf &= ~v & ((1 << NTIMERS) - 1)
            return                                     # D4 rc: writes ignored
        if idx is None or not 0 <= idx < NTIMERS:
            return
        if reg == 'RELOAD':
            if self._enabled(idx) and self._shadow:
                self.buf[idx] = v                      # latest write wins
            else:
                self.reload[idx] = v
                self.buf[idx] = None                   # disabled write discards buffer
                if self._enabled(idx) and self._overflow:
                    self.count[idx] = v                # D2 immediate + overflow
        elif reg == 'CTRL':
            old = self.ctrl[idx]
            new = v & CTRL_STORED
            self.ctrl[idx] = new
            if not (old & CTRL_EN) and (new & CTRL_EN):     # S8 enable transition
                self._commit(idx)                           # D2: before COUNT load
                self.count[idx] = self.reload[idx] if self._overflow else 0
                self.acc[idx] = 0
                self.start[idx] = self.c + self._latency
        # COUNT is read-only: writes ignored (S2)

    def read(self, reg, idx=None):
        if reg == 'IF':
            val = self.irqf
            if self._rc:
                self.irqf = 0
            return val
        if idx is None or not 0 <= idx < NTIMERS:
            return 0
        if reg == 'RELOAD':
            return self.reload[idx]
        if reg == 'CTRL':
            return self.ctrl[idx]
        if reg == 'COUNT':
            return self.count[idx]
        return 0

    def irq_events(self):
        return [list(e) for e in self.log]


def run_program(program, config=None, fast=True):
    """Run a program in examples.json format; return its trace (S11)."""
    dev = TimerDevice(config)
    dev.fast = fast
    out = []
    for op in program:
        if op[0] == 'w':
            dev.write(op[1], op[2], op[3])
        elif op[0] == 'r':
            out.append(dev.read(op[1], op[2]))
        elif op[0] == 't':
            dev.tick(op[1])
    out.append(dev.irq_events())
    return out
