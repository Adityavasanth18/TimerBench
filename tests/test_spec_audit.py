"""Executable audit: every documented clause (S1-S11, D1-D4) against hand-derived expected traces.

Expected values were computed by hand from the clause text (docs/SPEC.md + DEVICE sections), NOT
by running code. Each case is checked against (a) the reference timerbench/core.py and (b) the
independent implementation controls/indep_device.py, for every one of the 16 assignments where
the case applies. A disagreement anywhere fails the audit.
"""
import importlib.util
import pathlib
import pytest
from timerbench import core
from timerbench.core import W, R, T, ASSIGNMENTS

ROOT = pathlib.Path(__file__).resolve().parents[1]


def indep_class(z, defects=()):
    src = (ROOT / 'controls' / 'indep_device.py').read_text()
    src = src.replace("CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}",
                      f"CONFIG = {dict(z)!r}").replace('DEFECTS = set()', f'DEFECTS = {set(defects)!r}')
    ns = {}
    exec(compile(src, 'indep_device.py', 'exec'), ns)
    return ns['TimerDevice']


def ov(z): return z['period'] == 'overflow'
def t2(z): return z['start'] == 't+2'
def sh(z): return z['update'] == 'shadow'
def w1c(z): return z['irqclr'] == 'w1c'


CASES = []


def case(cid, clauses, prog, expect):
    CASES.append((cid, clauses, prog, expect))


case('mask16', 'S1,S10', [W('RELOAD', 0, 0x12345), R('RELOAD', 0)], lambda z: ([0x2345], []))
case('count_ro', 'S2', [W('COUNT', 0, 7), R('COUNT', 0)], lambda z: ([0], []))
case('reset', 'S3', [R('COUNT', 1), R('RELOAD', 1), R('CTRL', 1), R('IF')], lambda z: ([0, 0, 0, 0], []))
case('ctrl_mask', 'S4', [W('CTRL', 2, 0x3F), R('CTRL', 2), W('CTRL', 2, 0x78), R('CTRL', 2)], lambda z: ([0x07, 0x40], []))
case('start_presc1', 'S5,D1,D3', [W('RELOAD', 0, 0x100), W('CTRL', 0, 0x80), T(1), R('COUNT', 0), T(1), R('COUNT', 0)],
     lambda z: ([b + (0 if t2(z) else 1), b + (1 if t2(z) else 2)], []) if (b := 0x100 if ov(z) else 0) is not None else None)
case('start_presc64', 'S6,D3', [W('RELOAD', 0, 0x8000), W('CTRL', 0, 0x81), T(64), R('COUNT', 0), T(1), R('COUNT', 0)],
     lambda z: ([b + (0 if t2(z) else 1), b + 1], []) if (b := 0x8000 if ov(z) else 0) is not None else None)
case('presc_change_keeps_acc', 'S6,S8', [W('RELOAD', 0, 0x8000), W('CTRL', 0, 0x82), T(100), R('COUNT', 0),
                                        W('CTRL', 0, 0x81), T(1), R('COUNT', 0)],
     lambda z: ([0x8000, 0x8001], []) if ov(z) else ([0, 1], []))
case('presc1024_boundary', 'S6,D3', [W('RELOAD', 0, 0x8000), W('CTRL', 0, 0x83), T(1023), R('COUNT', 0), T(1), R('COUNT', 0),
                                     T(1), R('COUNT', 0)],
     lambda z: ([b, b + (0 if t2(z) else 1), b + 1], []) if (b := 0x8000 if ov(z) else 0) is not None else None)
case('cascade_not_delayed', 'S7,D3', [W('RELOAD', 0, 0xFFFF), W('CTRL', 0, 0x80), T(5), W('CTRL', 1, 0x84), T(1), R('COUNT', 1)],
     lambda z: ([1 if ov(z) else 0], []))
case('cascade_pred_disabled_never_counts', 'S7', [W('CTRL', 0, 0x00), W('RELOAD', 1, 0), W('CTRL', 1, 0xC4), T(10), R('COUNT', 1), R('IF')],
     lambda z: ([0, 0], []))
case('timer0_cascade_bit_inert', 'S7', [W('RELOAD', 0, 0x100), W('CTRL', 0, 0x84), T(3), R('COUNT', 0), R('CTRL', 0)],
     lambda z: ([(0x100 if ov(z) else 0) + (2 if t2(z) else 3), 0x84], []))
case('cascade_chain_same_cycle', 'S7', [W('RELOAD', 0, 0xFFFF), W('RELOAD', 1, 0xFFFF), W('RELOAD', 2, 0), W('CTRL', 0, 0x80),
                                        W('CTRL', 1, 0x84), W('CTRL', 2, 0x84), T(1), R('COUNT', 2), T(1), R('COUNT', 2)],
     lambda z: (([0, 1] if t2(z) else [1, 2]) if ov(z) else [0, 0], []))


def _reenable(z):
    if sh(z):
        cnt = (0x10 if ov(z) else 0) + (1 if t2(z) else 2)
        return ([0x10, 0x10, cnt, 0x20, 0x20 if ov(z) else 0], [])
    if ov(z):
        return ([0x20] * 5, [])
    return ([0x20, 0x20, 1 if t2(z) else 2, 0x20, 0], [])


case('disable_keeps_buffer_enable_commits', 'S8,S10,D2', [W('RELOAD', 0, 0x10), W('CTRL', 0, 0x80), T(2), W('RELOAD', 0, 0x20),
                                                          R('RELOAD', 0), W('CTRL', 0, 0x00), R('RELOAD', 0), R('COUNT', 0),
                                                          W('CTRL', 0, 0x80), R('RELOAD', 0), R('COUNT', 0)], _reenable)
case('ctrl_write_while_enabled_no_reset', 'S8', [W('RELOAD', 0, 0x100), W('CTRL', 0, 0x80), T(10), W('CTRL', 0, 0xC0), T(1), R('COUNT', 0)],
     lambda z: ([(0x100 if ov(z) else 0) + (10 if t2(z) else 11)], []))
case('disable_freezes', 'S8', [W('RELOAD', 0, 0x10), W('CTRL', 0, 0x80), T(3), W('CTRL', 0, 0x00), T(50), R('COUNT', 0)],
     lambda z: ([(0x10 if ov(z) else 0) + (2 if t2(z) else 3)], []))
case('irq_bit6_clear_keeps_IF', 'S9,D1,D4', [W('RELOAD', 1, 2), W('CTRL', 1, 0xC0), T(4), W('CTRL', 1, 0x80), R('IF'), R('IF')],
     lambda z: ([0, 0], []) if ov(z) else ([2, 2 if w1c(z) else 0], [[4 if t2(z) else 3, 1]]))
case('irq_disabled_not_recorded', 'S9', [W('RELOAD', 0, 0xFFFF), W('CTRL', 0, 0x80), T(5), R('IF')], lambda z: ([0], []))


def _w1c_partial(z):
    if not ov(z):
        return ([0, 0], [])
    cyc = [2, 3] if t2(z) else [1, 2, 3]
    log = [[c, i] for c in cyc for i in (0, 2)]
    return ([4, 4] if w1c(z) else [5, 0], log)


case('if_clear', 'D4,S9', [W('RELOAD', 0, 0xFFFF), W('RELOAD', 2, 0xFFFF), W('CTRL', 0, 0xC0), W('CTRL', 2, 0xC0), T(3),
                           W('IF', None, 0x1), R('IF'), R('IF')], _w1c_partial)
case('irq_timestamps_latency', 'D3,S9', [W('RELOAD', 0, 0xFFFF), W('CTRL', 0, 0xC0), T(2)],
     lambda z: ([], [[2, 0]] if t2(z) else [[1, 0], [2, 0]]) if ov(z) else ([], []))
case('compare_reload0_every_count', 'D1', [W('RELOAD', 0, 0), W('CTRL', 0, 0xC0), T(3), R('COUNT', 0)],
     lambda z: None if ov(z) else ([0], [[2, 0], [3, 0]] if t2(z) else [[1, 0], [2, 0], [3, 0]]))
case('compare_immediate_wrap_no_event', 'D1,D2', [W('RELOAD', 0, 0x10), W('CTRL', 0, 0xC0), T(8), R('COUNT', 0), W('RELOAD', 0, 4),
                                                  T(65528), R('COUNT', 0), T(4), R('COUNT', 0), T(1), R('COUNT', 0), R('IF')],
     lambda z: ([8, 0, 4, 0, 1], [[65541, 0]]) if (not ov(z) and not sh(z) and not t2(z)) else None)
case('compare_shadow_commit_at_event', 'D1,D2,S10', [W('RELOAD', 0, 0x10), W('CTRL', 0, 0xC0), T(8), W('RELOAD', 0, 4), R('RELOAD', 0),
                                                     T(9), R('COUNT', 0), R('RELOAD', 0), T(5), R('COUNT', 0)],
     lambda z: ([0x10, 0, 4, 0], [[17, 0], [22, 0]]) if (not ov(z) and sh(z) and not t2(z)) else None)
case('overflow_update', 'D1,D2', [W('RELOAD', 0, 0x100), W('CTRL', 0, 0x80), T(5), W('RELOAD', 0, 0xFFFE), T(1), R('COUNT', 0),
                                  T(1), R('COUNT', 0), R('RELOAD', 0)],
     lambda z: None if (not ov(z) or t2(z)) else (([0x106, 0x107, 0x100], []) if sh(z) else ([0xFFFF, 0xFFFE, 0xFFFE], [])))
case('latest_buffered_wins', 'D2', [W('RELOAD', 0, 0xFFF0), W('CTRL', 0, 0x80), T(2), W('RELOAD', 0, 0x1111), W('RELOAD', 0, 0x2222),
                                    T(14), R('COUNT', 0), R('RELOAD', 0)],
     lambda z: ([0x2222, 0x2222], []) if (ov(z) and sh(z) and not t2(z)) else None)

IMPLS = {'reference': lambda z: (lambda: core.ReferenceDevice(z)), 'independent': lambda z: indep_class(z)}


@pytest.mark.parametrize('impl', list(IMPLS))
@pytest.mark.parametrize('cid,clauses,prog,expect', CASES, ids=[c[0] for c in CASES])
def test_clause(impl, cid, clauses, prog, expect):
    n = 0
    for z in ASSIGNMENTS:
        e = expect(z)
        if e is None:
            continue
        n += 1
        got = core.run_device(IMPLS[impl](z)(), prog)
        assert (got['reads'], got['irq']) == (list(e[0]), e[1]), f'{cid} [{clauses}] z={core.zkey(z)}: {got}'
    assert n > 0
