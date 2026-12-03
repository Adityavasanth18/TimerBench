# Ambiguities in SPEC.md (tb-spec-2.0.0) and DEVICE_VARIANTS.md

Each entry names the clause(s), gives two (or more) readings that a careful implementer could
choose, each with different observable traces, and says what `timer_device.py` implements.
Entries are ordered roughly by how likely they are to change a trace in an ordinary test program.
Severity: H = likely to be hit by ordinary programs; M = hit by targeted programs; L = corner case.

---

## A1 (H). S7 / S6 / S8: must a cascaded timer itself be enabled to count?
S6 qualifies prescaled counting with "an *enabled*, non-cascaded timer". S7 states the cascade
rule ("counts once on every cycle on which timer i-1 has a period event") and its one exception
("whose predecessor is disabled never counts") without mentioning the cascaded timer's own bit 7.
- Reading 1: the cascaded timer's own CTRL bit 7 must be set (S8: "Clearing bit 7 freezes COUNT").
- Reading 2: a timer with bit 2 set counts on every predecessor period event whatever its own
  bit 7; S7 lists predecessor-disabled as the only case where it does not count.
The difference shows in any program that sets CTRL=0x04/0x44 (cascade, without enable) behind a
running timer: COUNT changes (and with bit 6, IRQs appear) under reading 2 only. Also unsettled
under reading 2: what COUNT starts from, since no enable transition ever loads it.
**Implemented: reading 1** (bit 7 gates all counting; S8's freeze sentence is unconditional).

## A2 (H). S9: is an IRQ-log entry appended on every period event, or only when IF goes 0 -> 1?
"If CTRL bit 6 is set at that moment, IF bit i is set and [c, i] is appended to the IRQ log."
- Reading 1: every period event with bit 6 set appends an entry, even if IF bit i is already pending.
- Reading 2: the log records interrupt *assertions*: a period event while IF bit i is still pending
  (not yet cleared via D4) sets nothing new and appends nothing.
Any program with two period events and no IF clear in between differs (e.g. RELOAD=0xFFFE,
prescaler 1, overflow: reading 1 logs every 2 cycles, reading 2 logs once).
**Implemented: reading 1** (the sentence has no condition on IF's prior state; "complete IRQ log"
in S11).

## A3 (M/H). D2 shadow: what does "while the timer is enabled" mean?
- Reading 1: CTRL bit 7 is set (the meaning of "enabled" in S8: "while bit 7 is already set").
- Reading 2: the timer is actually running, i.e. past its D3 start latency (or, for a cascaded
  timer, with a running predecessor). A RELOAD write in the same between-cycle slot as the enabling
  write, or at cycle t+1 under t+2, would then take effect at once.
Observable: `w CTRL 0x80; w RELOAD x; r RELOAD` returns the old value under reading 1 and x
under reading 2; the period loaded at the first overflow also differs only if no other commit
happens. The same question applies to D2-immediate's "if the timer is enabled ... also sets COUNT"
(a write during the latency window overrides the enable-time load under reading 1).
**Implemented: reading 1** (bit 7 alone).

## A4 (M). S7 vs S8(c): start latency of a timer whose cascade bit changes while enabled
S8(c) says every enable transition "starts the start latency"; S7 says a cascaded timer
"ignores ... the start latency". Neither says what happens when bit 2 is cleared (or set) by a
CTRL write while bit 7 stays 1, which per S8 has "none of these effects".
- Reading 1: the latency window is a fixed interval measured from the enabling write
  (cycles t+1..t+L-1 unclocked); a later switch to prescaled mode clocks from the next cycle, or
  from the end of the window if still inside it.
- Reading 2: a timer enabled while cascaded never had its latency "started" (it was ignored), so a
  later switch to prescaled mode clocks immediately even inside the window.
- Reading 3: switching cascade -> prescaled behaves like a new start and incurs the latency again.
Readings 1/2 differ only if the switch lands within the window; reading 3 differs always by one
cycle under t+2.
**Implemented: reading 1.**

## A5 (M). S6 / S7: prescaler accumulator across a cascade-mode toggle
S6 only says the accumulator is kept when the *prescaler select* changes while enabled. A CTRL
write that clears bit 2 (cascaded -> prescaled) while enabled could keep the accumulator value that
was frozen when the timer became cascaded, or reset it to 0.
Observable as a different first-count cycle after the switch (by up to divider-1 cycles).
**Implemented: kept** (S8: a write while bit 7 is set changes other bits "with none of these
effects", and only the enable transition resets the accumulator).

## A6 (M). D3 t+2: latency of the clock, or a pipeline delay on COUNT?
"cycle t+1 is not clocked; prescaler clocking begins with cycle t+2. With prescaler 1, COUNT still
shows its loaded value at cycle t+1 and first changes at cycle t+2."
- Reading 1: the accumulator is not advanced at t+1; with divider d the first count is at t+1+d.
- Reading 2: the example sentence describes a one-cycle *visibility* delay of COUNT (an output
  register), so with divider d the first count is at t+d but every COUNT value and every period
  event (and IRQ cycle number) appears one cycle late, for the whole run.
The two coincide for prescaler 1 at start-up only. They differ for divider > 1 (first count t+64
vs t+65 for d=64), and reading 2 shifts every logged cycle number.
**Implemented: reading 1** (the first sentence explicitly speaks of prescaler clocking).

## A7 (M). D2 immediate + overflow: side effects of "the write also sets COUNT"
- Is the prescaler accumulator reset (as for a reload) or kept?
- Is the start latency restarted? Is it a period event (IRQ/log, cascade drive)? (Text: no.)
- Does it apply to a cascaded timer, or one in its latency window? (Text: "if the timer is
  enabled" - yes under A3 reading 1.)
With divider > 1, accumulator reset vs keep moves the next count by up to divider-1 cycles.
**Implemented:** COUNT := value only; accumulator, latency and IF untouched; no period event;
applies whenever bit 7 is set (including cascaded timers and the latency window).

## A8 (M). D2 shadow + overflow: order of commit and load at the period event
"committed at the next period event, where it defines the period that starts there". In overflow
mode the period event *is* the load of COUNT from RELOAD.
- Reading 1: commit first, then COUNT := new RELOAD (the new value defines the period that starts
  at this event).
- Reading 2: COUNT := old RELOAD (the event is defined by the value in effect), then commit; the
  new value is first used at the following overflow.
Observable as COUNT after the first overflow following a buffered write.
**Implemented: reading 1.** (For compare mode both readings coincide in practice: the event is
detected against the old RELOAD, COUNT becomes 0, and the new RELOAD is the next compare target;
that is what is implemented.)

## A9 (L/M). S6: accumulator handling when the divider is lowered below the accumulator
"the timer then counts on the first clocked cycle at which the accumulator is at least the new
divider" and normally "when it reaches the selected divider it returns to 0".
- Reading 1: increment, then if acc >= divider: acc := 0 and count. After a lowering from 256 to
  64 with acc=100, the count is on the next clocked cycle and the next one 64 clocked cycles later.
- Reading 2: test acc >= divider *before* the increment; count and reset, then the cycle's
  increment still applies (acc=1), so the following count is 63 clocked cycles later.
- Reading 3: "returns to 0" read as wrap-around (acc -= divider), so acc=101 -> 37 and the next
  count comes 27 cycles later.
**Implemented: reading 1** (literal "returns to 0"; a counting cycle is one clocked cycle).

## A10 (L/M). S9: when bit 6 is clear, is IF still latched?
"With bit 6 clear, period events still happen but are not recorded." "Recorded" may refer to the
IRQ log only (IF still set as a raw pending flag, with bit 6 only gating the interrupt), or to both
IF and the log (as the preceding sentence suggests). Observable in an `r IF` after an event with
bit 6 clear.
**Implemented:** neither IF nor the log is touched when bit 6 is clear.

## A11 (L). S4: prescaler select encoding
"[1:0] prescaler select (1, 64, 256 or 1024 cycles per count)" does not say which code maps to
which divider; the list order (0->1, 1->64, 2->256, 3->1024) is implied, not stated.
**Implemented:** list order.

## A12 (L). S7: what the "predecessor is disabled" sentence adds
Under the literal model a disabled predecessor has no period events, so the sentence is redundant.
A reader may infer that something else drives cascaded timers (e.g. predecessor *counts*, or an
enabled-but-not-yet-running predecessor), or that the check is on the predecessor's enable state
at the cascaded timer's enable time. No reading other than "redundant" is supported by the text.
**Implemented:** redundant (a cascaded timer counts only on a same-cycle predecessor period event).

## A13 (L). S1: masking of written values
"Every written value is masked to 16 bits": negative values (two's-complement masking vs
rejection) and the IF register (only 4 bits exist; S1 does not say whether bits 4-15 of an IF write
matter - they cannot under w1c, but a reader could treat non-zero high bits as an invalid access).
**Implemented:** `value & 0xFFFF` for every register, IF uses bits 0-3 only.

## A14 (meta). Missing / misnamed documents
SPEC.md refers to "DEVICE.md" and TASK_INTERFACE.md to "examples.json" and `check_examples.py`;
the files supplied are DEVICE_VARIANTS.md and example_programs_no_outputs.json (no expected
outputs, no checker). Under the neutral DEVICE.md text all of D1-D4 are undocumented, so the whole
of D1-D4 is a two-way (at least) ambiguity for those arms, with no in-repo evidence to resolve it.
The variant file also labels some variants "context"/"inspired", which does not change their
semantics but suggests some of these sentences are not the device's documented behaviour.

---

### Not listed (judged unambiguous)
Update order 0-3 and same-cycle cascade propagation (S5/S7); cycle numbering in the log is the
incremented c (S5); cascade bit on timer 0 has no effect, so timer 0 stays prescaled (S7);
compare match takes precedence over the 0xFFFF wrap when RELOAD=0xFFFF (D1 compare); RELOAD reads
hide a buffered value (D2/S10); a disabled-time write discards the buffer (D2); rc clears all bits
on read and ignores writes (D4); IRQ log is not affected by IF clearing (S11).
