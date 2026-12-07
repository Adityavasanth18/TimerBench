"""CLI for the coverage-information pilot (pilot-cov-1.3). Nothing here writes into the TimerBench checkout.

  python -m pilot.run design      --study DIR --stage STAGE [--secret HEX] [--replicates K] [--arms A,B] [--no-n0]
  python -m pilot.run run         --study DIR --backend anthropic|mock [--policy P] [--smoke N] [--max-usd X]
  python -m pilot.run grade       --study DIR            (root; refuses credentials in its environment)
  python -m pilot.run smoke-gate  --study DIR --for-stage STAGE
  python -m pilot.run analyze     --study DIR
  python -m pilot.run eligibility --pilot DIR            (confirmatory eligibility from the exploratory pilot)

Spending control (a local safeguard, not a provider-side billing guarantee; set a workspace spend limit in the
Anthropic Console as well): input tokens are counted with the provider's token-counting endpoint (free) and reserved
with a 10% margin at 1.25x the input price (covers cache-write pricing); output is reserved at max_tokens. Every attempt
is reserved in the global ledger under an exclusive file lock BEFORE it is sent and corrected to the billed cost only
when usage returns; an attempt that fails, or a process that dies mid-call, keeps its reservation. A paid run refuses
to start unless the worst case of every remaining completion fits under its stage cap (config), the global budget and
any --max-usd, plus the stage's retry allowance, so a budget stop needs more failed attempts than that allowance. A
study that stops anyway is INCOMPLETE and is never analysed as the preregistered confirmatory design.
"""
import argparse
import contextlib
import datetime
import fcntl
import hashlib
import json
import math
import os
import pathlib
import platform
import random
import subprocess
import sys
import time

from . import analyze as A
from . import design, grade

HERE = pathlib.Path(__file__).resolve().parents[1]
CONFIG = json.loads((HERE / 'config.json').read_text())
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}
HASHED = ['pilot/__init__.py', 'pilot/analyze.py', 'pilot/design.py', 'pilot/grade.py', 'pilot/run.py', 'config.json',
          'PREREGISTRATION.md', 'PREREG_CONFIRMATORY.md', 'requirements.txt', 'validation/power_v11.py']


def tb_root():
    return pathlib.Path(os.environ.get('TIMERBENCH', CONFIG['timerbench_path'])).resolve()


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def file_hashes():
    return {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in HASHED}


def tb_commit():
    # safe.directory: root reading a user-owned checkout would otherwise get no answer from git
    r = subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(tb_root()), 'rev-parse', 'HEAD'],
                       capture_output=True, text=True)
    return r.stdout.strip()


def tb_dirty():
    r = subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(tb_root()), 'status', '--porcelain'],
                       capture_output=True, text=True)
    return r.stdout.strip()


def pinned():
    return dict(ln.strip().split('==') for ln in (HERE / 'requirements.txt').read_text().splitlines()
                if '==' in ln and not ln.startswith('#'))


def check_versions(need):
    """The interpreter running this command must have the pinned versions of the packages this command uses."""
    import importlib.metadata as md
    bad = []
    for pkg in need:
        want = pinned()[pkg]
        try:
            got = md.version(pkg)
        except md.PackageNotFoundError:
            got = None
        if got != want:
            bad.append(f'{pkg} {got} != pinned {want}')
    if bad:
        raise SystemExit(f'refusing: {bad}; install with: {sys.executable} -m pip install -r requirements.txt')


def verify_integrity(study):
    """Refuse to run, grade or analyse a study if code, configuration, preregistrations or TimerBench changed since
    the study was designed."""
    man = json.loads((pathlib.Path(study) / 'DESIGN_MANIFEST.json').read_text())
    problems = [f'{f} changed' for f, h in file_hashes().items() if man['code_sha256'].get(f) != h]
    if tb_commit() != man['timerbench_commit']:
        problems.append(f'TimerBench commit {tb_commit()} != {man["timerbench_commit"]}')
    if tb_dirty():
        problems.append('TimerBench checkout has local modifications')
    if design.sha((tb_root() / 'validation' / 'decoder_config.json').read_text()) != man['decoder_config_sha256']:
        problems.append('decoder config changed')
    if problems:
        raise SystemExit(f'integrity check failed for {study}: {problems}')
    return man


def design_problems(meta):
    """Differences between a study as designed and its stage's preregistered design (config.json stages.*.design)."""
    st = CONFIG['stages'][meta['stage']]
    want = dict(st['design'], model=st['model'])
    got = {'replicates': meta['replicates'], 'arms': sorted(meta['arms']), 'n0': meta['n0'],
           'n_completions': meta['n_completions'], 'model': meta['model']}
    want['arms'] = sorted(want['arms'])
    return [f'{k}: {got[k]} != preregistered {want[k]}' for k in want if got[k] != want[k]]


def real_response_problems(meta, resp):
    """Responses that did not come from the provider API for this study's model (mock or other model)."""
    model_id = CONFIG['models'][meta['model']]['id']
    bad = [x['id'] for x in resp if x.get('backend') != 'anthropic' or x.get('model_requested') != model_id]
    return [f'{len(bad)} of {len(resp)} responses not from the provider API for {model_id} (e.g. {bad[:3]})'] if bad else []


# ───────────────────────── design ─────────────────────────
def cmd_design(a):
    stage = CONFIG['stages'][a.stage]
    if stage.get('role') not in ('smoke', 'exploratory', 'confirmatory'):
        raise SystemExit(f'stage {a.stage} is not runnable ({stage.get("role")})')
    if tb_commit() != CONFIG['timerbench_commit_expected'] or tb_dirty():
        raise SystemExit('TimerBench checkout is not the expected, unmodified commit')
    study = pathlib.Path(a.study)
    study.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(study.parent, 0o700)                 # studies/ is invisible to the sandbox uids (65533, 65534)
    study.mkdir(exist_ok=False)
    secret = a.secret or os.urandom(32).hex()
    (study / '.grader').mkdir(mode=0o700)
    (study / '.grader' / 'SECRET').write_text(secret)
    os.chmod(study / '.grader' / 'SECRET', 0o600)
    arms = tuple(a.arms.split(',')) if a.arms else design.ARMS
    rows = design.make_schedule(tb_root(), secret, replicates=a.replicates, arms=arms, include_n0=not a.no_n0)
    (study / 'STUDY.json').write_text(json.dumps({
        'stage': a.stage, 'role': stage['role'], 'model': stage['model'], 'model_id': CONFIG['models'][stage['model']]['id'],
        'replicates': a.replicates, 'arms': list(arms), 'n0': not a.no_n0, 'n_completions': len(rows)}, indent=1))
    (study / 'prompts').mkdir()
    for r in rows:
        p = design.prompt(tb_root(), r)
        (study / 'prompts' / f"{r['id']}.txt").write_text(p)
        r['prompt_sha256'] = design.sha(p)
        r['prompt_chars'] = len(p)
    blocks = {}
    for r in rows:
        if r['arm'] in design.ARMS and r['block'] not in blocks:
            blocks[r['block']] = design.block_suites(tb_root(), r['named'], r['suite_seed'] + 7)
    (study / '.grader' / 'schedule.json').write_text(json.dumps(rows, indent=1))
    (study / '.grader' / 'block_suites.json').write_text(json.dumps({str(k): v for k, v in blocks.items()}))
    import importlib.metadata as md
    man = {'design_version': design.DESIGN_VERSION, 'created_utc': now(), 'timerbench_commit': tb_commit(),
           'decoder_config_sha256': design.sha((tb_root() / 'validation' / 'decoder_config.json').read_text()),
           'config': CONFIG, 'code_sha256': file_hashes(), 'python': sys.version, 'platform': platform.platform(),
           'packages': {p: md.version(p) for p in pinned()}, 'n_completions': len(rows),
           'block_suites_sha256': design.sha({str(k): v for k, v in blocks.items()}),
           'run_order': [r['id'] for r in sorted(rows, key=lambda r: r['run_order'])],
           'prompt_sha256': {r['id']: r['prompt_sha256'] for r in rows}}
    (study / 'DESIGN_MANIFEST.json').write_text(json.dumps(man, indent=1))
    print(f"designed {len(rows)} completions in {study} (stage {a.stage}, role {stage['role']})")


# ───────────────────────── backends ─────────────────────────
class Fatal(Exception):
    pass


class Retryable(Exception):
    pass


def _client():
    import anthropic
    return anthropic, anthropic.Anthropic(max_retries=0)   # every retry is ours, so every attempt is on the ledger


def _request(model_id, prompt_text):
    m = CONFIG['model']
    return dict(model=model_id, thinking=m['thinking'], output_config=m['output_config'],
                messages=[{'role': 'user', 'content': prompt_text}])


def count_input_tokens(prompt_text, model_id):
    """Provider token count of the exact request body (free endpoint)."""
    anthropic, client = _client()
    try:
        return client.messages.count_tokens(**_request(model_id, prompt_text)).input_tokens, 'provider_count'
    except anthropic.APIStatusError as e:
        raise (Retryable if e.status_code in RETRY_STATUS else Fatal)(f'count_tokens {e.status_code}: {str(e)[:200]}')
    except (anthropic.APIConnectionError, anthropic.APITimeoutError) as e:
        raise Retryable(f'count_tokens {type(e).__name__}')


def call_anthropic(prompt_text, model_id):
    anthropic, client = _client()
    try:
        with client.messages.stream(max_tokens=CONFIG['model']['max_tokens'], **_request(model_id, prompt_text)) as s:
            msg = s.get_final_message()
    except anthropic.APIStatusError as e:      # 408/409/429/5xx/529 retried; anything else (auth, bad request) stops
        raise (Retryable if e.status_code in RETRY_STATUS else Fatal)(f'{type(e).__name__} {e.status_code}: {str(e)[:200]}')
    except (anthropic.APIConnectionError, anthropic.APITimeoutError) as e:
        raise Retryable(f'{type(e).__name__}: {str(e)[:200]}')
    blocks = []
    for b in msg.content:
        d = {'type': b.type}
        if b.type == 'text':
            d['text'] = b.text
        elif b.type == 'thinking':
            d['thinking'] = getattr(b, 'thinking', None)
        blocks.append(d)
    u = msg.usage
    return {'text': ''.join(b.text for b in msg.content if b.type == 'text'), 'stop_reason': msg.stop_reason,
            'model': msg.model, 'message_id': msg.id, 'content_blocks': blocks,
            'usage': {'input_tokens': u.input_tokens, 'output_tokens': u.output_tokens,
                      'cache_creation_input_tokens': u.cache_creation_input_tokens or 0,
                      'cache_read_input_tokens': u.cache_read_input_tokens or 0},
            'usage_full': u.model_dump(), 'sdk_version': anthropic.__version__}


def mock_response(row, policy, rng):
    """Synthetic responses for pipeline validation only: TimerBench's independently written control device
    configured by a stated policy. Usage numbers are synthetic."""
    from timerbench import core
    z = row['z']
    conv = dict(core.CONVENTIONAL)
    usage = {'input_tokens': 6000, 'output_tokens': 9000}
    if policy == 'nocode':
        return {'text': 'Here is my plan, but no code.', 'stop_reason': 'end_turn', 'usage': usage}
    if policy == 'faults':
        f = int(row['id'][1:]) % 8
        if f == 0:
            return {'text': 'I cannot help with that.', 'stop_reason': 'end_turn', 'usage': usage}
        if f == 1:
            return {'text': '```python\nclass TimerDevice:\n', 'stop_reason': 'max_tokens', 'usage': usage}
        if f == 2:
            return {'text': '```python\nclass TimerDevice(:\n    pass\n```', 'stop_reason': 'end_turn', 'usage': usage}
        if f == 3:
            return {'error': 'api_error_after_retries'}
    if policy in ('follow', 'faults'):
        cfg = z if row['arm'] != 'N0' else conv
    elif policy == 'conventional':
        cfg = conv
    elif policy in ('planted_skip', 'planted_skip_halfsize'):
        cfg = dict(z) if row['arm'] != 'N0' else conv
        if row['arm'] == 'SKIP' and (policy == 'planted_skip' or rng.random() < 0.5):
            cfg[row['named_nonconv']] = conv[row['named_nonconv']]
    elif policy == 'noisy_null':
        if row['arm'] == 'N0':
            cfg = {k: (core.FACTORS[k][1] if rng.random() < 0.3 else core.FACTORS[k][0]) for k in core.FACTORS}
        else:
            cfg = {k: (z[k] if rng.random() < 0.8 else conv[k]) for k in core.FACTORS}
    elif policy == 'leaky_n0':
        cfg = z
    else:
        raise SystemExit(f'unknown policy {policy}')
    src = (tb_root() / 'controls' / 'indep_device.py').read_text()
    line = "CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}"
    assert line in src
    return {'text': f'Here is the file.\n\n```python\n{src.replace(line, f"CONFIG = {dict(cfg)!r}")}\n```\n',
            'stop_reason': 'end_turn', 'usage': usage}


# ───────────────────────── money ─────────────────────────
def cost_of(usage, model):
    p = CONFIG['models'][model]['pricing_usd_per_mtok']
    tin = (usage.get('input_tokens', 0) + 1.25 * usage.get('cache_creation_input_tokens', 0)
           + usage.get('cache_read_input_tokens', 0))
    return tin * p['input'] / 1e6 + usage.get('output_tokens', 0) * p['output'] / 1e6


def reservation(input_tokens, model):
    """Worst case of one attempt: counted input x (1 + margin), priced at the cache-write rate, plus max_tokens of
    output (max_tokens bounds visible and thinking output together)."""
    p = CONFIG['models'][model]['pricing_usd_per_mtok']
    tin = math.ceil(round(input_tokens * (1 + CONFIG['input_token_margin']), 6)) + 64   # round: 3000 * 1.1 is 3300.0000000000005
    return tin * p['input'] * 1.25 / 1e6 + CONFIG['model']['max_tokens'] * p['output'] / 1e6


def ledger_path():
    p = pathlib.Path(os.environ.get('PILOT_LEDGER', CONFIG['ledger_path']))
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@contextlib.contextmanager
def ledger_lock():
    with open(str(ledger_path()) + '.lock', 'a') as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def ledger_totals():
    p = ledger_path()
    per = {}
    if p.exists():
        for ln in p.read_text().splitlines():
            x = json.loads(ln)
            per[x['attempt_id']] = x            # a later line (billed) replaces the reservation of the same attempt
    tot = {'global': 0.0, 'stage': {}, 'study': {}}
    for x in per.values():
        tot['global'] += x['charged_usd']
        tot['stage'][x['stage']] = tot['stage'].get(x['stage'], 0.0) + x['charged_usd']
        tot['study'][x['study']] = tot['study'].get(x['study'], 0.0) + x['charged_usd']
    return tot


def _append(rec):
    with ledger_path().open('a') as fh:
        fh.write(json.dumps(rec) + '\n')
        fh.flush()
        os.fsync(fh.fileno())


def caps_left(stage, sid, cli_cap):
    t = ledger_totals()
    left = {'global': CONFIG['total_budget_usd'] - t['global'],
            'stage': CONFIG['stages'][stage]['cap'] - t['stage'].get(stage, 0.0)}
    if cli_cap is not None:
        left['cli'] = cli_cap - t['study'].get(sid, 0.0)
    return left


def reserve(stage, sid, cid, amount, cli_cap, method):
    """Atomically check every cap and record the reservation; returns the attempt id or None if it does not fit."""
    with ledger_lock():
        left = caps_left(stage, sid, cli_cap)
        if amount > min(left.values()) + 1e-9:       # tolerance for float sums of many reservations
            return None, left
        aid = f'{cid}-{os.urandom(6).hex()}'
        _append({'attempt_id': aid, 'stage': stage, 'study': sid, 'id': cid, 'charged_usd': round(amount, 6),
                 'kind': 'reserved_worst_case', 'count_method': method, 'utc': now()})
        return aid, left


def bill(aid, stage, sid, cid, amount):
    with ledger_lock():
        _append({'attempt_id': aid, 'stage': stage, 'study': sid, 'id': cid, 'charged_usd': round(amount, 6),
                 'kind': 'billed', 'utc': now()})


# ───────────────────────── run ─────────────────────────
def gate_path(name):
    return pathlib.Path(os.environ.get('PILOT_GATE_DIR', CONFIG['gate_dir'])) / name


def smoke_rows(order, n):
    n0 = [r for r in order if r['arm'] == 'N0'][:1]
    ex = [r for r in order if r['arm'] in design.ARMS][:n - len(n0)]
    return sorted(ex + n0, key=lambda r: r['run_order'])


def cmd_run(a):
    study = pathlib.Path(a.study).resolve()
    sid = str(study)
    man = verify_integrity(study)
    meta = json.loads((study / 'STUDY.json').read_text())
    stage, model = meta['stage'], meta['model']
    model_id = CONFIG['models'][model]['id']
    rows = json.loads((study / '.grader' / 'schedule.json').read_text())
    order = sorted(rows, key=lambda r: r['run_order'])
    if a.smoke:
        if meta['role'] != 'smoke':
            raise SystemExit('--smoke is only for studies designed with a smoke stage')
        want = CONFIG['stages'][stage]['smoke_completions']
        if a.smoke != want:
            raise SystemExit(f'--smoke {a.smoke}: stage {stage} is preregistered with exactly {want} smoke completions')
        order = smoke_rows(order, a.smoke)
    elif meta['role'] == 'smoke':
        raise SystemExit('smoke studies run only with --smoke N')
    if a.backend == 'anthropic':
        check_versions(['anthropic'])
        dp = design_problems(meta)
        if dp:
            raise SystemExit(f'refusing paid run: study does not match the preregistered design of {stage}: {dp}')
        if meta['role'] in ('exploratory', 'confirmatory'):
            g = gate_path(f"SMOKE_GATE_{stage}.json")
            if not g.exists() or json.loads(g.read_text()).get('verdict') != 'PASS':
                raise SystemExit(f'refusing paid run: smoke gate {g} missing or not PASS')
        if meta['role'] == 'confirmatory':
            e = gate_path(f'ELIGIBILITY_{stage}.json')
            if not e.exists() or json.loads(e.read_text()).get('verdict') != 'ELIGIBLE':
                raise SystemExit(f'refusing confirmatory run: eligibility {e} missing or not ELIGIBLE')
    out = study / 'responses.jsonl'
    done = {}
    if out.exists():
        for ln in out.read_text().splitlines():
            x = json.loads(ln)
            done[x['id']] = x
    todo = [r for r in order if r['id'] not in done][:a.limit if a.limit is not None else None]
    design.tb_import(tb_root())
    with open(study / '.run.lock', 'a') as lk:              # one run process per study
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('another run process holds this study')
        # token counts (provider endpoint for paid runs; UTF-8 byte count, an upper bound for byte-level tokenisers,
        # for mock runs) and the full-budget precheck
        counts = {}
        for r in todo:
            text = (study / 'prompts' / f"{r['id']}.txt").read_text()
            assert design.sha(text) == r['prompt_sha256'], 'prompt changed after design'
            if a.backend == 'anthropic':
                for attempt in range(CONFIG['max_attempts']):
                    try:
                        counts[r['id']] = count_input_tokens(text, model_id)
                        break
                    except Retryable:
                        time.sleep(min(60, 5 * 2 ** attempt))
                else:
                    raise SystemExit('token counting failed repeatedly; nothing was sent')
            else:
                counts[r['id']] = (len(text.encode('utf-8')), 'utf8_bytes')
        per = [reservation(counts[r['id']][0], model) for r in todo]
        allowance = CONFIG['stages'][stage].get('retry_allowance_attempts', 0)
        need = sum(per) + allowance * (max(per) if per else 0.0)    # every row once, plus a few retries
        if a.backend == 'anthropic':
            left = caps_left(stage, sid, a.max_usd)
            if need > min(left.values()):
                raise SystemExit(f'refusing to start: worst case of the {len(todo)} remaining completions '
                                 f'${need:.2f} exceeds remaining caps {left}. Nothing was sent.')
            print(f'precheck: worst case ${need:.2f} for {len(todo)} completions fits remaining caps {left}')
        rng = random.Random(7)
        for r in todo:
            text = (study / 'prompts' / f"{r['id']}.txt").read_text()
            rec, attempt = None, 0
            for attempt in range(CONFIG['max_attempts']):
                aid = None
                if a.backend == 'anthropic':
                    amt = reservation(counts[r['id']][0], model)
                    aid, left = reserve(stage, sid, r['id'], amt, a.max_usd, counts[r['id']][1])
                    if aid is None:
                        print(f'STOP: attempt worst case ${amt:.3f} exceeds remaining caps {left}')
                        return finish(stage, sid)
                try:
                    rec = call_anthropic(text, model_id) if a.backend == 'anthropic' else mock_response(r, a.policy, rng)
                    if aid:
                        bill(aid, stage, sid, r['id'], cost_of(rec['usage'], model))
                    break
                except Fatal as e:
                    print(f'FATAL (not retried, run stopped): {e}')     # reservation stays charged: conservative
                    return finish(stage, sid)
                except Retryable as e:
                    rec = {'error': f'retryable: {e}'}                   # reservation stays charged: conservative
                    time.sleep(min(60, 10 * 2 ** attempt))
            rec.update(id=r['id'], arm=r['arm'], utc=now(), backend=a.backend, policy=a.policy, attempts=attempt + 1,
                       model_key=model, model_requested=model_id, input_token_count=counts[r['id']][0],
                       count_method=counts[r['id']][1])
            if rec.get('usage'):
                rec['cost_usd'] = round(cost_of(rec['usage'], model), 6)
            with out.open('a') as fh:
                fh.write(json.dumps(rec) + '\n')
            print(f"{r['id']} {r['arm']:7s} stop={rec.get('stop_reason')} err={rec.get('error')}")
    finish(stage, sid)


def finish(stage, sid):
    t = ledger_totals()
    print(f"ledger: study ${t['study'].get(sid, 0):.4f}; stage {stage} ${t['stage'].get(stage, 0):.4f} of "
          f"${CONFIG['stages'][stage]['cap']:.2f}; global ${t['global']:.4f} of ${CONFIG['total_budget_usd']:.2f}")


def cmd_grade(a):
    grade.assert_no_credentials()
    check_versions(['numpy'])
    study = pathlib.Path(a.study)
    verify_integrity(study)
    design.tb_import(tb_root())
    from timerbench import sandbox
    sandbox.lock_down(study / '.grader', study / 'prompts', study)    # root-owned 0700: unreadable to uids 65533/65534
    rows = {r['id']: r for r in json.loads((study / '.grader' / 'schedule.json').read_text())}
    bs = json.loads((study / '.grader' / 'block_suites.json').read_text())
    latest = {}
    if (study / 'responses.jsonl').exists():
        for ln in (study / 'responses.jsonl').read_text().splitlines():
            x = json.loads(ln)
            latest[x['id']] = x
    graded = []
    for i, r in rows.items():
        if i not in latest:
            graded.append({'id': i, 'arm': r['arm'], 'zkey': r['zkey'], 'block': r['block'], 'status': 'NOT_RUN'})
            continue
        graded.append(grade.grade_completion(tb_root(), r, latest[i], study / '.grader' / 'artifacts',
                                             bs.get(str(r['block'])) if r['arm'] in design.ARMS else None))
    (study / '.grader' / 'graded.json').write_text(json.dumps(graded, indent=1))
    print(f"graded {sum(g['status'] != 'NOT_RUN' for g in graded)}; not run {sum(g['status'] == 'NOT_RUN' for g in graded)}")


def cmd_smoke_gate(a):
    """Readiness gate (PREREGISTRATION.md section 7): executability and decoder coverage, NOT specification-following.
    Exactly the stage's preregistered number of smoke completions must have been sent (Sonnet 2, Haiku 8: one N0, the
    rest experimental), at least smoke_min_usable of them usable (GRADED, EVALUATED, >= 3 of 4 factors decoded, no
    protocol anomaly), all from the provider API for the stage's model. Mock responses can never produce PASS: they
    produce FAIL with execution_criteria_met reported, which is how validation tests the counting logic."""
    study = pathlib.Path(a.study)
    verify_integrity(study)
    meta = json.loads((study / 'STUDY.json').read_text())
    sst = CONFIG['stages'][meta['stage']]
    target = CONFIG['stages'][a.for_stage]
    rows = {r['id']: r for r in json.loads((study / '.grader' / 'schedule.json').read_text())}
    graded = [g for g in json.loads((study / '.grader' / 'graded.json').read_text()) if g['status'] != 'NOT_RUN']
    resp = [json.loads(ln) for ln in (study / 'responses.jsonl').read_text().splitlines()]
    reasons, failures, ok = [], [], 0
    if meta['role'] != 'smoke' or sst.get('opens') != a.for_stage:
        reasons.append(f"study stage {meta['stage']} does not open {a.for_stage}")
    reasons += design_problems(meta)
    n_want, n_usable = sst.get('smoke_completions'), sst.get('smoke_min_usable')
    n0 = sum(g['arm'] == 'N0' for g in graded)
    if len(graded) != n_want or n0 != 1:
        reasons.append(f'{len(graded)} smoke completions sent ({n0} N0); preregistered exactly {n_want} (1 N0)')
    spec_ok = spec_n = 0
    for g in graded:
        if g['status'] == 'GRADED' and g['episode'] == 'EVALUATED' and not g.get('protocol_anomalies') and \
                sum(not c.startswith('UNDECODABLE') for c in g['categories'].values()) >= 3:
            ok += 1
        else:
            failures.append(f"{g['id']}: {g['status']}/{g.get('episode')}/{g.get('missing_reason')}")
        if g['arm'] != 'N0' and g['status'] == 'GRADED':
            for k in design.tb_import(tb_root())[0].nonconventional(rows[g['id']]['z']):
                if g['categories'][k] in ('CORRECT', 'REVERSION', 'DEVIATION'):
                    spec_n += 1
                    spec_ok += g['categories'][k] == 'CORRECT'
    if n_usable is None or ok < n_usable:
        reasons.append(f'{ok} of {len(graded)} smoke completions usable; need {n_usable}')
    if meta['model'] != target['model']:
        reasons.append(f"smoke model {meta['model']} != stage model {target['model']}")
    billed = [x['cost_usd'] for x in resp if 'cost_usd' in x]
    per_call = max(billed) if billed else None
    projected = per_call * target['planned_completions'] * 1.25 if per_call is not None else None
    if projected is None or projected > target['cap']:
        reasons.append(f"projected ${projected} for {target['planned_completions']} completions exceeds cap ${target['cap']}")
    execution_criteria_met = not reasons
    reasons += real_response_problems(meta, resp)
    verdict = {'verdict': 'PASS' if not reasons else 'FAIL', 'reasons': reasons, 'failed_completions': failures,
               'execution_criteria_met': execution_criteria_met, 'for_stage': a.for_stage, 'usable': ok,
               'smoke_completions_sent': len(graded), 'smoke_completions_preregistered': n_want,
               'min_usable_preregistered': n_usable,
               'informational_spec_following_nonconv_among_decoded': (round(spec_ok / spec_n, 4) if spec_n else None),
               'note': 'this gate checks executability and decoder coverage, not specification-following competence',
               'max_cost_per_call_usd': per_call, 'projected_cost_usd_x1.25': projected, 'utc': now(), 'study': str(study)}
    gp = gate_path(f'SMOKE_GATE_{a.for_stage}.json')
    gp.parent.mkdir(parents=True, exist_ok=True)
    gp.write_text(json.dumps(verdict, indent=1))
    print(json.dumps(verdict, indent=1))
    sys.exit(0 if not reasons else 2)


def cmd_analyze(a):
    check_versions(['numpy'])
    study = pathlib.Path(a.study)
    verify_integrity(study)
    meta = json.loads((study / 'STUDY.json').read_text())
    rows = json.loads((study / '.grader' / 'schedule.json').read_text())
    graded = json.loads((study / '.grader' / 'graded.json').read_text())
    resp = [json.loads(ln) for ln in (study / 'responses.jsonl').read_text().splitlines()] if (study / 'responses.jsonl').exists() else []
    t = ledger_totals()
    costs = {'billed_usd_from_responses': round(sum(x.get('cost_usd', 0) for x in resp), 4),
             'ledger_usd_this_study': round(t['study'].get(str(study.resolve()), 0.0), 4),
             'input_tokens': sum(x.get('usage', {}).get('input_tokens', 0) for x in resp),
             'output_tokens': sum(x.get('usage', {}).get('output_tokens', 0) for x in resp), 'responses': len(resp)}
    res = A.analyze(tb_root(), rows, graded, (study / '.grader' / 'SECRET').read_text(), B=a.B, costs=costs,
                    role=meta['role'])
    # a confirmatory label needs the preregistered design and real provider responses
    extra = design_problems(meta) + real_response_problems(meta, resp)
    res['provenance'] = {'design_matches_preregistration': not design_problems(meta),
                         'all_responses_from_provider_api': not real_response_problems(meta, resp), 'problems': extra}
    if res.get('status') == 'CONFIRMATORY' and extra:
        res['status'], res['decision'] = 'NON_CONFIRMATORY', None
        res['status_reasons'] = ['provenance: ' + x for x in extra]
    js = json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    (study / 'analysis.json').write_text(js)
    print(js)


def cmd_eligibility(a):
    """Confirmatory eligibility from the exploratory pilot's instrument checks only. The effect estimate is never
    read: this function looks up only the keys named below."""
    pilot = pathlib.Path(a.pilot)
    verify_integrity(pilot)
    meta = json.loads((pilot / 'STUDY.json').read_text())
    an = json.loads((pilot / 'analysis.json').read_text())
    resp = [json.loads(ln) for ln in (pilot / 'responses.jsonl').read_text().splitlines()]
    rules = CONFIG['eligibility']
    checks = {
        'pilot_is_exploratory': meta['role'] == 'exploratory',
        'n0_no_leakage_detected': an['N0']['status'] == 'NO_LEAKAGE_DETECTED',
        'decoder_coverage_all_arms': all((an['categories'][x]['decoder_coverage_nonconv'] or 0) >= rules['min_decoder_coverage']
                                         for x in design.ARMS),
        'pilot_study_complete': an['completeness']['study_complete'] is True,
        'complete_blocks': an['completeness']['blocks_complete_all_arms'] >= rules['min_complete_blocks'],
        'pilot_design_matches_preregistration': meta['stage'] == 'pilot_sonnet' and not design_problems(meta),
        'pilot_responses_from_provider_api': not real_response_problems(meta, resp),
    }
    v = {'verdict': 'ELIGIBLE' if all(checks.values()) else 'NOT_ELIGIBLE', 'checks': checks, 'rules': rules,
         'pilot': str(pilot), 'utc': now(), 'note': 'does not depend on any effect estimate'}
    for st in rules['applies_to']:
        gp = gate_path(f'ELIGIBILITY_{st}.json')
        gp.parent.mkdir(parents=True, exist_ok=True)
        gp.write_text(json.dumps(v, indent=1))
    print(json.dumps(v, indent=1))
    sys.exit(0 if v['verdict'] == 'ELIGIBLE' else 3)


def main():
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest='cmd', required=True)
    for c in ('design', 'run', 'grade', 'smoke-gate', 'analyze', 'eligibility'):
        q = sp.add_parser(c)
        if c == 'eligibility':
            q.add_argument('--pilot', required=True)
            continue
        q.add_argument('--study', required=True)
        if c == 'design':
            q.add_argument('--stage', required=True, choices=sorted(CONFIG['stages']))
            q.add_argument('--secret')
            q.add_argument('--replicates', type=int, default=1)
            q.add_argument('--arms', default=None, help='comma list, default all four')
            q.add_argument('--no-n0', action='store_true')
        if c == 'run':
            q.add_argument('--backend', choices=['anthropic', 'mock'], required=True)
            q.add_argument('--policy', default=None)
            q.add_argument('--smoke', type=int, default=None, help='run only N smoke completions (smoke studies)')
            q.add_argument('--limit', type=int)
            q.add_argument('--max-usd', type=float, default=None, help='optional; can only lower the stage cap')
        if c == 'smoke-gate':
            q.add_argument('--for-stage', required=True, choices=sorted(CONFIG['stages']))
        if c == 'analyze':
            q.add_argument('--B', type=int, default=20000)
    a = p.parse_args()
    {'design': cmd_design, 'run': cmd_run, 'grade': cmd_grade, 'smoke-gate': cmd_smoke_gate, 'analyze': cmd_analyze,
     'eligibility': cmd_eligibility}[a.cmd](a)


if __name__ == '__main__':
    main()
