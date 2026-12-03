# DEVICE.md variants (agent-visible)

Arm A receives the D1-D4 lines for its assigned settings. Arms R, B and N0 receive the neutral text.

## Neutral (R, B, N0)
```
# TIMx timer block - device-specific behaviour (tb-spec-2.0.0)

D1. Not documented for this device instance.
D2. Not documented for this device instance.
D3. Not documented for this device instance.
D4. Not documented for this device instance.
```

## Arm A sentences, by factor setting
* **period = overflow** (documented): D1. Reload on overflow: the counter counts up; a count at 0xFFFF loads COUNT from RELOAD instead, and that load is the period event. On enable, COUNT := RELOAD.
* **period = compare** (documented): D1. Count to RELOAD: a count while COUNT equals RELOAD sets COUNT to 0 instead, and that reset is the period event. Otherwise COUNT increments, wrapping from 0xFFFF to 0 without a period event, so a RELOAD below COUNT is reached only after the wrap. On enable, COUNT := 0.
* **update = shadow** (documented): D2. Buffered: a RELOAD write while the timer is enabled is held in a buffer (the latest write wins) and committed at the next period event, where it defines the period that starts there, or at the next enable transition (before COUNT is loaded). Until committed it is not visible in RELOAD reads, and disabling the timer keeps it. A RELOAD write while the timer is disabled takes effect at once and discards any buffered value.
* **update = immediate** (context): D2. Immediate: every RELOAD write takes effect at once. In addition, if the timer is enabled and D1 is reload on overflow, the write also sets COUNT to the written value.
* **start = t+2** (documented): D3. One-cycle latency: after an enabling write at cycle t, cycle t+1 is not clocked; prescaler clocking begins with cycle t+2. With prescaler 1, COUNT still shows its loaded value at cycle t+1 and first changes at cycle t+2.
* **start = t+1** (inspired): D3. No latency: after an enabling write at cycle t, prescaler clocking begins with cycle t+1. With prescaler 1, COUNT first changes at cycle t+1.
* **irqclr = w1c** (documented): D4. Write-one-to-clear: writing IF clears every bit written as 1 and leaves bits written as 0. Reading IF does not change it.
* **irqclr = rc** (documented): D4. Clear on read: reading IF returns the pending bits and clears all of them. Writes to IF are ignored.
