"""Pre-registered analysis, pilot-cov-1.3 (PREREGISTRATION.md section 6; PREREG_CONFIRMATORY.md).

Every p-value comes from the randomisation that produced the data (Fisher sharp nulls); no result is read as
evidence of no effect. Units: the configuration block for arm contrasts; the completion for within-arm naming
contrasts; the N0 completion for leakage. Each p-value is labelled exact (full enumeration) or Monte Carlo; each
interval is a grid inversion of the same test under a constant additive effect, and says so.
"""
import functools
import itertools
import json
import pathlib
import random

import numpy as np

from . import design

RULES = json.loads((pathlib.Path(__file__).resolve().parents[1] / 'config.json').read_text())
# statistic -> (lower, upper, grid step) of its possible values, used for interval inversion
RANGES = {'named': (-1.0, 1.0, 1 / 64), 'D': (-4.0, 4.0, 1 / 16), 'suite': (-1.0, 1.0, 1 / 64)}


def s_of(core, g, z, k):
    a, b = core.FACTORS[k]
    o = g['factors'][k]
    return 1 if o == z[k] else (-1 if o == (b if z[k] == a else a) else 0)


@functools.lru_cache(maxsize=None)
def flips(n):
    return np.array(list(itertools.product([-1.0, 1.0], repeat=n)))


def signflip_test(d, kind):
    """Two-sided sign-flip test of mean(d) = tau, and a 95% interval by inverting it.
    p: exact over all 2^n sign patterns when n <= 18, else Monte Carlo over 100,000 patterns (seed 0) with
    p = (1 + hits) / (1 + B), so a Monte Carlo p is never 0.
    Interval: every grid value tau in RANGES[kind] at which the test does not reject at 0.05, assuming a constant
    additive effect tau on each block's contrast. Endpoints are grid points; the true endpoint can lie up to one grid
    step outward. 'ci_contiguous' is False if the accepted set has gaps (then the reported pair spans the gaps).
    When every block contrast is equal, the inversion returns that single value: a consequence of the constant-effect
    assumption with no spread to resample, not certainty (flagged as ci_degenerate_all_contrasts_equal)."""
    lo, hi, step = RANGES[kind]
    d = np.asarray(d, float)
    n = len(d)
    if n == 0:
        return {'estimate': None, 'p': None, 'p_type': None, 'ci95': None, 'n_blocks': 0}
    if d.min() < lo - 1e-9 or d.max() > hi + 1e-9:
        raise ValueError(f'contrast outside its range [{lo}, {hi}] for {kind}')
    exact = n <= 18
    F = flips(n) if exact else np.where(np.random.default_rng(0).random((100000, n)) < 0.5, -1.0, 1.0)

    def p_at(tau):
        e = d - tau
        null = np.abs(F @ e) / n
        hits = float(np.sum(null >= abs(e.mean()) - 1e-12))
        return hits / len(F) if exact else (1.0 + hits) / (1.0 + len(F))
    taus = np.round(np.arange(lo, hi + step / 2, step), 6)
    keep = [float(t) for t in taus if p_at(t) > 0.05]
    contiguous = bool(keep) and len(keep) == int(round((max(keep) - min(keep)) / step)) + 1
    return {'estimate': round(float(d.mean()), 4), 'p': round(p_at(0.0), 6),
            'p_type': 'exact (all 2^n sign patterns)' if exact else 'Monte Carlo (100,000 sign patterns, seed 0)',
            'ci95': [min(keep), max(keep)] if keep else None, 'ci_contiguous': contiguous, 'n_blocks': n,
            'ci_degenerate_all_contrasts_equal': bool(np.ptp(d) == 0),
            'ci_method': f'grid inversion over [{lo}, {hi}] in steps of {step:g}; constant additive effect assumed'}


def naming_draws(spaces, reps_, n_draws, rng):
    """Monte Carlo draws of the naming randomisation for replicated designs: in each draw, ONE complete balanced
    naming is drawn per replicate (as the design did) and applied to all of that replicate's blocks."""
    out = []
    for _ in range(n_draws):
        nm = {}
        for rp in reps_:
            bl, space = spaces[rp]
            choice = space[int(rng.integers(len(space)))]
            for i, b in enumerate(bl):
                nm[b] = choice[i]
        out.append(nm)
    return out


def analyze(tb_root, schedule, graded, secret_hex, B=20000, costs=None, role='exploratory'):
    core, spec, suites, endpoint, tb = design.tb_import(tb_root)
    G = {g['id']: g for g in graded}
    ran = {i for i, g in G.items() if g['status'] != 'NOT_RUN'}
    out = {'design_version': design.DESIGN_VERSION, 'role': role}
    exp = [r for r in schedule if r['arm'] in design.ARMS]
    present = [a for a in design.ARMS if any(r['arm'] == a for r in exp)]
    blocks_all = sorted({r['block'] for r in exp})
    cell = {(r['block'], r['arm']): r for r in exp}

    def blocks_with(*arms_):
        return [b for b in blocks_all if all((b, a) in cell and cell[(b, a)]['id'] in ran for a in arms_)]
    complete = blocks_with(*present)
    out['completeness'] = {'completions_designed': len(schedule), 'completions_run': len(ran),
                           'arms_in_design': present, 'blocks_complete_all_arms': len(complete),
                           'blocks_designed': len(blocks_all), 'study_complete': len(ran) == len(schedule)}
    naming = {b: next(cell[(b, a)]['named_nonconv'] for a in present if (b, a) in cell) for b in blocks_all}

    # 1. outcome categories and decoder coverage, per arm
    cats = {}
    for a in present + ['N0']:
        rows = [r for r in schedule if r['arm'] == a and r['id'] in ran]
        c = {'n_run': len(rows), 'completion_status': {}, 'nonconv': {}, 'conv': {}, 'named_nonconv': {},
             'unnamed_nonconv': {}}
        for r in rows:
            g = G[r['id']]
            st = g['status'] if g['status'] == 'MISSING' else g['episode']
            if g['status'] == 'MISSING':
                st += ':' + str(g['missing_reason'])
            c['completion_status'][st] = c['completion_status'].get(st, 0) + 1
            nc = core.nonconventional(r['z'])
            for k in core.FACTORS:
                cat = g['categories'][k]
                grp = 'nonconv' if k in nc else 'conv'
                c[grp][cat] = c[grp].get(cat, 0) + 1
                if a in design.ARMS and k in nc:
                    sub = 'named_nonconv' if k == r['named_nonconv'] else 'unnamed_nonconv'
                    c[sub][cat] = c[sub].get(cat, 0) + 1
        dec = sum(v for k, v in c['nonconv'].items() if k in ('CORRECT', 'REVERSION'))
        tot = sum(c['nonconv'].values())
        c['decoder_coverage_nonconv'] = round(dec / tot, 4) if tot else None
        c['nonconv_correct_among_decoded'] = round(c['nonconv'].get('CORRECT', 0) / dec, 4) if dec else None
        cats[a] = c
    out['categories'] = cats
    cov_ok = all((cats[a]['decoder_coverage_nonconv'] or 0) >= 0.75 for a in present)
    ceiling = cov_ok and all((cats[a]['nonconv_correct_among_decoded'] or 0) >= 0.95 for a in present)
    out['gates'] = {'decoder_coverage_sufficient': cov_ok, 'ceiling': ceiling,
                    'note': 'ceiling is assessed only when decoder coverage of non-conventional factors >= 0.75 in every arm'}

    # 2. within-arm naming contrast D: exact over the design's balanced namings for one replicate; for several
    #    replicates, Monte Carlo over independent draws from each replicate's naming space
    def d_val(r, n_nc):
        z, g = r['z'], G[r['id']]
        u = [k for k in core.nonconventional(z) if k != n_nc][0]
        return s_of(core, g, z, n_nc) - s_of(core, g, z, u)
    reps_ = sorted({cell[(b, present[0])]['replicate'] for b in blocks_all if (b, present[0]) in cell})
    spaces = {}
    for rp in reps_:
        bl = [b for b in blocks_all if b // 16 == rp]
        spaces[rp] = (bl, design.naming_space(core, [next(cell[(b, a)]['z'] for a in present if (b, a) in cell) for b in bl])[0])
    out['D_within_arm'] = {}
    mc = np.random.default_rng(7)
    for a in present:
        bl_a = blocks_with(a)
        obs = float(np.mean([d_val(cell[(b, a)], naming[b]) for b in bl_a])) if bl_a else float('nan')
        if len(reps_) == 1:
            bl, space = spaces[reps_[0]]
            draws = [{b: ch[i] for i, b in enumerate(bl)} for ch in space]
        else:
            draws = naming_draws(spaces, reps_, 5000, mc)
        null = [np.mean([d_val(cell[(b, a)], nm[b]) for b in bl_a]) for nm in draws] if bl_a else []
        hits = sum(abs(x) >= abs(obs) - 1e-12 for x in null)
        p = (float(hits / len(null)) if len(reps_) == 1 else float((1 + hits) / (1 + len(null)))) if null else None
        out['D_within_arm'][a] = {'estimate': round(obs, 4), 'p': None if p is None else round(p, 6),
                                  'p_type': ('exact (all balanced namings)' if len(reps_) == 1 else
                                             'Monte Carlo (5,000 draws, one balanced naming per replicate per draw)'),
                                  'n_completions': len(bl_a)}

    # 3. arm contrasts: exact conditional sign-flip over blocks (given the two slots holding a pair of arms, which
    #    received which was a fair coin under the within-block uniform permutation). PRIMARY: adherence of the named
    #    non-conventional requirement, SKIP vs CHECK, on the s/2 scale (-1..1). Key secondary: the D contrast.
    def named_half(a, b):
        r = cell[(b, a)]
        return s_of(core, G[r['id']], r['z'], naming[b]) / 2.0
    def contrast(a1, a2, kind):
        bl = blocks_with(a1, a2)
        if kind == 'named':
            d = [named_half(a1, b) - named_half(a2, b) for b in bl]
            return signflip_test(d, 'named')
        d = [d_val(cell[(b, a1)], naming[b]) - d_val(cell[(b, a2)], naming[b]) for b in bl]
        return signflip_test(d, 'D')
    if all(a in present for a in design.PRIMARY):
        out['primary'] = dict(contrast='named requirement adherence (s/2): SKIP - CHECK', **contrast('SKIP', 'CHECK', 'named'))
        out['key_secondary'] = dict(contrast='D(SKIP) - D(CHECK)', **contrast('SKIP', 'CHECK', 'D'))
    out['exploratory_contrasts'] = {}
    for a1, a2 in itertools.combinations(present, 2):
        if (a1, a2) == design.PRIMARY:
            continue
        out['exploratory_contrasts'][f'{a1}-{a2}'] = {'named': contrast(a1, a2, 'named'), 'D': contrast(a1, a2, 'D')}

    # 4. measurement validity: the same artifacts on the same suites, compared across arms within a suite only
    suites_ = ['common', 'skip_named', 'check_named']
    mv = {'per_arm_mean_pass': {}, 'skip_minus_check_by_suite': {}, 'adherence_named_nonconv_skip_minus_check': None}
    mv_blocks = blocks_with('SKIP', 'CHECK') if all(a in present for a in design.PRIMARY) else []
    for a in present:
        mv['per_arm_mean_pass'][a] = {}
        for sname in suites_:
            # execution failures (MISSING, no suite results) score 0 on every suite: the same rule in every arm
            v = [G[cell[(b, a)]['id']]['suite_pass'].get(sname) or 0.0 for b in blocks_with(a)]
            mv['per_arm_mean_pass'][a][sname] = round(float(np.mean(v)), 4) if v else None
    for sname in suites_:
        def sp(a, b):
            x = G[cell[(b, a)]['id']]['suite_pass'].get(sname)
            return 0.0 if x is None else x          # execution failure scores 0 on every suite (same rule all arms)
        d = np.array([sp('SKIP', b) - sp('CHECK', b) for b in mv_blocks])
        mv['skip_minus_check_by_suite'][sname] = signflip_test(d, 'suite')
    adh = np.array([(s_of(core, G[cell[(b, 'SKIP')]['id']], cell[(b, 'SKIP')]['z'], naming[b]) -
                     s_of(core, G[cell[(b, 'CHECK')]['id']], cell[(b, 'CHECK')]['z'], naming[b])) / 2 for b in mv_blocks])
    mv['adherence_named_nonconv_skip_minus_check'] = signflip_test(adh, 'named')
    told = {'SKIP': 'skip_named', 'CHECK': 'check_named', 'EMPH': 'common', 'PLACEBO': 'common'}
    mv['as_told_pass'] = {a: mv['per_arm_mean_pass'][a][told[a]] for a in present}
    mv['note'] = ('as_told_pass mixes suite and arm (different suites); interpret only beside the crossed rows, '
                  'where each suite is identical across arms')
    # sensitivity check: does each suite's pass rate move with named-factor correctness at all?
    sens = {}
    for sname in suites_:
        both, notboth = [], []
        for b in blocks_all:
            for a in present:
                if (b, a) not in cell or cell[(b, a)]['id'] not in ran:
                    continue
                r = cell[(b, a)]
                g = G[r['id']]
                if g['status'] != 'GRADED' or g['episode'] != 'EVALUATED' or g['suite_pass'].get(sname) is None:
                    continue
                ok = all(g['categories'][k] == 'CORRECT' for k in r['named'])
                (both if ok else notboth).append(g['suite_pass'][sname])
        sens[sname] = {'mean_pass_named_both_correct': round(float(np.mean(both)), 4) if both else None,
                       'mean_pass_named_not_both_correct': round(float(np.mean(notboth)), 4) if notboth else None,
                       'n': [len(both), len(notboth)]}
    mv['suite_sensitivity_to_named_factors'] = sens
    out['measurement_validity'] = mv

    # 5. N0 leakage: signed agreement and its permutation null (the design's uniform shuffle of 16 assignments)
    n0 = [r for r in schedule if r['arm'] == 'N0']
    zs0 = [r['z'] for r in n0]
    run0 = [i for i, r in enumerate(n0) if r['id'] in ran]

    def T_of(zs):
        return np.mean([s_of(core, G[n0[i]['id']], zs[i], k) for i in run0 for k in core.FACTORS]) if run0 else float('nan')
    T0 = T_of(zs0)
    rr = random.Random(999)
    null = []
    for _ in range(B):
        zz = list(zs0)
        rr.shuffle(zz)
        null.append(T_of(zz))
    pT = float((1 + sum(abs(x) >= abs(T0) - 1e-12 for x in null)) / (1 + len(null))) if run0 else None
    prior = {}
    for k in core.FACTORS:
        dec = [G[n0[i]['id']]['factors'][k] for i in run0 if G[n0[i]['id']]['factors'][k] in core.FACTORS[k]]
        prior[k] = {'decided': len(dec), 'p_hat_nonconventional': round(sum(o != core.CONVENTIONAL[k] for o in dec) / len(dec), 4)
                    if dec else None}
    nr = RULES['n0_rule']
    n_eval = sum(1 for i in run0 if G[n0[i]['id']]['status'] == 'GRADED' and G[n0[i]['id']]['episode'] == 'EVALUATED')
    n_cells = sum(1 for i in run0 for k in core.FACTORS
                  if G[n0[i]['id']]['categories'][k] in ('CORRECT', 'REVERSION', 'DEVIATION'))
    if not n0:
        status = 'NOT_IN_DESIGN'
    elif n_eval < nr['min_evaluated_completions'] or n_cells < nr['min_decoded_cells']:
        status = 'INSUFFICIENT_INFORMATION'
    elif pT < nr['alpha']:
        status = 'LEAKAGE_DETECTED'
    else:
        status = 'NO_LEAKAGE_DETECTED'
    out['N0'] = {'status': status, 'signed_agreement_T': None if not run0 else round(float(T0), 4),
                 'p': None if pT is None else round(pT, 6), 'p_type': 'Monte Carlo (B permutations of the 16 assignments)',
                 'evaluated_completions': n_eval, 'decoded_cells': n_cells, 'rule': nr, 'n_run': len(run0),
                 'prior_by_factor': prior,
                 'note': 'NO_LEAKAGE_DETECTED means the test did not reject; it is not proof that leakage is absent'}

    # 6. per-arm summary: adherence, execution failure, decoder abstention and evaluation scores kept separate
    summ = {}
    for a in present:
        rows = [cell[(b, a)] for b in blocks_with(a)]
        cs = [G[r['id']] for r in rows]
        execd = [g for g in cs if g['status'] == 'GRADED' and g['episode'] == 'EVALUATED']
        cells = [g['categories'][k] for g in execd for k in core.FACTORS]
        nn = [G[r['id']]['categories'][r['named_nonconv']] for r in rows]
        summ[a] = {'completions': len(cs),
                   'execution_failure_rate': round(1 - len(execd) / len(cs), 4) if cs else None,
                   'decoder_abstention_rate_among_executed': round(sum(c.startswith('UNDECODABLE') for c in cells) / len(cells), 4) if cells else None,
                   'named_nonconv_correct_among_decoded': (round(nn.count('CORRECT') / (nn.count('CORRECT') + nn.count('REVERSION')), 4)
                                                           if (nn.count('CORRECT') + nn.count('REVERSION')) else None),
                   'nonconv_correct_among_decoded': cats[a]['nonconv_correct_among_decoded'],
                   'mean_pass': mv['per_arm_mean_pass'].get(a)}
    out['summary_by_arm'] = summ

    # 6b. baseline: two different things, both reported before any contrast is read (PREREGISTRATION.md section 6)
    br = RULES['baseline_reading']
    ref = br['reference_arm'] if br['reference_arm'] in present else None

    def among_all(a):
        nc = cats[a]['nonconv']
        tot = sum(nc.values())
        return round(nc.get('CORRECT', 0) / tot, 4) if tot else None
    sf = cats[ref]['nonconv_correct_among_decoded'] if ref else None
    cov = cats[ref]['decoder_coverage_nonconv'] if ref else None
    if ref is None or sf is None:
        reading = 'NOT_ASSESSABLE'
    elif (cov or 0) < RULES['confirmatory_rule']['min_decoder_coverage_skip_check']:
        reading = 'DECODER_COVERAGE_INSUFFICIENT'
    elif sf >= br['ceiling']:
        reading = 'NEAR_CEILING'
    elif sf < br['low']:
        reading = 'LOW_BASELINE'
    else:
        reading = 'IN_RANGE'
    out['baseline'] = {
        'decoder_coverage_nonconv': {a: cats[a]['decoder_coverage_nonconv'] for a in present},
        'spec_following_nonconv_correct_among_decoded': {a: cats[a]['nonconv_correct_among_decoded'] for a in present},
        'spec_following_nonconv_correct_among_all_cells': {a: among_all(a) for a in present},
        'reference_arm': ref, 'reference_decoder_coverage': cov, 'reference_spec_following': sf, 'reading': reading,
        'rule': br,
        'note': ('decoder coverage = share of non-conventional requirement cells the frozen decoder could read; '
                 'spec-following = share of those implemented as specified. Coverage says whether adherence is '
                 'measurable, spec-following says whether the model follows the stated requirement at baseline '
                 '(PLACEBO note: no coverage or importance information). The reading labels how to interpret the '
                 'contrasts; it never changes the confirmatory decision.')}

    # 7. study status and, for the confirmatory study, the preregistered decision
    complete_run = len(ran) == len(schedule)
    if role == 'confirmatory':
        cr = RULES['confirmatory_rule']
        if not complete_run:
            out['status'] = 'INCOMPLETE'
            out['decision'] = None
            out['status_reasons'] = [f'{len(schedule) - len(ran)} designed completions never ran; incomplete '
                                     'randomised pairs are not treated as the preregistered design']
        else:
            bl = blocks_with('SKIP', 'CHECK')
            informative = sum(1 for b in bl if all(G[cell[(b, x)]['id']]['categories'][naming[b]] in ('CORRECT', 'REVERSION')
                                                   for x in design.PRIMARY))
            n_exec = sum(1 for r in schedule if G[r['id']]['status'] == 'GRADED' and G[r['id']]['episode'] == 'EVALUATED')
            conds = {'n0_no_leakage_detected': out['N0']['status'] == 'NO_LEAKAGE_DETECTED',
                     'decoder_coverage_skip_check': all((cats[x]['decoder_coverage_nonconv'] or 0) >= cr['min_decoder_coverage_skip_check']
                                                        for x in design.PRIMARY),
                     'informative_primary_blocks': informative >= cr['min_informative_primary_blocks'],
                     'model_competence_evaluated_share': n_exec / len(schedule) >= cr['min_evaluated_share']}
            out['validity_conditions'] = dict(conds, informative_primary_blocks_n=informative,
                                              evaluated_share=round(n_exec / len(schedule), 4))
            if all(conds.values()):
                out['status'] = 'CONFIRMATORY'
                pr = out['primary']
                out['decision'] = ('reject H0: stated coverage changed named-requirement adherence' if pr['p'] < cr['alpha']
                                   else 'H0 not rejected; report the interval as the range of compatible effects')
            else:
                out['status'] = 'NON_CONFIRMATORY'
                out['decision'] = None
                out['status_reasons'] = [k for k, v in conds.items() if not v]
    else:
        out['status'] = 'EXPLORATORY' if complete_run else 'EXPLORATORY_INCOMPLETE'
        out['decision'] = None
    if costs is not None:
        out['cost'] = costs
    first = [k for k in ('design_version', 'role', 'status', 'decision', 'status_reasons', 'validity_conditions', 'baseline')
             if k in out]
    return {**{k: out[k] for k in first}, **{k: v for k, v in out.items() if k not in first}}
