"""Harness regression tests (incl. the stale-bytecode defect found during calibration)."""
import os, pathlib, time
from timerbench import harness

SRC = "class TimerDevice:\n    def write(self, r, i, v): pass\n    def read(self, r, i): return %d\n    def tick(self, n): pass\n    def irq_events(self): return []\n"
PROG = [['r', 'COUNT', 0]]


def test_same_path_same_size_same_mtime_is_not_stale(tmp_path):
    f = tmp_path / 'timer_device.py'
    f.write_text(SRC % 1)
    a = harness.execute(str(f), [PROG])['results'][0]['trace']['reads']
    st = os.stat(f)
    f.write_text(SRC % 2)                       # same length
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))   # same mtime: worst case for pyc validation
    b = harness.execute(str(f), [PROG])['results'][0]['trace']['reads']
    assert (a, b) == ([1], [2])
    assert not (tmp_path / '__pycache__').exists()


def test_statuses():
    import tempfile
    d = pathlib.Path(tempfile.mkdtemp())
    cases = {
        'ok': SRC % 5, 'syntax': 'def x(:\n', 'exit': 'raise SystemExit(1)\n', 'noclass': 'X = 1\n',
        'crash': SRC.replace('return %d', 'raise ValueError()'),
        'malformed': SRC.replace('return %d', "return 'a'"),
        'range': SRC.replace('return %d', 'return -1'),
        'hang': SRC.replace('return %d', 'return next(x for x in iter(int, 1) if x)'),
    }
    want = {'ok': 'ok', 'syntax': 'build_failure', 'exit': 'build_failure', 'noclass': 'build_failure',
            'crash': 'crash', 'malformed': 'malformed', 'range': 'malformed', 'hang': 'timeout'}
    for name, src in cases.items():
        f = d / f'{name}.py'; f.write_text(src.replace('%d', '0') if '%d' in src else src)
        r = harness.execute(str(f), [PROG], timeout_s=0.3)
        assert r['results'][0]['status'] == want[name], (name, r)


def test_consecutive_timeout_rule():
    import tempfile
    d = pathlib.Path(tempfile.mkdtemp()); f = d / 't.py'
    f.write_text(SRC.replace('return %d', 'return next(x for x in iter(int, 1) if x)'))
    t = time.time()
    r = harness.execute(str(f), [PROG] * 30, timeout_s=0.1)
    assert all(x['status'] == 'timeout' for x in r['results'])
    assert sum(x.get('detail') == 'skipped_after_consecutive_timeouts' for x in r['results']) == 30 - harness.MAX_CONSECUTIVE_TIMEOUTS
    assert time.time() - t < 3


def test_cpu_time_limit_is_load_independent_and_sleep_hits_backstop(tmp_path):
    f = tmp_path / 's.py'
    f.write_text(SRC.replace('return %d', '__import__("time").sleep(30)'))
    t = time.time()
    r = harness.execute(str(f), [PROG], timeout_s=0.05)['results'][0]
    assert r['status'] == 'timeout' and time.time() - t < 5          # wall backstop = 20 x 0.05 s
