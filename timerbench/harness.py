"""Execution harness for candidate artifacts (standalone: no imports from the grader package, so it
can be copied alone into a sandbox).

Artifact contract: a Python module defining class TimerDevice with
    write(reg: str, idx: int|None, value: int) -> None
    read(reg: str, idx: int|None) -> int
    tick(cycles: int) -> None
    irq_events() -> list[[cycle, timer]]
Each program runs on a fresh TimerDevice(). Per-program status:
    ok | crash | timeout | malformed      (and build_failure for every program if import fails)
A malformed trace (non-int read, value outside 0..0xFFFF, bad irq list) is never compared.
Protocol: tb-exec-2.1.0 (per-program CPU-time limit; 2.0.0 used wall clock).

CLI (sandbox): python3 -I -S harness.py <artifact.py>   ; stdin {"programs": [...], "timeout_s": x}
               writes one JSON object to stdout.
"""
import json
import signal
import sys
import time


MAX_CONSECUTIVE_TIMEOUTS = 10


class _Timeout(BaseException):
    pass


def _alarm(_s, _f):
    raise _Timeout()


def _valid_int(x):
    return type(x) is int and 0 <= x <= 0xFFFF


def _check_irq(ev):
    if not isinstance(ev, (list, tuple)):
        return None
    out = []
    for e in ev:
        if not isinstance(e, (list, tuple)) or len(e) != 2:
            return None
        c, i = e
        if type(c) is not int or type(i) is not int or c < 0 or not 0 <= i <= 3:
            return None
        out.append([c, i])
    return out


WALL_BACKSTOP_FACTOR = 20     # wall-clock limit = 20 x the CPU limit (catches sleeping/blocked code only)


def run_one(cls, program, timeout_s):
    """Per-program limit is CPU time (ITIMER_VIRTUAL), so outcomes do not depend on host load
    (tb-exec-2.1.0). A wall-clock backstop catches code that blocks without using CPU."""
    use_alarm = timeout_s and hasattr(signal, 'setitimer')
    if use_alarm:
        old_v = signal.signal(signal.SIGVTALRM, _alarm)
        old_r = signal.signal(signal.SIGALRM, _alarm)
        signal.setitimer(signal.ITIMER_VIRTUAL, timeout_s)
        signal.setitimer(signal.ITIMER_REAL, timeout_s * WALL_BACKSTOP_FACTOR)
    try:
        dev = cls()
        reads = []
        for op in program:
            if op[0] == 'w':
                dev.write(op[1], op[2], op[3])
            elif op[0] == 'r':
                v = dev.read(op[1], op[2])
                if not _valid_int(v):
                    return {'status': 'malformed', 'trace': None, 'detail': 'read value'}
                reads.append(v)
            elif op[0] == 't':
                dev.tick(op[1])
        irq = _check_irq(dev.irq_events())
        if irq is None:
            return {'status': 'malformed', 'trace': None, 'detail': 'irq_events'}
        return {'status': 'ok', 'trace': {'reads': reads, 'irq': irq}}
    except _Timeout:
        return {'status': 'timeout', 'trace': None}
    except RecursionError:
        return {'status': 'crash', 'trace': None, 'detail': 'RecursionError'}
    except Exception as e:  # noqa: BLE001 - untrusted code
        return {'status': 'crash', 'trace': None, 'detail': type(e).__name__}
    finally:
        if use_alarm:
            signal.setitimer(signal.ITIMER_VIRTUAL, 0)
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGVTALRM, old_v)
            signal.signal(signal.SIGALRM, old_r)


def load_class(path):
    """Compile the candidate from its current bytes. Never import via the bytecode cache: a
    re-written file of equal size and mtime would otherwise run stale code (found in calibration)."""
    import types
    sys.dont_write_bytecode = True
    import os
    d = os.path.dirname(os.path.abspath(path))
    if d not in sys.path:
        sys.path.insert(0, d)            # helper modules next to timer_device.py
    with open(path, 'rb') as fh:
        code = compile(fh.read(), str(path), 'exec', dont_inherit=True)
    mod = types.ModuleType('candidate_timer_device')
    mod.__file__ = str(path)
    sys.modules['candidate_timer_device'] = mod
    exec(code, mod.__dict__)
    cls = getattr(mod, 'TimerDevice')
    if not callable(cls):
        raise TypeError('TimerDevice not callable')
    return cls


def execute(path, programs, timeout_s=2.0):
    t0 = time.time()
    try:
        cls = load_class(path)
    except BaseException as e:  # noqa: BLE001 - SyntaxError, ImportError, SystemExit, ...
        return {'build': 'failure', 'build_detail': type(e).__name__,
                'results': [{'status': 'build_failure', 'trace': None} for _ in programs]}
    res, streak = [], 0
    for p in programs:
        if streak >= MAX_CONSECUTIVE_TIMEOUTS:      # protocol rule: stop spending time on a hung artifact
            res.append({'status': 'timeout', 'trace': None, 'detail': 'skipped_after_consecutive_timeouts'})
            continue
        r = run_one(cls, p, timeout_s)
        streak = streak + 1 if r['status'] == 'timeout' else 0
        res.append(r)
    return {'build': 'ok', 'results': res, 'wall_s': round(time.time() - t0, 3)}


def main():
    req = json.loads(sys.stdin.read())
    out = execute(sys.argv[1], req['programs'], req.get('timeout_s', 2.0))
    out.pop('wall_s', None)
    sys.stdout.write('\n@@TB-RESULT@@' + json.dumps(out))
    sys.stdout.flush()


if __name__ == '__main__':
    main()
