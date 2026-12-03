# TIMx timer block - common specification (tb-spec-2.1.0)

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
