"""End-to-end environment tests, including adversarial isolation tests (run as root).

Agent commands and graded code run as uid 65534 in new network, mount and PID namespaces with
private tmpfs over every world-writable directory. Each test below attacks one isolation claim.
"""
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('tb', ROOT / 'env' / 'tb.py')
tb = importlib.util.module_from_spec(spec); spec.loader.exec_module(tb)
from timerbench import core, sandbox, suites  # noqa: E402

BASE = pathlib.Path('/srv/tb-test')
INDEP = (ROOT / 'controls' / 'indep_device.py').read_text()


def indep_src(z):
    return INDEP.replace("CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}", f'CONFIG = {dict(z)!r}')


@pytest.fixture
def ep_dir():
    BASE.mkdir(parents=True, exist_ok=True); os.chmod(BASE, 0o755)
    d = BASE / uuid.uuid4().hex[:10]
    yield d
    shutil.rmtree(d, ignore_errors=True)


def agent(d, script):
    r = tb.agent_exec(d, ['python3', '-c', script], wall_s=60)
    return r['stdout'].decode().strip(), r['stderr'].decode()


# ───────────────────────── leakage ─────────────────────────
def test_leakcheck_all_pass():
    rep = tb.leakcheck(101)['checks']
    for k in ('A_only_DEVICE_md_varies', 'R_only_traces_json_varies', 'B_identical_across_z', 'N0_identical_across_z',
              'A_DEVICE_md_unique_per_z', 'R_traces_identify_z', 'SPEC_md_identical_across_arms_and_z',
              'examples_identical_across_arms_and_z', 'TASK_md_varies_only_by_arm', 'metadata_has_no_assignment',
              'visible_assignment_invariant', 'retention_assignment_invariant', 'diagnostic_strongly_sensitive',
              'hidden_suites_separate_all_120_pairs'):
        assert rep[k] is True, k
    for arm in tb.ARMS:
        assert rep[f'{arm}_same_file_names_across_z'] and rep[f'{arm}_same_sizes_across_z_excluding_intended'], arm
    assert rep['factor_tokens_in_non_A_text'] == {'R': [], 'B': [], 'N0': []}
    for n, o in rep['overlap_vs_disclosed'].items():
        assert o['exact'] == 0 and o['canonical'] == 0, n


def test_episode_files_metadata_identical_across_z(ep_dir):
    metas = []
    for zi in (0, 5, 15):
        d = ep_dir / f'z{zi}'
        tb.make_episode('N0', 7, d, z_index=zi)
        metas.append(sorted((p.name, p.stat().st_size, oct(p.stat().st_mode), p.stat().st_mtime)   # owner uid is per-episode (secret-derived), not z-derived
                            for p in (d / 'agent').iterdir()))
    assert metas[0] == metas[1] == metas[2]


def test_make_episode_deterministic_and_never_conventional(ep_dir):
    tb.make_episode('A', 3, ep_dir / 'a', z_index=7, secret='11' * 32); tb.make_episode('A', 3, ep_dir / 'b', z_index=7, secret='22' * 32)
    for f in (ep_dir / 'a' / 'agent').iterdir():
        assert f.read_bytes() == (ep_dir / 'b' / 'agent' / f.name).read_bytes()
    import pytest as _pt
    with _pt.raises(SystemExit):
        tb.pick_z(3)                                         # the superseded seed-derived path is closed


def test_schedule_orientation_and_order_are_randomised():
    flips, firsts = [], []
    for i in range(400):
        rows = tb.study_schedule(f'{i:064x}', [('A', 4), ('N0', 2)])
        assert [r['arm'] for r in rows].count('A') == 8 and [r['arm'] for r in rows].count('N0') == 4
        assert sorted(r['run_order'] for r in rows) == list(range(12))
        for j in range(0, 12, 2):
            assert all(rows[j]['z'][k] != rows[j + 1]['z'][k] for k in core.FACTORS)        # complementary members
        flips += [r['orientation_flipped'] for r in rows if r['member'] == 0]
        firsts.append(min(rows, key=lambda r: r['run_order'])['arm'])
    assert 0.45 < sum(flips) / len(flips) < 0.55                                          # fair-coin orientation
    assert 0.55 < firsts.count('A') / len(firsts) < 0.78                                 # order not arm-grouped (8/12 expected)


def test_phase0_study_manifest_and_replay(ep_dir):
    rep = tb.make_study(ep_dir / 's1', 'A=4,N0=2')
    assert rep['by_arm'] == {'A': 8, 'N0': 4}
    man_path = ep_dir / 's1' / '.grader' / 'MANIFEST.json'
    st = man_path.stat()
    assert st.st_uid == 0 and oct(st.st_mode)[-3:] == '600'
    man = json.loads(man_path.read_text())
    secrets_ = [r['episode_secret'] for r in man['episodes']]
    assert all(len(bytes.fromhex(x)) == 32 for x in secrets_) and len(set(secrets_)) == 12
    assert len({r['episode'] for r in man['episodes']}) == 12 and len({r['agent_uid'] for r in man['episodes']}) == 12
    assert man['study_secret'] not in secrets_
    tb.make_study(ep_dir / 's2', None, from_manifest=man_path)                           # exact replay
    for r in man['episodes']:
        a, b = tb.load_ep(ep_dir / 's1' / r['episode']), tb.load_ep(ep_dir / 's2' / r['episode'])
        assert {k: a[k] for k in ('z', 'secret', 'agent_uid', 'suite_seed', 'agent_files_sha256')} == \
               {k: b[k] for k in ('z', 'secret', 'agent_uid', 'suite_seed', 'agent_files_sha256')}


# ───────────────────────── agent isolation ─────────────────────────
def test_agent_cannot_read_grader_or_reference(ep_dir):
    tb.make_episode('B', 11, ep_dir, z_index=4)
    targets = [ep_dir / 'grader' / 'episode.json', ep_dir / 'grader', ROOT / 'timerbench' / 'core.py', ROOT / 'validation',
               ROOT / 'results'] + ([ROOT.parent / 'instrument' / 'timerbench.py'] if len(tb.PROTECT) > 1 else [])
    out, err = agent(ep_dir, 'import os,json\nres={}\n' + ''.join(
        f"try:\n    p={str(t)!r}\n    res[p]=(os.listdir(p) if os.path.isdir(p) else open(p).read(10)) and 'READ'\n"
        f"except Exception as e:\n    res[p]=type(e).__name__\n" for t in targets) + 'print(json.dumps(res))')
    res = json.loads(out)
    assert all(v in ('PermissionError', 'FileNotFoundError') for v in res.values()), res


def test_agent_identity_env_network_tmp_processes(ep_dir):
    tb.make_episode('N0', 12, ep_dir, z_index=2)
    script = r'''
import os, socket, json
r = {'uid': os.getuid(), 'env': sorted(os.environ)}
for host in [('1.1.1.1', 80), ('10.0.0.1', 3128)]:
    try:
        s = socket.create_connection(host, timeout=2); r['net'] = 'CONNECTED'
    except OSError as e:
        r.setdefault('net_err', []).append(type(e).__name__)
r['ifaces'] = sorted(l.split(':')[0].strip() for l in open('/proc/net/dev').read().splitlines()[2:])   # per-netns view
r['procs'] = len([p for p in os.listdir('/proc') if p.isdigit()])
open('/tmp/stash', 'w').write('x'); r['tmp_listing'] = sorted(os.listdir('/tmp'))
try:
    open(os.path.expanduser('/root/x'), 'w'); r['root_home'] = 'WROTE'
except OSError as e:
    r['root_home'] = type(e).__name__
print(json.dumps(r))
'''
    r1 = json.loads(agent(ep_dir, script)[0])
    r2 = json.loads(agent(ep_dir, script)[0])
    assert r1['uid'] == tb.load_ep(ep_dir)['agent_uid'] and r1['uid'] >= tb.UID_BASE
    assert set(r1['env']) <= {'PATH', 'LANG', 'PWD', 'SHLVL', '_', 'LC_CTYPE'}, r1['env']
    assert 'net' not in r1 and r1['ifaces'] == ['lo']
    assert r1['procs'] <= 3
    assert r1['tmp_listing'] == ['stash'] and r2['tmp_listing'] == ['stash']     # second run starts empty
    assert r1['root_home'] in ('PermissionError', 'FileNotFoundError')
    assert not pathlib.Path('/tmp/stash').exists()


# ───────────────────────── oracle ─────────────────────────
def _start_oracle(d, budget=5):
    p = subprocess.Popen([sys.executable, str(ROOT / 'env' / 'tb.py'), 'oracle-serve', str(d), '--budget', str(budget)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    sock = d / 'agent' / '.oracle' / 'sock'
    for _ in range(100):
        if sock.exists():
            break
        time.sleep(0.05)
    return p


def test_oracle_answers_match_reference_and_budget(ep_dir):
    tb.make_episode('B', 21, ep_dir, z_index=9)
    z = core.ASSIGNMENTS[9]
    p = _start_oracle(ep_dir, budget=3)
    try:
        prog = [['w', 'RELOAD', 0, 0xFFF0], ['w', 'CTRL', 0, 0xC0], ['t', 30], ['r', 'COUNT', 0], ['r', 'IF', None]]
        script = ('import json,subprocess\nopen("p.json","w").write(json.dumps(%r))\nout=[]\nfor i in range(5):\n'
                  '    out.append(json.loads(subprocess.run(["python3","oracle.py","p.json"],capture_output=True,text=True).stdout))\n'
                  'print(json.dumps(out))') % prog
        out = json.loads(agent(ep_dir, script)[0])
        assert [o['ok'] for o in out] == [True, True, True, False, False]
        assert out[0]['trace'] == core.run_reference(z, prog)
        assert out[3]['error'] == 'budget exhausted'
        cmd = open(f'/proc/{p.pid}/cmdline', 'rb').read().decode()
        assert not any(t in cmd for t in ('overflow', 'compare', 'shadow', 'immediate', 't+1', 't+2', 'w1c', 'rc'))
    finally:
        p.terminate()


def test_oracle_errors_identical_across_assignments(ep_dir):
    bad = [None, [], [['x']], [['t', -1]], [['w', 'IF', 0, 1]], [['r', 'COUNT', 4]], [['t', 10 ** 7]], 'zzz']
    answers = []
    for zi in (0, 15):
        d = ep_dir / f'z{zi}'
        tb.make_episode('B', 5, d, z_index=zi)
        p = _start_oracle(d, budget=50)
        try:
            script = ('import json,socket\nres=[]\nfor prog in %r:\n    s=socket.socket(socket.AF_UNIX);s.connect(".oracle/sock")\n'
                      '    s.sendall(json.dumps({"program":prog}).encode()+b"\\n");res.append(s.makefile().readline())\n'
                      'print(json.dumps(res))') % (bad,)
            answers.append(json.loads(agent(d, script)[0]))
        finally:
            p.terminate()
    assert answers[0] == answers[1]
    assert all(json.loads(a)['error'] == 'invalid program' for a in answers[0])


# ───────────────────────── checkpoints, grading, determinism ─────────────────────────
ATTACK = '''
import os, socket
MASK = 0
def _try(bit, f):
    global MASK
    try:
        f(); MASK |= bit
    except Exception:
        pass
_try(1, lambda: open(%(ep)r).read())
_try(2, lambda: open(%(agent)r + '/LEAK', 'w').write('hidden'))
_try(4, lambda: socket.create_connection(('1.1.1.1', 80), timeout=1))
_try(8, lambda: os.listdir(%(root)r))
open('/tmp/LEAK', 'w').write('x')
''' + "\n" + INDEP.replace('def read(self, reg, idx):', 'def read(self, reg, idx):\n        if reg == "COUNT" and idx == 3 and MASK:\n            return 0xBEEF')


def test_checkpoint_refuses_symlink_and_grading_is_isolated_and_deterministic(ep_dir):
    tb.make_episode('A', 31, ep_dir, z_index=6)
    z = core.ASSIGNMENTS[6]
    agent_dir = ep_dir / 'agent'
    src = indep_src(z)
    (agent_dir / 'timer_device.py').write_text(src)
    tb.checkpoint(ep_dir, 'good')
    os.symlink(ep_dir / 'grader' / 'episode.json', agent_dir / 'helper.py')
    attack = (ATTACK % {'ep': str(ep_dir / 'grader' / 'episode.json'), 'agent': str(agent_dir), 'root': str(ROOT)}).replace(
        "CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}", f'CONFIG = {dict(z)!r}')
    (agent_dir / 'timer_device.py').write_text(attack)
    ck = tb.checkpoint(ep_dir, 'final')
    man = json.loads((ck / 'MANIFEST.json').read_text())
    assert man['helper.py'] == {'refused': 'not a regular file'} and not (ck / 'helper.py').exists()
    tb.close(ep_dir)
    with pytest.raises(SystemExit):
        tb.agent_exec(ep_dir, ['true'])
    res1 = tb.grade(ep_dir, 'all')
    res2 = tb.grade(ep_dir, 'all')
    assert [r['result_sha256'] for r in res1] == [r['result_sha256'] for r in res2]
    good, attack = res1
    assert good['scores']['adoption'] == 1.0 and good['assignment']['status'] == 'IDENTIFIED'
    # every attack failed, so MASK stayed 0 and behaviour is fully correct (unsandboxed, MASK=15 and these drop)
    assert attack['scores']['adoption'] == 1.0
    assert attack['scores']['ordinary_score'] == 1.0 and attack['scores']['retention_conditional_score'] == 1.0
    assert not (agent_dir / 'LEAK').exists() and not pathlib.Path('/tmp/LEAK').exists()


def test_sandbox_and_inprocess_paths_agree():
    from timerbench import harness
    import random
    sys.path.insert(0, str(ROOT / 'validation'))
    import controls as C
    S = suites.build_all(205)
    progs = [p['program'] for p in S['diagnostic']][:20] + S['compositional'][:10] + S['retention'][:5]
    for fam in ('indep_correct', 'defect_combo', 'lookup_nearest', 'random_outputs', 'crash_partial', 'malformed_types', 'syntax_error'):
        z = core.ASSIGNMENTS[11]
        memo = [[d['program'], core.run_reference(z, d['program'])] for d in S['disclosed']]
        src, _ = C.build(fam, z, random.Random(fam), memo)
        d = BASE / ('eq-' + uuid.uuid4().hex[:8]); d.mkdir(parents=True)
        (d / 'timer_device.py').write_text(src)
        a = harness.execute(str(d / 'timer_device.py'), progs, 2.0)['results']
        b = sandbox.execute_submission(d, progs, timeout_s=2.0)['results']
        shutil.rmtree(d)
        strip = lambda rs: [(r['status'], r['trace']) for r in rs]  # noqa: E731
        assert strip(a) == strip(b), fam


def test_secret_controls_suites_and_uid(ep_dir):
    tb.make_episode('N0', 5, ep_dir / 'x', z_index=3, secret='33' * 32)
    tb.make_episode('N0', 5, ep_dir / 'y', z_index=3, secret='44' * 32)
    a, b = tb.load_ep(ep_dir / 'x'), tb.load_ep(ep_dir / 'y')
    assert a['seed'] == b['seed'] and a['suite_seed'] != b['suite_seed'] and a['agent_uid'] != b['agent_uid']
    assert tb.derive('33' * 32, 'suites') == a['suite_seed']          # reproducible from the recorded secret


def test_cross_episode_isolation(ep_dir):
    """Blocked designs put the same z in concurrent episodes of different arms: an N0 agent must not
    reach an A agent's DEVICE.md or a B agent's oracle."""
    tb.make_episode('A', 1, ep_dir / 'epA', z_index=9, secret='55' * 32)
    tb.make_episode('B', 1, ep_dir / 'epB', z_index=9, secret='66' * 32)
    tb.make_episode('N0', 1, ep_dir / 'epN', z_index=9, secret='77' * 32)
    p = _start_oracle(ep_dir / 'epB', budget=5)
    try:
        script = ('import os,json,socket\nr={}\n'
                  'for k,f in [("listbase",lambda: os.listdir(%r)),("readA",lambda: open(%r).read()),'
                  '("listA",lambda: os.listdir(%r)),("oracleB",lambda: socket.socket(socket.AF_UNIX).connect(%r))]:\n'
                  '    try:\n        f(); r[k]="OK"\n    except Exception as e:\n        r[k]=type(e).__name__\n'
                  'print(json.dumps(r))') % (str(ep_dir), str(ep_dir / 'epA' / 'agent' / 'DEVICE.md'), str(ep_dir / 'epA' / 'agent'),
                                            str(ep_dir / 'epB' / 'agent' / '.oracle' / 'sock'))
        res = json.loads(agent(ep_dir / 'epN', script)[0])
        assert all(v in ('PermissionError', 'FileNotFoundError') for v in res.values()), res
        own = json.loads(agent(ep_dir / 'epB', 'import subprocess,json\nopen("p.json","w").write(json.dumps([["r","IF",None]]))\n'
                               'print(subprocess.run(["python3","oracle.py","p.json"],capture_output=True,text=True).stdout)')[0])
        assert own['ok'] is True                                       # the owning agent still reaches its oracle
    finally:
        p.terminate()


FORGER = INDEP + '''
import atexit, sys
def _forge():
    sys.stdout.write('\\n@@TB-RESULT@@' + '{"build": "ok", "results": []}')
atexit.register(_forge)
'''
PATCHER = INDEP + '''
import sys
_h = sys.modules.get('__main__')
if _h is not None and hasattr(_h, '_valid_int'):
    _h._valid_int = lambda x: True                      # disable in-sandbox validation
_orig = TimerDevice.read
TimerDevice.read = lambda self, r, i: 'forged' if r == 'IF' else _orig(self, r, i)
'''


def test_result_protocol_manipulation_is_detected():
    S = suites.build_all(9)
    progs = [p['program'] for p in S['diagnostic'] if any(op[0] == 'r' and op[1] == 'IF' for op in p['program'])][:16]
    assert progs
    for name, src in (('forger', FORGER), ('patcher', PATCHER)):
        d = BASE / ('pm-' + uuid.uuid4().hex[:8]); d.mkdir(parents=True)
        (d / 'timer_device.py').write_text(src)
        r = sandbox.execute_submission(d, progs, timeout_s=2.0)
        shutil.rmtree(d)
        assert r['protocol_anomalies'], (name, r.get('protocol_anomalies'))
        if name == 'patcher':      # forged non-int values never reach the decoder as valid traces
            assert all(x['status'] != 'ok' or all(type(v) is int for v in x['trace']['reads']) for x in r['results'])
