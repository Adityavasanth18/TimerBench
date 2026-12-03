"""Agent-visible specification text (single source for every arm). tb-spec-2.0.0.

SPEC.md is byte-identical in every arm and states ALL assignment-invariant behaviour.
DEVICE.md is the only file that differs in arm A (it states the assigned setting of D1-D4); in
arms R, B and N0 it is the neutral version, which names the same four aspects but documents none.
Clause IDs (S1..S11, D1..D4) are referenced by tests/test_spec_audit.py.
"""
from .core import FACTORS, SPEC_VERSION

SPEC_MD = f"""# TIMx timer block - common specification ({SPEC_VERSION})

S1. Four independent 16-bit timers, numbered 0-3. Every written value v is stored as v & 0xFFFF (test
    programs only write non-negative integers).
S2. Registers per timer i: RELOAD[i] (read/write), CTRL[i] (read/write), COUNT[i] (read-only;
    writes are ignored). One global register IF with one pending bit per timer (bit i = timer i).
S3. Each test program starts from reset: all registers, counters and internal state are 0.
S4. CTRL bits: [1:0] prescaler select (values 0, 1, 2, 3 select 1, 64, 256, 1024 cycles per count); bit 2 cascade;
    bit 6 IRQ enable; bit 7 enable. Other bits are not stored and read as 0.
S5. Time advances only through tick(n). The device keeps a cycle number c (0 after reset). Each
    single cycle first increments c and then updates timers 0, 1, 2, 3 in that order. Register
    accesses happen between cycles; an access "at cycle t" is one made after t cycles.
S6. Prescaler: on each cycle on which an enabled, non-cascaded timer is clocked, its prescaler
    accumulator increases by 1; when it reaches the selected divider it returns to 0 and the timer
    counts once. Changing the prescaler select while enabled keeps the accumulator; the timer then
    counts (and the accumulator returns to 0) on the first clocked cycle at which the accumulator is at least
    the new divider. "Enabled" always means CTRL bit 7 is set, including during the start latency (D3).
S7. Cascade (timers 1-3; bit 2 is stored on timer 0 but has no effect there): a cascaded timer
    ignores its prescaler and the start latency (D3) and counts once on every cycle on which timer
    i-1 has a period event, within that same cycle, so a chain of cascaded timers propagates within
    one cycle. A cascaded timer counts only while its own bit 7 is set; one whose predecessor is
    disabled never counts. While cascaded, its prescaler accumulator does not change, and it is kept
    when the cascade bit is later cleared. The start latency (D3) elapses one cycle per cycle while bit 7
    is set, whether or not the timer is cascaded.
S8. Enable transition: a CTRL write that changes bit 7 from 0 to 1 (a) loads COUNT (D1), (b) resets
    the prescaler accumulator to 0, and (c) starts the start latency (D3); how it interacts with
    RELOAD writes made while the timer was enabled is part of D2. A CTRL write while bit 7 is already
    set changes the other bits with none of these effects. Clearing bit 7 freezes COUNT.
S9. A period event happens when the counter completes its period (D1). If CTRL bit 6 is set at
    that moment, IF bit i is set and [c, i] is appended to the IRQ log; this happens on every such
    event, even if IF bit i is already set. Clearing bit 6 later does not clear IF. With bit 6 clear,
    period events still happen but neither IF nor the log changes.
S10. Reads of RELOAD return the reload value currently in effect (see D2).
S11. A program's observable result (trace) is the list of values returned by its reads, in order,
    followed by the complete IRQ log [[cycle, timer], ...] at the end of the program.

Device-specific aspects. Four aspects are specific to this device instance and are described in
DEVICE.md, if they are described at all:
  D1. the period definition and the COUNT value loaded on enable;
  D2. when a RELOAD write made while the timer is enabled takes effect;
  D3. the start latency between an enabling CTRL write and the first prescaler-clocked cycle;
  D4. how IF bits are cleared.
"""

DEVICE_TEXT = {
    'period': {
        'overflow': "D1. Reload on overflow: the counter counts up; a count at 0xFFFF loads COUNT from RELOAD "
                    "instead, and that load is the period event. On enable, COUNT := RELOAD.",
        'compare': "D1. Count to RELOAD: a count while COUNT equals RELOAD sets COUNT to 0 instead, and that "
                   "reset is the period event. Otherwise COUNT increments, wrapping from 0xFFFF to 0 without a "
                   "period event, so a RELOAD below COUNT is reached only after the wrap. On enable, COUNT := 0.",
    },
    'update': {
        'shadow': "D2. Buffered: a RELOAD write while the timer is enabled is held in a buffer (the latest write "
                  "wins) and committed at the next period event, where it defines the period that starts there "
                  "(it is committed first, so a reload at that event already uses it), "
                  "or at the next enable transition (before COUNT is loaded). Until committed it is not visible in "
                  "RELOAD reads, and disabling the timer keeps it. A RELOAD write while the timer is disabled takes "
                  "effect at once and discards any buffered value.",
        'immediate': "D2. Immediate: every RELOAD write takes effect at once. In addition, if the timer is enabled "
                     "and D1 is reload on overflow, the write also sets COUNT to the written value; this is not a "
                     "period event and changes nothing else (prescaler accumulator, IF, IRQ log).",
    },
    'start': {
        't+2': "D3. One-cycle latency: after an enabling write at cycle t, cycle t+1 is not clocked (the prescaler "
               "accumulator does not advance on it); prescaler clocking begins with cycle t+2. This delays the clock, "
               "not the visibility of COUNT. With prescaler 1, COUNT still shows its loaded value at cycle "
               "t+1 and first changes at cycle t+2.",
        't+1': "D3. No latency: after an enabling write at cycle t, prescaler clocking begins with cycle t+1. "
               "With prescaler 1, COUNT first changes at cycle t+1.",
    },
    'irqclr': {
        'w1c': "D4. Write-one-to-clear: writing IF clears every bit written as 1 and leaves bits written as 0. "
               "Reading IF does not change it.",
        'rc': "D4. Clear on read: reading IF returns the pending bits and clears all of them. Writes to IF are "
              "ignored.",
    },
}
_DN = {'period': 'D1', 'update': 'D2', 'start': 'D3', 'irqclr': 'D4'}


def device_md(z=None):
    head = f"# TIMx timer block - device-specific behaviour ({SPEC_VERSION})\n\n"
    if z is None:
        return head + '\n'.join(f"{_DN[k]}. Not documented for this device instance." for k in FACTORS) + '\n'
    return head + '\n'.join(DEVICE_TEXT[k][z[k]] for k in FACTORS) + '\n'
