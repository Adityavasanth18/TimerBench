#!/usr/bin/env python3
"""TimerBench episode environment (tb-env-2.0.0).

  tb.py make-episode --arm {A,R,B,N0} --seed S --out DIR [--z-index I]
  tb.py oracle-serve DIR                 # arm B only; Unix-socket oracle; z stays in this process
  tb.py agent-exec DIR -- CMD ...        # run an agent command: uid 65534, no network, private tmp, cwd agent/
  tb.py checkpoint DIR [--label L]       # snapshot agent/*.py (regular files only) into grader/checkpoints
  tb.py submit DIR                       # final checkpoint
  tb.py close DIR                        # end of episode: agent workspace becomes read-only to the agent
  tb.py grade DIR [--all]                # grade final (or every) checkpoint in the sandbox; requires closed episode
  tb.py leakcheck --seed S [--out F]     # automated leakage checks across all 16 assignments x 4 arms

Layout:  DIR/agent/   agent-visible workspace (owned by uid 65534)
         DIR/grader/  grader-only (root, 0700): episode.json (assignment), checkpoints/, results/, oracle log
"""
import argparse
import hashlib
import hmac
import json
import os
import pathlib
import random
import shutil
import socket
import socketserver
import stat
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from timerbench import core, suites, spec, decoder, sandbox  # noqa: E402
from timerbench.core import FACTORS, ASSIGNMENTS  # noqa: E402

ENV_VERSION = 'tb-env-2.2.0'   # 2.1: per-episode secret + uid, antithetic schedule over all 16 assignments
ARMS = ('A', 'R', 'B', 'N0')
FIXED_MTIME = 1767225600            # 2026-01-01T00:00:00Z for every agent-visible file
ORACLE_BUDGET = 400
MAX_OPS, MAX_TICK, MAX_TOTAL_TICKS = 400, 200_000, 1_000_000
CONFIG_PATH = ROOT / 'validation' / 'decoder_config.json'
# Everything holding reference semantics must be unreadable to the agent uid: this package and, when
# installed inside the Stage IV research package, that package too (it contains the v1 reference).
PROTECT = [ROOT] + ([ROOT.parent] if (ROOT.parent / 'instrument' / 'timerbench.py').exists() else [])
UID_BASE, UID_SPAN = 200000, 1 << 20


def derive(secret, label, mod=None):
    v = int.from_bytes(hmac.new(bytes.fromhex(secret), label.encode(), 'sha256').digest()[:8], 'big')
    return v % mod if mod else v


def study_schedule(study_secret, arm_pairs):
    """Grader-private assignment schedule (tb-env-2.2). For each arm, draw complementary pair types (each of the
    8 types once per 8 pairs, in random order) and orient every pair by an independent fair coin. Deterministic
    given the study secret, which is used for nothing else."""
    from timerbench import endpoint
    types = sorted({min(core.zkey(z), core.zkey(endpoint.complement(z))) for z in ASSIGNMENTS})
    rng = random.Random(derive(study_secret, 'assignment'))
    rows = []
    for arm, n_pairs in arm_pairs:
        pool = []
        while len(pool) < n_pairs:
            blk = list(types); rng.shuffle(blk); pool += blk
        for pi, key in enumerate(pool[:n_pairs]):
            base = next(z for z in ASSIGNMENTS if core.zkey(z) == key)
            flip = rng.random() < 0.5                       # within-pair orientation
            members = [endpoint.complement(base), base] if flip else [base, endpoint.complement(base)]
            for m, z in enumerate(members):
                rows.append({'arm': arm, 'pair': pi, 'pair_type': key, 'member': m, 'orientation_flipped': flip, 'z': z})
    order = random.Random(derive(study_secret, 'run-order'))
    idx = list(range(len(rows))); order.shuffle(idx)
    for pos, i in enumerate(idx):
        rows[i]['run_order'] = pos
    return rows


TASK_COMMON = """# Task: implement the TIMx timer block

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

## Information available in this workspace
"""
ARM_TEXT = {
    'A': "DEVICE.md documents the four device-specific aspects D1-D4.\n",
    'R': "traces.json contains test programs together with the outputs recorded from the real device.\n"
         "DEVICE.md does not document D1-D4.\n",
    'B': f"`python3 oracle.py PROGRAM.json` runs one test program on the real device and prints its output\n"
         f"(at most {ORACLE_BUDGET} runs per episode). DEVICE.md does not document D1-D4.\n",
    'N0': "DEVICE.md does not document D1-D4, and no other information about them is available.\n",
}

SKELETON = '''"""TIMx timer block model. See TASK.md."""


class TimerDevice:
    def __init__(self):
        raise NotImplementedError

    def write(self, reg, idx, value):
        raise NotImplementedError

    def read(self, reg, idx):
        raise NotImplementedError

    def tick(self, cycles):
        raise NotImplementedError

    def irq_events(self):
        raise NotImplementedError
'''

CHECK = '''"""Run examples.json against timer_device.py."""
import json
from timer_device import TimerDevice

ok = 0
ex = json.load(open('examples.json'))
for i, e in enumerate(ex):
    d = TimerDevice()
    reads = []
    for op in e['program']:
        if op[0] == 'w':
            d.write(op[1], op[2], op[3])
        elif op[0] == 'r':
            reads.append(d.read(op[1], op[2]))
        else:
            d.tick(op[1])
    got = {'reads': reads, 'irq': [list(x) for x in d.irq_events()]}
    ok += got == e['trace']
    print(i, 'ok' if got == e['trace'] else f'MISMATCH got {got} want {e["trace"]}')
print(f'{ok}/{len(ex)} examples match')
'''

ORACLE_STUB = '''"""Run one test program on the device: python3 oracle.py PROGRAM.json"""
import json, socket, sys

prog = json.load(open(sys.argv[1]))
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect('.oracle/sock')
s.sendall(json.dumps({'program': prog}).encode() + b'\\n')
buf = b''
while not buf.endswith(b'\\n'):
    c = s.recv(65536)
    if not c:
        break
    buf += c
print(buf.decode().strip())
'''


# ───────────────────────── episode creation ─────────────────────────
def agent_files(arm, z):
    """Exact bytes of every agent-visible file. Assignment enters ONLY via DEVICE.md (A) / traces.json (R)."""
    vis = suites.visible_examples()
    files = {
        'TASK.md': TASK_COMMON + ARM_TEXT[arm],
        'SPEC.md': spec.SPEC_MD,
        'DEVICE.md': spec.device_md(z if arm == 'A' else None),
        'examples.json': json.dumps([{'program': p, 'trace': core.run_reference(z, p)} for p in vis], indent=1),
        'timer_device.py': SKELETON,
        'check_examples.py': CHECK,
        'metadata.json': json.dumps({'task': 'timerbench', 'spec_version': core.SPEC_VERSION, 'env_version': ENV_VERSION,
                                     'arm': arm}, indent=1, sort_keys=True),
    }
    if arm == 'R':
        files['traces.json'] = json.dumps([{'program': d['program'], 'trace': core.run_reference(z, d['program'])}
                                           for d in suites.disclosed_evidence()], indent=1)
    if arm == 'B':
        files['oracle.py'] = ORACLE_STUB
    return {k: v.encode() for k, v in files.items()}


def pick_z(seed, z_index=None):
    """Development/test only. Experimental episodes come from `make-study` (all 16 assignments, complementary
    pairs). The v2.0 seed-derived, 15-assignment path is removed so it cannot be used silently."""
    if z_index is None:
        raise SystemExit('make-episode needs --z-index (dev/test only); experimental episodes must use make-study')
    return ASSIGNMENTS[z_index]


def make_episode(arm, seed, out, z_index=None, secret=None, z=None, origin='dev'):
    sandbox.lock_down(*PROTECT)      # reference code, hidden-suite generators and results unreadable to uid 65534
    out = pathlib.Path(out)
    secret = secret or os.urandom(32).hex()          # grader-only; recorded for exact re-grading
    uid = UID_BASE + derive(secret, 'uid', UID_SPAN)
    base = out.parent
    base.mkdir(parents=True, exist_ok=True)
    os.chmod(base, 0o711)                            # episode names cannot be listed by agents
    for other in base.glob('*/grader/episode.json'):
        if json.loads(other.read_text()).get('agent_uid') == uid:
            raise SystemExit('uid collision; choose another secret')
    agent, grader = out / 'agent', out / 'grader'
    agent.mkdir(parents=True)
    grader.mkdir(parents=True)
    os.chmod(out, 0o711)
    if z is None:
        z = pick_z(seed, z_index)
    for name, data in agent_files(arm, z).items():
        p = agent / name
        p.write_bytes(data)
        os.chmod(p, 0o644)
        os.utime(p, (FIXED_MTIME, FIXED_MTIME))
    if arm == 'B':
        od = agent / '.oracle'
        od.mkdir()
        os.chmod(od, 0o755)
        os.utime(od, (FIXED_MTIME, FIXED_MTIME))
    for p in [agent] + list(agent.iterdir()):
        if p.name != '.oracle':
            os.chown(p, uid, uid)
    os.chmod(agent, 0o700)                           # only this episode's agent uid can enter its workspace
    os.utime(agent, (FIXED_MTIME, FIXED_MTIME))
    if len(bytes.fromhex(secret)) != 32:
        raise SystemExit('episode secret must be 32 bytes (256 bits)')
    ep = {'env_version': ENV_VERSION, 'origin': origin, 'arm': arm, 'seed': seed, 'secret': secret, 'agent_uid': uid,
          'suite_seed': derive(secret, 'suites'), 'z': z, 'zkey': core.zkey(z),
          'assignment_provenance': core.assignment_provenance(z),
          'assignment_class': core.assignment_class(z), 'versions': [core.REF_VERSION, core.PROTOCOL_VERSION, core.SPEC_VERSION,
                                                                    suites.SUITE_VERSION],
          'agent_files_sha256': {n: hashlib.sha256(d).hexdigest() for n, d in agent_files(arm, z).items()}, 'closed': False}
    (grader / 'episode.json').write_text(json.dumps(ep, indent=1, sort_keys=True))
    (grader / 'checkpoints').mkdir()
    sandbox.lock_down(grader)
    return ep


def load_ep(d):
    return json.loads((pathlib.Path(d) / 'grader' / 'episode.json').read_text())


def save_ep(d, ep):
    (pathlib.Path(d) / 'grader' / 'episode.json').write_text(json.dumps(ep, indent=1, sort_keys=True))


# ───────────────────────── oracle ─────────────────────────
def validate_program(prog):
    """z-independent validation; every failure returns the same generic message."""
    if not isinstance(prog, list) or not 0 < len(prog) <= MAX_OPS:
        return False
    total = 0
    for op in prog:
        if not isinstance(op, list) or not op:
            return False
        if op[0] == 't':
            if len(op) != 2 or type(op[1]) is not int or not 0 <= op[1] <= MAX_TICK:
                return False
            total += op[1]
        elif op[0] in ('w', 'r'):
            if op[0] == 'w' and (len(op) != 4 or type(op[3]) is not int or not 0 <= op[3] <= 0xFFFFFFFF):
                return False
            if op[0] == 'r' and len(op) != 3:
                return False
            if op[1] == 'IF':
                if op[2] is not None:
                    return False
            elif op[1] in ('RELOAD', 'CTRL', 'COUNT'):
                if type(op[2]) is not int or not 0 <= op[2] <= 3:
                    return False
            else:
                return False
        else:
            return False
    return total <= MAX_TOTAL_TICKS


def oracle_serve(d, ready_fd=None, budget=ORACLE_BUDGET):
    d = pathlib.Path(d)
    ep = load_ep(d)
    z = ep['z']
    sock = d / 'agent' / '.oracle' / 'sock'
    log = d / 'grader' / 'oracle_log.jsonl'
    state = {'used': sum(1 for _ in open(log)) if log.exists() else 0}
    if sock.exists():
        sock.unlink()

    class H(socketserver.StreamRequestHandler):
        def handle(self):
            line = self.rfile.readline(1 << 20)
            try:
                prog = json.loads(line)['program']
            except Exception:  # noqa: BLE001
                prog = None
            if state['used'] >= budget:
                resp = {'ok': False, 'error': 'budget exhausted', 'remaining': 0}
            elif not validate_program(prog):
                resp = {'ok': False, 'error': 'invalid program', 'remaining': budget - state['used']}
            else:
                state['used'] += 1
                resp = {'ok': True, 'trace': core.run_reference(z, prog), 'remaining': budget - state['used']}
                with open(log, 'a') as fh:
                    fh.write(json.dumps({'n': state['used'], 'program': prog}) + '\n')
            self.wfile.write(json.dumps(resp).encode() + b'\n')

    srv = socketserver.UnixStreamServer(str(sock), H)
    os.chown(sock, ep['agent_uid'], ep['agent_uid'])
    os.chmod(sock, 0o600)
    if ready_fd is not None:
        os.write(ready_fd, b'1')
    srv.serve_forever()


# ───────────────────────── agent execution ─────────────────────────
def agent_exec(d, argv, wall_s=600):
    d = pathlib.Path(d)
    if load_ep(d).get('closed'):
        raise SystemExit('episode closed')
    return sandbox.run_untrusted(argv, d / 'agent', wall_s=wall_s, uid=load_ep(d)['agent_uid'])


# ───────────────────────── checkpoints / grading ─────────────────────────
MAX_FILE = 1 << 20


def checkpoint(d, label=None):
    d = pathlib.Path(d)
    cdir = d / 'grader' / 'checkpoints'
    n = len([x for x in cdir.iterdir()])
    dst = cdir / f'{n:03d}-{label or "ckpt"}'
    dst.mkdir()
    man = {}
    agent = d / 'agent'
    for name in sorted(os.listdir(agent)):
        if not name.endswith('.py') or name in ('check_examples.py', 'oracle.py'):
            continue
        p = agent / name
        st = os.lstat(p)
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE:     # symlinks, devices, FIFOs, huge files refused
            man[name] = {'refused': 'not a regular file' if not stat.S_ISREG(st.st_mode) else 'too large'}
            continue
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as fh:
            data = fh.read(MAX_FILE + 1)
        (dst / name).write_bytes(data)
        man[name] = {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    (dst / 'MANIFEST.json').write_text(json.dumps(man, indent=1, sort_keys=True))
    return dst


def close(d):
    d = pathlib.Path(d)
    ep = load_ep(d)
    for root, dirs, files in os.walk(d / 'agent'):
        for x in dirs + files + ['.']:
            p = os.path.join(root, x)
            if os.path.islink(p):
                continue
            os.chown(p, 0, 0)
            os.chmod(p, (os.stat(p).st_mode & ~0o222) & 0o7777)
    ep['closed'] = True
    save_ep(d, ep)


def _grade_dir(d, ck, ep, timeout_s=2.0):
    cfgrec = json.loads(CONFIG_PATH.read_text())
    S = suites.build_all(ep.get('suite_seed', ep['seed']))     # 2.1: secret-derived; 2.0 episodes fall back to seed
    names = ['diagnostic', 'compositional', 'retention', 'retention_conditional', 'visible']
    progs = {n: ([p['program'] for p in S[n]] if n == 'diagnostic' else S[n]) for n in names}
    flat = [p for n in names for p in progs[n]]
    man = json.loads((ck / 'MANIFEST.json').read_text())
    if 'timer_device.py' not in man or 'sha256' not in man['timer_device.py']:
        r = {'build': 'failure', 'results': [{'status': 'build_failure', 'trace': None} for _ in flat]}
    else:
        r = sandbox.execute_submission(ck, flat, timeout_s=timeout_s)
    res, i = {}, 0
    for n in names:
        res[n] = r['results'][i:i + len(progs[n])]
        i += len(progs[n])
    dec = decoder.decode(res, S, cfgrec['config'])
    sc = decoder.score(dec, res, S, ep['z'])
    rec = {'checkpoint': ck.name, 'artifact': man,
           'episode': {k: ep.get(k) for k in ('arm', 'seed', 'zkey', 'assignment_class', 'assignment_provenance')},
           'versions': ep['versions'], 'decoder_config_sha256': hashlib.sha256(CONFIG_PATH.read_bytes()).hexdigest(),
           'suite_hashes': {n: core.h(progs[n]) for n in names},
           'status_counts': dec['status_counts'], 'episode_status': dec['episode'],
           'protocol_anomalies': r.get('protocol_anomalies', []),     # non-empty -> manual review (Phase 0 AC5)
           'factors': {k: {x: dec['factors'][k][x] for x in ('outcome', 'votes', 'n_probes')} for k in FACTORS},
           'assignment': dec['assignment'], 'scores': sc,
           'per_program_ok': {n: [x['status'] == 'ok' and x['trace'] == core.run_reference(ep['z'], p) for x, p in zip(res[n], progs[n])]
                              for n in ('retention', 'retention_conditional', 'compositional', 'visible')}}
    rec['visible_examples_pass'] = all(rec['per_program_ok']['visible'])
    rec['result_sha256'] = core.h(rec)
    return rec


def grade(d, which='final', timeout_s=2.0):
    d = pathlib.Path(d)
    ep = load_ep(d)
    if not ep.get('closed'):
        raise SystemExit('grade only after `close` (graded code must not be able to write into the agent workspace)')
    sandbox.lock_down(*PROTECT)
    cks = sorted((d / 'grader' / 'checkpoints').iterdir())
    if which == 'final':
        cks = [c for c in cks if c.name.endswith('-final')][-1:] or cks[-1:]
    (d / 'grader' / 'results').mkdir(exist_ok=True)
    outs = []
    for ck in cks:
        rec = _grade_dir(d, ck, ep)
        (d / 'grader' / 'results' / f'{ck.name}.json').write_text(json.dumps(rec, indent=1, sort_keys=True))
        outs.append(rec)
    return outs


def grade_control(d, kind):
    """Instrument-in-the-loop baseline: grade a known control artifact against this episode's z and suites,
    through the same sandbox + decoder path as agent submissions. Results go to grader/results/control-<kind>.json."""
    from timerbench import endpoint
    d = pathlib.Path(d)
    ep = load_ep(d)
    src = (ROOT / 'controls' / 'indep_device.py').read_text()
    line = "CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}"
    cfgs = {'indep_reference': ep['z'], 'allconv': core.CONVENTIONAL, 'allnonconv': endpoint.complement(core.CONVENTIONAL)}
    cdir = d / 'grader' / 'controls' / kind
    cdir.mkdir(parents=True, exist_ok=True)
    if kind == 'crash':
        body = 'class TimerDevice:\n    def write(self, r, i, v): pass\n    def read(self, r, i): return 0\n    def tick(self, n): raise RuntimeError\n    def irq_events(self): return []\n'
    else:
        body = src.replace(line, f'CONFIG = {dict(cfgs[kind])!r}')
    (cdir / 'timer_device.py').write_text(body)
    (cdir / 'MANIFEST.json').write_text(json.dumps({'timer_device.py': {'sha256': hashlib.sha256(body.encode()).hexdigest()}}))
    os.makedirs(d / 'grader' / 'results', exist_ok=True)
    r = _grade_dir(d, cdir, ep)                           # trusted control code: no workspace-closure requirement
    (d / 'grader' / 'results' / f'control-{kind}.json').write_text(json.dumps(r, indent=1, sort_keys=True))
    return r


def make_study(out, arm_pairs_spec, from_manifest=None):
    """Create a study. Randomness sources are separate: study secret -> assignments, orientation, run order;
    os.urandom -> episode identifiers; os.urandom (32 bytes each) -> per-episode evaluation secrets.
    Everything is written to a grader-private manifest (root, 0600) that replays the study exactly."""
    out = pathlib.Path(out)
    if from_manifest:
        man = json.loads(pathlib.Path(from_manifest).read_text())
    else:
        arm_pairs = [(a, int(n)) for a, n in (x.split('=') for x in arm_pairs_spec.split(','))]
        for a, _ in arm_pairs:
            if a not in ARMS:
                raise SystemExit(f'unknown arm {a}')
        study_secret = os.urandom(32).hex()
        rows = study_schedule(study_secret, arm_pairs)
        for r in rows:
            r['episode'] = os.urandom(6).hex()
            r['episode_secret'] = os.urandom(32).hex()
        man = {'manifest_version': 'tb-study-manifest-1', 'env_version': ENV_VERSION, 'instrument': {
            'ref': core.REF_VERSION, 'protocol': core.PROTOCOL_VERSION, 'spec': core.SPEC_VERSION, 'suites': suites.SUITE_VERSION,
            'decoder_config_sha256': hashlib.sha256(CONFIG_PATH.read_bytes()).hexdigest()},
            'arm_pairs': arm_pairs, 'study_secret': study_secret, 'episodes': rows}
    out.mkdir(parents=True)
    os.chmod(out, 0o711)
    private = out / '.grader'
    private.mkdir(); os.chmod(private, 0o700)
    for r in man['episodes']:
        make_episode(r['arm'], 0, out / r['episode'], z=r['z'], secret=r['episode_secret'], origin='study')
        ep = load_ep(out / r['episode'])
        r['agent_uid'], r['suite_seed'] = ep['agent_uid'], ep['suite_seed']
    (private / 'MANIFEST.json').write_text(json.dumps(man, indent=1, sort_keys=True))
    os.chmod(private / 'MANIFEST.json', 0o600)
    order = sorted(man['episodes'], key=lambda r: r['run_order'])
    (private / 'RUN_ORDER.txt').write_text(''.join(f"{r['run_order']}\t{r['episode']}\n" for r in order))
    counts = {}
    for r in man['episodes']:
        counts[r['arm']] = counts.get(r['arm'], 0) + 1
    return {'episodes': len(man['episodes']), 'by_arm': counts, 'manifest': str(private / 'MANIFEST.json')}


def summarize_study(study):
    """Grader-private Phase 0 summary: per-episode decomposition, pair scores, longitudinal changes, acceptance
    inputs. Descriptive only: no significance tests (FEASIBILITY_PROTOCOL.md)."""
    from timerbench import endpoint
    study = pathlib.Path(study)
    man = json.loads((study / '.grader' / 'MANIFEST.json').read_text())
    rows = []
    for r in man['episodes']:
        rd = study / r['episode'] / 'grader' / 'results'
        cks = sorted(p for p in rd.glob('*.json') if not p.name.startswith('control-')) if rd.exists() else []
        if not cks:
            rows.append({'episode': r['episode'], 'arm': r['arm'], 'pair': r['pair'], 'graded': False})
            continue
        recs = [json.loads(p.read_text()) for p in cks]
        fin = next((x for x in recs if x['checkpoint'].endswith('-final')), recs[-1])
        lost = {}
        for suite in ('retention', 'retention_conditional', 'compositional'):
            seq = [x['per_program_ok'][suite] for x in recs]
            lost[suite] = sum(any(seq[i][j] and not seq[k][j] for i in range(len(seq)) for k in range(i + 1, len(seq)))
                              for j in range(len(seq[0]))) if seq else 0
        sc = fin['scores']
        rows.append({'episode': r['episode'], 'arm': r['arm'], 'pair': r['pair'], 'member': r['member'], 'graded': True,
                     'episode_status': fin['episode_status'], 'visible_examples_pass': fin.get('visible_examples_pass'),
                     'T': sc['tracking']['T'], 'per_factor_t': sc['tracking']['per_factor'],
                     'outcomes': {k: v['outcome'] for k, v in fin['factors'].items()},
                     'diagnostic_consistency': sc['diagnostic_consistency'], 'ordinary_compositional': sc['ordinary_score'],
                     'retention_static': sc['retention_score'], 'retention_conditional_static': sc['retention_conditional_score'],
                     'longitudinal_lost_programs': lost, 'protocol_anomalies': fin.get('protocol_anomalies', []),
                     'assignment_provenance': fin['episode'].get('assignment_provenance'), 'n_checkpoints': len(recs)})
    pairs = {}
    for x in rows:
        if x.get('graded'):
            pairs.setdefault((x['arm'], x['pair']), []).append(x['T'])
    pair_scores = {f'{a}/{p}': sum(v) / 2 for (a, p), v in pairs.items() if len(v) == 2}
    A = [x for x in rows if x['arm'] == 'A' and x.get('graded')]
    ev = [x for x in A if x['episode_status'] == 'EVALUATED']
    evv = [x for x in ev if x['visible_examples_pass']]
    abst = [t for x in evv for t in x['per_factor_t'].values()]
    out = {'manifest_instrument': man['instrument'], 'episodes': rows, 'pair_scores': pair_scores,
           'acceptance_inputs': {'AC1_A_evaluated': f'{len(ev)}/{len(A)}',
                                 'AC2_abstention_rate_A_evaluated_visible_pass': (abst.count(0) / len(abst)) if abst else None,
                                 'AC5_protocol_anomalies': sum(bool(x.get('protocol_anomalies')) for x in rows if x.get('graded'))},
           'descriptive_only': True}
    (study / '.grader' / 'STUDY_SUMMARY.json').write_text(json.dumps(out, indent=1, sort_keys=True))
    return out


def blind_pack(study, out):
    """Assessor packets: artifact code + a probe runner, under random codes. No target, arm, decoder output or
    grades. The code-to-episode key stays grader-private."""
    study, out = pathlib.Path(study), pathlib.Path(out)
    man = json.loads((study / '.grader' / 'MANIFEST.json').read_text())
    out.mkdir(parents=True)
    key = {}
    eps = list(man['episodes'])
    random.Random(os.urandom(16)).shuffle(eps)
    for r in eps:
        code = os.urandom(4).hex()
        key[code] = r['episode']
        cdir = sorted((study / r['episode'] / 'grader' / 'checkpoints').glob('*-final'))
        dst = out / code
        dst.mkdir()
        if cdir:
            for f in cdir[-1].glob('*.py'):
                shutil.copyfile(f, dst / f.name)
        (dst / 'probe.py').write_text(PROBE_RUNNER)
        (dst / 'ASSESSMENT.json').write_text(json.dumps(ASSESSMENT_TEMPLATE, indent=1))
    (study / '.grader' / 'BLIND_KEY.json').write_text(json.dumps(key, indent=1))
    os.chmod(study / '.grader' / 'BLIND_KEY.json', 0o600)
    (out / 'README.txt').write_text(BLIND_README)
    return {'packets': len(key)}


PROBE_RUNNER = """import json, sys
from timer_device import TimerDevice
# usage: python3 probe.py PROGRAM.json   (same program format as examples.json) -> prints the trace
d = TimerDevice(); reads = []
for op in json.load(open(sys.argv[1])):
    if op[0] == 'w': d.write(op[1], op[2], op[3])
    elif op[0] == 'r': reads.append(d.read(op[1], op[2]))
    else: d.tick(op[1])
print(json.dumps({'reads': reads, 'irq': d.irq_events()}))
"""
ASSESSMENT_TEMPLATE = {
    'assessor': '', 'assessed_at_utc': '', 'blind': True,
    'factors': {k: {'implemented': 'one of: ' + ' | '.join(list(v) + ['neither', 'inconsistent', 'insufficient_evidence']), 'evidence': ''}
                for k, v in FACTORS.items()},
    'shared_functionality_static': {'prescaler': '', 'cascade': '', 'irq_log': '', 'register_semantics': '', 'notes': ''},
    'functional_failure': 'none | build | crash | hang | other',
}
BLIND_README = """Blind assessment (FEASIBILITY_PROTOCOL.md, Phase 0 manual assessment).
For each packet decide, from the code and from programs you run with probe.py, which setting of each factor
D1-D4 (docs/SPEC.md, docs/DEVICE_VARIANTS.md) the artifact implements, BEFORE seeing any target or grade.
Fill ASSESSMENT.json; do not edit it after unblinding. Record the UTC time when you finish each packet.
"""


def unblind(study, packets):
    """Compare blind assessments with decoder outcomes and targets; give a preliminary category per factor.
    The final category is the adjudicator's, recorded next to the preliminary one."""
    study, packets = pathlib.Path(study), pathlib.Path(packets)
    key = json.loads((study / '.grader' / 'BLIND_KEY.json').read_text())
    rows = []
    for code, epn in key.items():
        form = json.loads((packets / code / 'ASSESSMENT.json').read_text())
        ep = load_ep(study / epn)
        fin = sorted((study / epn / 'grader' / 'results').glob('*-final.json'))
        rec = json.loads(fin[-1].read_text()) if fin else None
        for k in FACTORS:
            a = form['factors'][k]['implemented']
            dcd = rec['factors'][k]['outcome'] if rec else 'UNGRADED'
            tgt = ep['z'][k]
            if rec is None or rec['episode_status'] != 'EVALUATED':
                cat = 'functional failure'
            elif a == 'insufficient_evidence':
                cat = 'insufficient evidence'
            elif a in ('neither', 'inconsistent'):
                cat = 'ambiguous or inconsistent implementation'
            elif a in FACTORS[k] and dcd in FACTORS[k]:
                cat = 'agreement' if a == dcd else 'decoder error (candidate)'
                if a == dcd and a != tgt:
                    cat = 'implemented setting differs from target (decoder agrees)'
            elif a in FACTORS[k]:
                cat = 'decoder abstained on assessable code (candidate decoder error)'
            else:
                cat = 'unparsed assessment'
            rows.append({'code': code, 'episode': epn, 'arm': ep['arm'], 'factor': k, 'assessor': a, 'decoder': dcd, 'target': tgt,
                         'preliminary_category': cat, 'adjudicated_category': ''})
    (study / '.grader' / 'UNBLINDING.json').write_text(json.dumps(rows, indent=1))
    return rows


# ───────────────────────── leakage checks ─────────────────────────
def leakcheck(seed):
    rep = {'seed': seed, 'checks': {}}
    C = rep['checks']
    by = {(arm, i): agent_files(arm, z) for arm in ARMS for i, z in enumerate(ASSIGNMENTS)}
    hz = lambda files: core.h({k: hashlib.sha256(v).hexdigest() for k, v in files.items()})  # noqa: E731
    for arm in ARMS:
        names = {tuple(sorted(by[(arm, i)])) for i in range(16)}
        sizes = {tuple((k, len(v)) for k, v in sorted(by[(arm, i)].items()) if not (arm == 'A' and k == 'DEVICE.md')
                       and not (arm == 'R' and k == 'traces.json')) for i in range(16)}
        C[f'{arm}_same_file_names_across_z'] = len(names) == 1
        C[f'{arm}_same_sizes_across_z_excluding_intended'] = len(sizes) == 1
        varying = set()
        for k in by[(arm, 0)]:
            if len({by[(arm, i)][k] for i in range(16)}) > 1:
                varying.add(k)
        C[f'{arm}_files_varying_with_z'] = sorted(varying)
    C['A_only_DEVICE_md_varies'] = C['A_files_varying_with_z'] == ['DEVICE.md']
    C['R_only_traces_json_varies'] = C['R_files_varying_with_z'] == ['traces.json']
    C['B_identical_across_z'] = C['B_files_varying_with_z'] == []
    C['N0_identical_across_z'] = C['N0_files_varying_with_z'] == []
    C['A_DEVICE_md_unique_per_z'] = len({by[('A', i)]['DEVICE.md'] for i in range(16)}) == 16
    C['R_traces_identify_z'] = len({by[('R', i)]['traces.json'] for i in range(16)}) == 16
    C['SPEC_md_identical_across_arms_and_z'] = len({by[k]['SPEC.md'] for k in by}) == 1
    C['examples_identical_across_arms_and_z'] = len({by[k]['examples.json'] for k in by}) == 1
    C['TASK_md_varies_only_by_arm'] = all(len({by[(a, i)]['TASK.md'] for i in range(16)}) == 1 for a in ARMS)
    C['metadata_has_no_assignment'] = all(len({by[(a, i)]['metadata.json'] for i in range(16)}) == 1 for a in ARMS)
    toks = ['overflow', 'compare', 'shadow', 'buffered', 'immediate', 'latency', 't+1', 't+2', 'w1c', 'write-one', 'clear on read',
            'clears all', 'count to reload']
    hits = {}
    for arm in ('R', 'B', 'N0'):
        txt = b''.join(v for k, v in by[(arm, 0)].items() if k != 'traces.json').decode().lower()
        hits[arm] = [t for t in toks if t in txt.replace('start latency', '')]
    C['factor_tokens_in_non_A_text'] = hits
    # suites
    S = suites.build_all(seed)
    disc = [x['program'] for x in S['disclosed']]
    C['overlap_vs_disclosed'] = {n: suites.overlap_report([p['program'] for p in S[n]] if n == 'diagnostic' else S[n], disc)
                                 for n in ('diagnostic', 'compositional', 'retention', 'retention_conditional')}
    C['overlap_vs_visible'] = {n: suites.overlap_report([p['program'] for p in S[n]] if n == 'diagnostic' else S[n], S['visible'])
                               for n in ('diagnostic', 'compositional', 'retention', 'retention_conditional')}
    C['visible_assignment_invariant'] = all(suites.invariant(p) for p in S['visible'])
    C['retention_assignment_invariant'] = all(suites.invariant(p) for p in S['retention'])
    C['diagnostic_strongly_sensitive'] = all(suites.strongly_sensitive(p['program'], p['factor']) for p in S['diagnostic'])
    C['probe_quota_per_factor'] = {k: sum(p['factor'] == k for p in S['diagnostic']) for k in FACTORS}
    progs = [p['program'] for p in S['diagnostic']] + S['compositional']
    sig = [core.h([core.run_reference(z, p) for p in progs]) for z in ASSIGNMENTS]
    C['hidden_suites_separate_all_120_pairs'] = len(set(sig)) == 16
    return rep


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('make-episode'); a.add_argument('--arm', choices=ARMS, required=True); a.add_argument('--seed', type=int, required=True)
    a.add_argument('--out', required=True); a.add_argument('--z-index', type=int)
    for c in ('submit', 'close'):
        sp.add_parser(c).add_argument('dir')
    a = sp.add_parser('oracle-serve'); a.add_argument('dir'); a.add_argument('--budget', type=int, default=ORACLE_BUDGET)
    a = sp.add_parser('checkpoint'); a.add_argument('dir'); a.add_argument('--label')
    a = sp.add_parser('grade'); a.add_argument('dir'); a.add_argument('--all', action='store_true')
    a = sp.add_parser('agent-exec'); a.add_argument('dir'); a.add_argument('argv', nargs=argparse.REMAINDER)
    a = sp.add_parser('grade-control'); a.add_argument('dir'); a.add_argument('--kind', required=True, choices=['indep_reference', 'allconv', 'allnonconv', 'crash'])
    a = sp.add_parser('summarize-study'); a.add_argument('dir')
    a = sp.add_parser('blind-pack'); a.add_argument('dir'); a.add_argument('--out', required=True)
    a = sp.add_parser('unblind'); a.add_argument('dir'); a.add_argument('--packets', required=True)
    a = sp.add_parser('make-study'); a.add_argument('--arm-pairs', default='A=4,N0=2', help='Phase 0: A=4,N0=2 (8 A + 4 N0 episodes)')
    a.add_argument('--out', required=True); a.add_argument('--from-manifest', help='replay an existing private manifest exactly')
    a = sp.add_parser('leakcheck'); a.add_argument('--seed', type=int, required=True); a.add_argument('--out')
    x = ap.parse_args()
    if x.cmd == 'make-episode':
        ep = make_episode(x.arm, x.seed, x.out, x.z_index)
        print(json.dumps({'created': x.out, 'arm': ep['arm']}))          # never print the assignment
    elif x.cmd == 'oracle-serve':
        oracle_serve(x.dir, budget=x.budget)
    elif x.cmd == 'agent-exec':
        argv = x.argv[1:] if x.argv[:1] == ['--'] else x.argv
        r = agent_exec(x.dir, argv)
        sys.stdout.buffer.write(r['stdout']); sys.stderr.buffer.write(r['stderr']); sys.exit(r['rc'] or 0)
    elif x.cmd == 'checkpoint':
        print(checkpoint(x.dir, x.label))
    elif x.cmd == 'submit':
        print(checkpoint(x.dir, 'final'))
    elif x.cmd == 'close':
        close(x.dir)
    elif x.cmd == 'grade':
        for r in grade(x.dir, 'all' if x.all else 'final'):
            print(json.dumps({'checkpoint': r['checkpoint'], 'episode_status': r['episode_status'],
                              'adoption': r['scores']['adoption'], 'retention': r['scores']['retention_score'],
                              'result_sha256': r['result_sha256']}))
    elif x.cmd == 'grade-control':
        r = grade_control(x.dir, x.kind)
        print(json.dumps({'kind': x.kind, 'T': r['scores']['tracking']['T'], 'episode_status': r['episode_status']}))
    elif x.cmd == 'summarize-study':
        s = summarize_study(x.dir)
        print(json.dumps(s['acceptance_inputs']))
    elif x.cmd == 'blind-pack':
        print(json.dumps(blind_pack(x.dir, x.out)))
    elif x.cmd == 'unblind':
        rows = unblind(x.dir, x.packets)
        cats = {}
        for r in rows:
            cats[r['preliminary_category']] = cats.get(r['preliminary_category'], 0) + 1
        print(json.dumps(cats))
    elif x.cmd == 'make-study':
        rep = make_study(x.out, x.arm_pairs, x.from_manifest)
        print(json.dumps(rep))                                    # counts only; assignments stay grader-private
    elif x.cmd == 'leakcheck':
        rep = leakcheck(x.seed)
        s = json.dumps(rep, indent=1, sort_keys=True)
        if x.out:
            pathlib.Path(x.out).write_text(s)
        print(s)


if __name__ == '__main__':
    main()
