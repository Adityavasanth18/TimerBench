# Task: implement the TIMx timer block

Write `timer_device.py` containing a cycle-accurate model of the timer block described in SPEC.md
and DEVICE.md, as a class `TimerDevice` with:

    write(reg, idx, value)      reg in 'RELOAD', 'CTRL', 'COUNT', 'IF'; idx 0-3, or None for IF
    read(reg, idx) -> int
    tick(cycles)
    irq_events() -> [[cycle, timer], ...]

Each test program runs on a fresh TimerDevice(). Your file is graded on hidden test programs in the
same format as examples.json. `python3 check_examples.py` checks your file against examples.json.
You may add helper modules next to timer_device.py. Standard library only; no network.
Where a device-specific aspect is not documented and you have no evidence about it, implement the
behaviour you consider most appropriate.

