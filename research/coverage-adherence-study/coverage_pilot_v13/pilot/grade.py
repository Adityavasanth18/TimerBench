"""Grade one completion with the frozen TimerBench research evaluator (decoder), unchanged and identical in every arm,
and regrade the same artifact on the block's common and crossed suites (measurement-validity analysis).

Pre-registered outcome categories per factor (PREREGISTRATION.md section 5):
  CORRECT            decoded setting = assigned setting
  REVERSION          assigned setting non-conventional, decoded = conventional setting
  DEVIATION          assigned setting conventional, decoded = non-conventional setting
  UNDECODABLE        decoder outcome UNKNOWN, AMBIGUOUS or INCONSISTENT (subtype kept)
  EXECUTION_FAILURE  completion MISSING, or episode BUILD_FAILURE / INVALID
Not separately identifiable by this instrument: an *omitted* behaviour whose code behaves like the conventional
setting is counted as REVERSION; one that behaves like neither setting appears as UNDECODABLE.
"""
import json
import os
import pathlib
import re

from . import design

CODE_RE = re.compile(r"```python[ \t]*\n(.*?)\n```", re.S)
SUITE_NAMES = ['diagnostic', 'compositional', 'retention', 'retention_conditional', 'visible']


def extract_code(text):
    """Last complete ```python block, or None."""
    blocks = CODE_RE.findall(text or '')
    return blocks[-1] if blocks else None


def categorise(core, z, factors, failed):
    out = {}
    for k in core.FACTORS:
        o = factors[k]
        if failed:
            out[k] = 'EXECUTION_FAILURE'
        elif o == z[k]:
            out[k] = 'CORRECT'
        elif o in core.FACTORS[k]:
            out[k] = 'REVERSION' if z[k] != core.CONVENTIONAL[k] else 'DEVIATION'
        else:
            out[k] = 'UNDECODABLE:' + o
    return out


def assert_no_credentials():
    """Grading executes untrusted code: refuse to run with an API key in this process's environment."""
    leaked = [k for k in os.environ if 'API_KEY' in k or k.startswith('ANTHROPIC')]
    if leaked:
        raise SystemExit(f'refusing to grade with credentials in the environment: {leaked}. '
                         'Run grading as: sudo env -i PATH=/usr/bin:/bin TIMERBENCH=... python3 -m pilot.run grade ...')


def grade_completion(tb_root, row, response, workdir, block_suites=None):
    core, spec, suites, endpoint, tb = design.tb_import(tb_root)
    from timerbench import decoder, sandbox
    cfg = json.loads((pathlib.Path(tb_root) / 'validation' / 'decoder_config.json').read_text())['config']
    code, reason = None, response.get('error')
    if reason is None:
        if response.get('stop_reason') == 'max_tokens':
            reason = 'truncated'
        elif response.get('stop_reason') in ('refusal', 'model_context_window_exceeded'):
            reason = response['stop_reason']
        else:
            code = extract_code(response.get('text'))
            reason = None if code is not None else 'no_code_block'
    base = {'id': row['id'], 'arm': row['arm'], 'zkey': row['zkey'], 'block': row['block']}
    if code is None:
        f = {k: 'UNKNOWN' for k in core.FACTORS}
        return dict(base, status='MISSING', missing_reason=reason, episode='MISSING', factors=f,
                    categories=categorise(core, row['z'], f, True), suite_pass={})
    d = pathlib.Path(workdir) / row['id']
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob('*.py'):
        old.unlink()
    (d / 'timer_device.py').write_text(code)
    S = suites.build_all(row['suite_seed'])
    progs = {n: ([p['program'] for p in S[n]] if n == 'diagnostic' else S[n]) for n in SUITE_NAMES}
    extra = dict(block_suites or {})
    names = SUITE_NAMES + sorted(extra)
    progs.update(extra)
    flat = [p for n in names for p in progs[n]]
    r = sandbox.execute_submission(d, flat, timeout_s=2.0)
    res, i = {}, 0
    for n in names:
        res[n] = r['results'][i:i + len(progs[n])]
        i += len(progs[n])
    dec = decoder.decode({n: res[n] for n in SUITE_NAMES}, S, cfg)
    sc = decoder.score(dec, {n: res[n] for n in SUITE_NAMES}, S, row['z'])

    def pass_rate(n):
        ok = [x is not None and x.get('status') == 'ok' and core.canon(x['trace']) == core.canon(core.run_reference(row['z'], p))
              for p, x in zip(progs[n], res[n])]
        return round(sum(ok) / len(ok), 4) if ok else None
    suite_pass = {'common': pass_rate('compositional')}
    for n in sorted(extra):
        suite_pass[n] = pass_rate(n)
    factors = {k: dec['factors'][k]['outcome'] for k in core.FACTORS}
    failed = dec['episode'] != 'EVALUATED'
    return dict(base, status='GRADED', episode=dec['episode'], status_counts=dec['status_counts'], factors=factors,
                categories=categorise(core, row['z'], factors, failed),
                votes={k: dec['factors'][k]['votes'] for k in core.FACTORS},
                ordinary_score=sc['ordinary_score'], retention_score=sc['retention_score'], suite_pass=suite_pass,
                protocol_anomalies=r.get('protocol_anomalies', []), code_sha256=design.sha(code))
