"""Hand-computed self-checks for timer_device.py (independent author)."""
import itertools
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from timer_device import run_program, CONFIG  # noqa: E402

DEF = dict(CONFIG)


def cfg(**kw):
    d = dict(DEF)
    d.update(kw)
    return d


fails = 0


def check(name, program, config, expected):
    global fails
    got = run_program(program, config)
    slow = run_program(program, config, fast=False)
    ok = got == expected and slow == expected
    if not ok:
        fails += 1
    print('%-4s %-40s %s' % ('ok' if ok else 'FAIL', name,
                             '' if ok else 'got %r slow %r want %r' % (got, slow, expected)))


ex = json.load(open(os.path.join(HERE, 'example_programs_no_outputs.json')))
# Examples (hand-computed under every config where the answer does not depend on it).
for k, c in enumerate([cfg(), cfg(period='compare', update='immediate', start='t+1', irqclr='rc')]):
    check('ex1 cfg%d' % k, ex[0]['program'], c, [170, 0, 0, []])
    # ex2: div 64, 63 cycles -> at most 63 increments, no count; COUNT = loaded 0.
    check('ex2 cfg%d' % k, ex[1]['program'], c, [0, 0, []])
    check('ex3 cfg%d' % k, ex[2]['program'], c, [0xC7, 0, []])
    # ex4: timer 3 cascaded on disabled timer 2 never counts.
    check('ex4 cfg%d' % k, ex[3]['program'], c, [0, 0, []])

# P5: overflow, prescaler 1, RELOAD=0xFFFE, IRQ on, 5 cycles.
p5 = [['w', 'RELOAD', 0, 0xFFFE], ['w', 'CTRL', 0, 0xC0], ['t', 5],
      ['r', 'COUNT', 0], ['r', 'IF', None], ['r', 'IF', None]]
check('P5 overflow t+2 w1c', p5, cfg(), [0xFFFE, 1, 1, [[3, 0], [5, 0]]])
check('P5 overflow t+1 rc', p5, cfg(start='t+1', irqclr='rc'),
      [0xFFFF, 1, 0, [[2, 0], [4, 0]]])

# P6: compare t+1, timer0 RELOAD=2, timer1 cascaded with RELOAD=1 and IRQ.
p6 = [['w', 'RELOAD', 0, 2], ['w', 'RELOAD', 1, 1], ['w', 'CTRL', 1, 0xC4],
      ['w', 'CTRL', 0, 0x80], ['t', 7], ['r', 'COUNT', 0], ['r', 'COUNT', 1],
      ['r', 'IF', None], ['w', 'IF', None, 2], ['r', 'IF', None]]
check('P6 compare cascade t+1 w1c', p6, cfg(period='compare', start='t+1'),
      [1, 0, 2, 0, [[6, 1]]])

# P7: shadow vs immediate RELOAD write while enabled (overflow, t+2).
p7 = [['w', 'RELOAD', 0, 0xFFFE], ['w', 'CTRL', 0, 0x80], ['t', 1],
      ['w', 'RELOAD', 0, 0xFFF0], ['r', 'RELOAD', 0], ['t', 2],
      ['r', 'RELOAD', 0], ['r', 'COUNT', 0]]
check('P7 shadow', p7, cfg(), [0xFFFE, 0xFFF0, 0xFFF0, []])
check('P7 immediate', p7, cfg(update='immediate'), [0xFFF0, 0xFFF0, 0xFFF2, []])

# P8: shadow buffer survives disable, commits at re-enable; disabled write discards.
p8 = [['w', 'CTRL', 0, 0x80], ['w', 'RELOAD', 0, 5], ['w', 'CTRL', 0, 0],
      ['r', 'RELOAD', 0], ['w', 'CTRL', 0, 0x80], ['r', 'RELOAD', 0], ['r', 'COUNT', 0],
      ['w', 'RELOAD', 1, 0], ['w', 'CTRL', 1, 0x80], ['w', 'RELOAD', 1, 7],
      ['w', 'CTRL', 1, 0], ['w', 'RELOAD', 1, 9], ['w', 'CTRL', 1, 0x80],
      ['r', 'RELOAD', 1], ['r', 'COUNT', 1]]
check('P8 shadow disable/enable', p8, cfg(), [0, 5, 5, 9, 9, []])

# P9: prescaler change 256 -> 64 while enabled keeps accumulator (t+1).
p9 = [['w', 'CTRL', 0, 0x82], ['t', 100], ['w', 'CTRL', 0, 0x81], ['t', 1],
      ['r', 'COUNT', 0], ['t', 63], ['r', 'COUNT', 0], ['t', 1], ['r', 'COUNT', 0]]
check('P9 prescaler change', p9, cfg(start='t+1'), [1, 1, 2, []])
# Same under t+2: after 100 cycles acc = 99; next cycle 100 >= 64 -> count.
check('P9 prescaler change t+2', p9, cfg(), [1, 1, 2, []])

# P10: first count with prescaler 64: t+1 -> cycle 64, t+2 -> cycle 65.
p10 = [['w', 'CTRL', 0, 0x81], ['t', 64], ['r', 'COUNT', 0], ['t', 1], ['r', 'COUNT', 0]]
check('P10 latency t+1', p10, cfg(start='t+1'), [1, 1, []])
check('P10 latency t+2', p10, cfg(), [0, 1, []])

# Fast path vs plain per-cycle loop on random programs, all 16 configs.
rng = random.Random(1234)
regs = ['RELOAD', 'CTRL', 'COUNT', 'IF']
mism = 0
for combo in itertools.product(*[('overflow', 'compare'), ('shadow', 'immediate'),
                                 ('t+2', 't+1'), ('w1c', 'rc')]):
    c = dict(zip(['period', 'update', 'start', 'irqclr'], combo))
    for _ in range(150):
        prog = []
        for _ in range(rng.randint(3, 25)):
            r = rng.random()
            if r < 0.3:
                prog.append(['t', rng.choice([0, 1, 2, 3, 63, 64, 65, 255, 1000, 70000])])
            elif r < 0.75:
                reg = rng.choice(regs)
                idx = None if reg == 'IF' else rng.randrange(4)
                val = rng.choice([0, 1, 2, 0xFFFE, 0xFFFF, 0x10005, rng.randrange(1 << 16),
                                  0x80, 0xC0, 0xC4, 0x84, 0xC1, 0xC3, 0x82, 0xFF])
                prog.append(['w', reg, idx, val])
            else:
                reg = rng.choice(regs)
                prog.append(['r', reg, None if reg == 'IF' else rng.randrange(4)])
        if run_program(prog, c) != run_program(prog, c, fast=False):
            mism += 1
print('%-4s fast==slow on %d random programs' % ('ok' if mism == 0 else 'FAIL', 16 * 150))
fails += mism
print('FAILURES:', fails)
sys.exit(1 if fails else 0)
