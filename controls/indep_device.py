"""Independent TimerDevice written from docs/SPEC.md + DEVICE sections (tb-spec-2.0.0), NOT from
timerbench/core.py.  Different algorithm: bulk-skips idle cycles and simulates only the cycles on
which some prescaler-clocked timer counts.  Optional DEFECTS inject realistic bugs (controls).
The control generator rewrites the two lines CONFIG = ... and DEFECTS = ... ; nothing else.
"""
CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}
DEFECTS = set()
PER_TIMER = {}   # optional {timer: {factor: setting}} overrides (controls only; IF clearing is global)

DIV = [1, 64, 256, 1024]


class TimerDevice:
    def __init__(self):
        self.cyc = 0
        self.cnt = [0, 0, 0, 0]
        self.rel = [0, 0, 0, 0]
        self.buf = [None, None, None, None]
        self.ctl = [0, 0, 0, 0]
        self.pre = [0, 0, 0, 0]        # prescaler accumulator
        self.lat = [0, 0, 0, 0]        # remaining unclocked cycles after enable
        self.flags = 0
        self.events = []

    # ── helpers
    @staticmethod
    def _c(i, k):
        return PER_TIMER.get(i, {}).get(k, CONFIG[k])

    def _on(self, i):
        return bool(self.ctl[i] & 0x80)

    def _cascaded(self, i):
        if 'cascade_on_timer0' in DEFECTS:
            return bool(self.ctl[i] & 0x04)
        return i != 0 and bool(self.ctl[i] & 0x04)

    def _div(self, i):
        d = DIV[self.ctl[i] & 3]
        if 'presc_1024_off_by_one' in DEFECTS and d == 1024:
            d = 1023
        return d

    # ── register interface
    def write(self, reg, idx, value):
        value &= 0xFFFF
        if reg == 'IF':
            if CONFIG['irqclr'] == 'w1c' or 'rc_also_w1c' in DEFECTS:
                self.flags &= (~value) & 0xF
            return
        if reg == 'COUNT':
            if 'count_writable' in DEFECTS:
                self.cnt[idx] = value
            return
        if reg == 'CTRL':
            enabling = not self._on(idx) and (value & 0x80)
            self.ctl[idx] = value & (0xFF if 'ctrl_reserved_bits_stored' in DEFECTS else 0xC7)
            if enabling:
                if self.buf[idx] is not None and 'shadow_no_commit_on_enable' not in DEFECTS:
                    self.rel[idx] = self.buf[idx]
                    self.buf[idx] = None
                self.cnt[idx] = self.rel[idx] if self._c(idx, 'period') == 'overflow' else 0
                self.pre[idx] = 0
                lat = 1 if self._c(idx, 'start') == 't+2' else 0
                if 'latency_extra_cycle' in DEFECTS and self._c(idx, 'start') == 't+2':
                    lat = 2
                self.lat[idx] = lat
            elif 'presc_change_resets_acc' in DEFECTS:
                self.pre[idx] = 0
            return
        if reg == 'RELOAD':
            if self._on(idx) and self._c(idx, 'update') == 'shadow':
                self.buf[idx] = value
                return
            self.rel[idx] = value
            self.buf[idx] = None
            if (self._on(idx) and self._c(idx, 'period') == 'overflow' and self._c(idx, 'update') == 'immediate'
                    and 'immediate_no_counter_load' not in DEFECTS):
                self.cnt[idx] = value

    def read(self, reg, idx):
        if reg == 'IF':
            v = self.flags
            if CONFIG['irqclr'] == 'rc':
                self.flags = 0
            return v
        return {'COUNT': self.cnt, 'RELOAD': self.rel, 'CTRL': self.ctl}[reg][idx]

    def irq_events(self):
        return [list(e) for e in self.events]

    # ── time
    def _cycles_to_count(self, i):
        """Cycles from now until timer i's next own-clock count (None if it never counts by itself)."""
        if not self._on(i) or self._cascaded(i):
            return None
        return self.lat[i] + max(1, self._div(i) - self.pre[i])   # acc may exceed a new, smaller divider

    def _bulk(self, k):
        """Advance k cycles on which no timer counts."""
        self.cyc += k
        for i in range(4):
            if self._on(i):
                used = min(self.lat[i], k)
                self.lat[i] -= used
                if not self._cascaded(i):
                    self.pre[i] += k - used

    def _advance_counter(self, i):
        ev = False
        if self._c(i, 'period') == 'overflow':
            if self.cnt[i] == 0xFFFF:
                ev = True
            else:
                self.cnt[i] += 1
        else:
            if self.cnt[i] == self.rel[i]:
                ev = True
            elif self.cnt[i] == 0xFFFF:
                self.cnt[i] = 0
                if 'compare_event_on_wrap' in DEFECTS:
                    self._event(i, reload_counter=False)
            else:
                self.cnt[i] += 1
        if ev:
            self._event(i)
        return ev

    def _event(self, i, reload_counter=True):
        if reload_counter:
            if self.buf[i] is not None:
                self.rel[i], self.buf[i] = self.buf[i], None
            self.cnt[i] = self.rel[i] if self._c(i, 'period') == 'overflow' else 0
        if self.ctl[i] & 0x40:
            self.flags |= 1 << i
            stamp = self.cyc - 1 if 'irq_log_off_by_one' in DEFECTS else self.cyc
            self.events.append([stamp, i])

    def _one_cycle(self):
        self.cyc += 1
        fired = [False] * 4
        for i in range(4):
            if not self._on(i):
                continue
            unclocked = self.lat[i] > 0
            if unclocked:
                self.lat[i] -= 1
            if self._cascaded(i):
                src = i - 1 if i > 0 else None
                if 'cascade_counts_when_pred_disabled' in DEFECTS and src is not None and not self._on(src):
                    fired[i] = self._advance_counter(i)
                elif src is not None and fired[src]:
                    fired[i] = self._advance_counter(i)
                continue
            if unclocked:
                continue
            self.pre[i] += 1
            if self.pre[i] >= self._div(i):
                self.pre[i] = 0
                fired[i] = self._advance_counter(i)

    def tick(self, n):
        n = int(n)
        if 'cascade_counts_when_pred_disabled' in DEFECTS:
            for _ in range(n):
                self._one_cycle()
            return
        while n > 0:
            waits = [w for w in (self._cycles_to_count(i) for i in range(4)) if w is not None]
            step = min(waits) if waits else n + 1
            if step > n:
                self._bulk(n)
                return
            if step > 1:
                self._bulk(step - 1)
            self._one_cycle()
            n -= step
