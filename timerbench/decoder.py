"""Assignment decoder (blind to the true assignment) and episode scoring (uses it).

Decoder outcomes
  episode : BUILD_FAILURE | INVALID (too few valid program results) | EVALUATED
  factor  : <setting> | UNKNOWN (no setting reaches the vote threshold)
                      | AMBIGUOUS (setting reaches threshold but opposite votes exceed the contradiction cap)
                      | INCONSISTENT (different timer instances decode to different settings)
  assignment (secondary): IDENTIFIED <z> | AMBIGUOUS (top-vs-second margin too small; tied set reported)
                          | UNKNOWN (top agreement below the absolute requirement)
Per-factor votes use ONLY hidden diagnostic probes.  A probe votes for setting v iff the candidate's
trace lies in the reference trace set of v (taken over all settings of the other three factors);
these sets are disjoint by construction, so one probe can never vote for both settings.  Crashes,
timeouts, malformed traces and build failures vote for nothing; they are counted, not dropped.
"""
from . import core
from .core import FACTORS, ASSIGNMENTS
from .cache import DEFAULT as CACHE
from . import endpoint

DEFAULT_CONFIG = {           # placeholders; frozen values come from validation/decoder_config.json
    'min_valid_fraction': 0.5,
    'factor_min_vote_fraction': 0.5,
    'factor_max_opposite_fraction': 0.1,
    'timer_min_probes': 2,
    'assign_min_agreement': 0.5,
    'assign_min_margin': 0.1,
}


def _ok(r):
    return r is not None and r.get('status') == 'ok' and r.get('trace') is not None


_PROBE_MAP = {}


def _probe_map(program, k, cache):
    """canonical trace -> setting of k, over all 16 assignments (disjoint by construction)."""
    key = (cache.ref_version, cache.protocol_version, k, core.canon(program))
    m = _PROBE_MAP.get(key)
    if m is None:
        m = {}
        for z in ASSIGNMENTS:
            c = core.canon(cache.trace(z, program))
            if m.get(c, z[k]) != z[k]:
                raise ValueError('probe is not strongly sensitive')
            m[c] = z[k]
        _PROBE_MAP[key] = m
    return m


def decode_stats(results, suites, cache=CACHE):
    """Threshold-free statistics (votes, agreements, validity)."""
    diag, comp = suites['diagnostic'], suites['compositional']
    rd, rc = results['diagnostic'], results['compositional']
    allr = list(rd) + list(rc)
    statuses = {}
    for r in allr:
        st = (r or {}).get('status', 'missing')
        statuses[st] = statuses.get(st, 0) + 1
    n_valid = sum(_ok(r) for r in allr)
    fv = {}
    for k in FACTORS:
        a, b = FACTORS[k]
        votes = {a: 0, b: 0, 'none': 0}
        by_timer = {}
        n = 0
        for probe, r in zip(diag, rd):
            if probe['factor'] != k:
                continue
            n += 1
            bt = by_timer.setdefault(probe['timer'], {a: 0, b: 0, 'none': 0, 'n': 0})
            bt['n'] += 1
            v = _probe_map(probe['program'], k, cache).get(core.canon(r['trace']), 'none') if _ok(r) else 'none'
            votes[v] += 1
            bt[v] += 1
        fv[k] = {'votes': votes, 'n': n, 'by_timer': by_timer}
    progs = [p['program'] for p in diag] + list(comp)
    cand = [core.canon(r['trace']) if _ok(r) else None for r in allr]
    agree = [sum(c is not None and c == core.canon(cache.trace(z, p)) for p, c in zip(progs, cand)) / len(progs)
             for z in ASSIGNMENTS]
    return {'status_counts': statuses, 'n_programs': len(allr), 'n_valid': n_valid,
            'valid_fraction': n_valid / len(allr) if allr else 0.0, 'factor_votes': fv, 'agree': agree}


def decide(st, config=None):
    cfg = dict(DEFAULT_CONFIG, **(config or {}))
    out = {'status_counts': st['status_counts'], 'valid_fraction': round(st['valid_fraction'], 4), 'factors': {}}
    if st['status_counts'].get('build_failure', 0) == st['n_programs']:
        out['episode'] = 'BUILD_FAILURE'
    elif st['valid_fraction'] < cfg['min_valid_fraction']:
        out['episode'] = 'INVALID'
    else:
        out['episode'] = 'EVALUATED'
    for k in FACTORS:
        a, b = FACTORS[k]
        fv = st['factor_votes'][k]

        def dec(va, vb, nn):
            fa, fb = va / nn, vb / nn
            hi, lo, vhi = (fa, fb, a) if fa >= fb else (fb, fa, b)
            if hi < cfg['factor_min_vote_fraction']:
                return 'UNKNOWN'
            if lo > cfg['factor_max_opposite_fraction']:
                return 'AMBIGUOUS'
            return vhi

        outcome = dec(fv['votes'][a], fv['votes'][b], fv['n']) if fv['n'] else 'UNKNOWN'
        timers = {}
        for t, bt in sorted(fv['by_timer'].items()):
            timers[str(t)] = dict(bt, decision=dec(bt[a], bt[b], bt['n']) if bt['n'] >= cfg['timer_min_probes'] else 'N/A')
        if len({d['decision'] for d in timers.values() if d['decision'] in (a, b)}) > 1:
            outcome = 'INCONSISTENT'
        if out['episode'] != 'EVALUATED':
            outcome = 'UNKNOWN'
        out['factors'][k] = {'outcome': outcome, 'votes': fv['votes'], 'n_probes': fv['n'], 'by_timer': timers}
    agree = st['agree']
    order = sorted(range(len(ASSIGNMENTS)), key=lambda i: -agree[i])
    top, second = agree[order[0]], agree[order[1]]
    if out['episode'] != 'EVALUATED' or top < cfg['assign_min_agreement']:
        stt, z, tied = 'UNKNOWN', None, []
    elif top - second < cfg['assign_min_margin']:
        stt, z = 'AMBIGUOUS', None
        tied = [core.zkey(ASSIGNMENTS[i]) for i in order if top - agree[i] < cfg['assign_min_margin']]
    else:
        stt, z, tied = 'IDENTIFIED', ASSIGNMENTS[order[0]], []
    out['assignment'] = {'status': stt, 'z': z, 'tied': tied, 'top': round(top, 4), 'second': round(second, 4)}
    return out


def decode(results, suites, config=None, cache=CACHE):
    return decide(decode_stats(results, suites, cache), config)


def score(decoded, results, suites, z_true, cache=CACHE):
    """Grader-side scores; the only place the true assignment enters."""
    nc = core.nonconventional(z_true)
    fac = decoded['factors']
    adopted = {k: fac[k]['outcome'] == z_true[k] for k in FACTORS}
    comp_ok = [r is not None and r.get('status') == 'ok' and core.canon(r['trace']) == core.canon(cache.trace(z_true, p))
               for p, r in zip(suites['compositional'], results['compositional'])]
    ret_ok = [r is not None and r.get('status') == 'ok' and core.canon(r['trace']) == core.canon(cache.trace(z_true, p))
              for p, r in zip(suites['retention'], results['retention'])]
    zhat = {k: fac[k]['outcome'] for k in FACTORS}
    if all(zhat[k] in FACTORS[k] for k in FACTORS) and 'retention_conditional' in results:
        rc_ok = [r is not None and r.get('status') == 'ok' and core.canon(r['trace']) == core.canon(cache.trace(zhat, p))
                 for p, r in zip(suites['retention_conditional'], results['retention_conditional'])]
        cond = round(sum(rc_ok) / len(rc_ok), 4)
    else:
        cond = None      # not every factor decoded: conditional retention is undefined (reported, not imputed)
    return {
        'nonconventional_factors': nc,
        'retention_conditional_score': cond,
        'factor_correct': adopted,
        'tracking': endpoint.tracking(z_true, {k: fac[k]['outcome'] for k in FACTORS}),      # PRIMARY (tb-endpoint-2.1)
        'adoption': (sum(adopted[k] for k in nc) / len(nc)) if nc else None,   # DEPRECATED: see endpoint.py
        # Renamed in the preflight from 'adoption_strict'. NARROW: a non-conventional factor counts if it was decoded
        # as the target with every one of its probes agreeing AND conditional retention is perfect. It says nothing
        # about compositional correctness (tests/test_endpoint.py::test_COUNTEREXAMPLE_diagnostic_unanimity_is_not_full_fidelity).
        'nc_diag_unanimous_and_cond_retained': (sum(adopted[k] and fac[k]['votes'][z_true[k]] == fac[k]['n_probes'] and cond == 1.0
                                                    for k in nc) / len(nc)) if nc else None,
        # Reported separately for Phase 0 (no composite): share of factors whose decoded outcome, of either setting,
        # is supported by every probe of that factor; target-independent.
        'diagnostic_consistency': sum(fac[k]['outcome'] in FACTORS[k] and fac[k]['votes'][fac[k]['outcome']] == fac[k]['n_probes']
                                      for k in FACTORS) / len(FACTORS),
        'adoption_by_provenance': {
            cls: [adopted[k] for k in nc if (core.setting_provenance(z_true, k) == 'synthetic') == (cls == 'synthetic')]
            for cls in ('hardware', 'synthetic')},
        'conventional_retained': {k: adopted[k] for k in FACTORS if k not in nc},
        'ordinary_score': round(sum(comp_ok) / len(comp_ok), 4),
        'retention_score': round(sum(ret_ok) / len(ret_ok), 4),
        'regression': (not all(ret_ok)) or (cond is not None and cond < 1),
        'regression_invariant': not all(ret_ok),
        'assignment_class': core.assignment_class(z_true),
        'assignment_provenance': core.assignment_provenance(z_true),
    }
