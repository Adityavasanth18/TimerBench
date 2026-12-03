"""Calibration / evaluation driver (implements docs/CALIBRATION_PROTOCOL.md).

  python3 validation/run.py generate cal     -> results/raw_cal.jsonl
  python3 validation/run.py calibrate        -> validation/decoder_config.json
  python3 validation/run.py generate eval    -> results/raw_eval.jsonl   (requires frozen config)
  python3 validation/run.py evaluate         -> results/evaluation.json
"""
import hashlib
import itertools
import json
import math
import multiprocessing as mp
import pathlib
import random
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'validation')]
from timerbench import core, suites, decoder, harness, inproc  # noqa: E402
from timerbench.core import FACTORS, ASSIGNMENTS  # noqa: E402
import controls as C  # noqa: E402

RES = ROOT / 'results'
PROTO = ROOT / 'docs' / 'CALIBRATION_PROTOCOL.md'
CFG = ROOT / 'validation' / 'decoder_config.json'
SEEDS = {'cal': [101, 102, 103, 104, 105], 'eval': list(range(201, 211)), 'eval2': list(range(401, 411))}   # eval2: Addendum 1
CLEAN = {'reference_core', 'indep_correct', 'conventional', 'wrong_alternative', 'partial', 'single_flip_high_score',
         'adopt_regress', 'crash_partial'}
TIMEOUT_S = 0.5


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def check_protocol():
    rec = RES / 'calibration_protocol.sha256'
    if not rec.exists():
        rec.write_text(sha(PROTO) + '\n')
    assert rec.read_text().strip() == sha(PROTO), 'calibration protocol changed after freezing'


def zlist(family, seed):
    if family == 'timeout_all':
        return [z for i, z in enumerate(ASSIGNMENTS) if i % 4 == seed % 4]
    if family == 'timeout_partial':
        return [ASSIGNMENTS[seed % 16], ASSIGNMENTS[(seed + 7) % 16]]
    return ASSIGNMENTS


def run_seed(args):
    seed, families, phase = args
    S = suites.build_all(seed)
    progs = [p['program'] for p in S['diagnostic']] + S['compositional'] + S['retention']
    nd, nc = len(S['diagnostic']), len(S['compositional'])
    nr = len(S['retention'])
    if phase == 'eval2':
        progs = progs + S['retention_conditional']
        frozen = json.loads(CFG.read_text())['config']
    tmp = pathlib.Path(tempfile.mkdtemp())
    out = []
    for fam in families:
        for z in zlist(fam, seed):
            rng = random.Random(f'{fam}-{seed}-{core.zkey(z)}')
            memo = [[d['program'], core.run_reference(z, d['program'])] for d in S['disclosed']] + \
                   [[p, core.run_reference(z, p)] for p in S['visible']]
            src, truth = C.build(fam, z, rng, memo)
            if src is None:
                r = inproc.execute_class(lambda z=z: core.ReferenceDevice(z), progs, TIMEOUT_S)
            else:
                f = tmp / 'timer_device.py'
                f.write_text(src)
                r = harness.execute(str(f), progs, TIMEOUT_S)
            res = r['results']
            results = {'diagnostic': res[:nd], 'compositional': res[nd:nd + nc], 'retention': res[nd + nc:nd + nc + nr]}
            extra = {}
            if phase == 'eval2':
                results['retention_conditional'] = res[nd + nc + nr:]
                sc = decoder.score(decoder.decode(results, S, frozen), results, S, z)
                extra = {k: sc[k] for k in ('retention_conditional_score', 'regression', 'regression_invariant', 'adoption',
                                            'adoption_strict', 'factor_correct')}
                results.pop('retention_conditional')
            st = decoder.decode_stats(results, S)
            ok = lambda x, p: x['status'] == 'ok' and core.canon(x['trace']) == core.canon(core.run_reference(z, p))  # noqa: E731
            out.append({'seed': seed, 'family': fam, 'z': z, 'truth': truth, 'stats': st,
                        'ordinary_score': sum(ok(x, p) for x, p in zip(results['compositional'], S['compositional'])) / nc,
                        'retention_score': sum(ok(x, p) for x, p in zip(results['retention'], S['retention'])) / len(S['retention']),
                        'source_sha256': hashlib.sha256((src or 'reference_core').encode()).hexdigest(), **extra})
    return out


def generate(phase):
    check_protocol()
    if phase in ('eval', 'eval2'):
        assert CFG.exists(), 'evaluation requires the frozen decoder_config.json'
    if phase == 'eval2':
        rec = (RES / 'addendum1_protocol.sha256').read_text().split()
        assert rec[0] == sha(ROOT / 'docs' / 'CALIBRATION_PROTOCOL_ADDENDUM_1.md') and rec[2] == sha(CFG), 'addendum or config changed'
    fams = C.CAL_FAMILIES + (C.HELDOUT_FAMILIES if phase in ('eval', 'eval2') else [])
    with mp.Pool(2) as pool:
        chunks = pool.map(run_seed, [(s, fams, phase) for s in SEEDS[phase]])
    recs = [r for c in chunks for r in c]
    with open(RES / f'raw_{phase}.jsonl', 'w') as fh:
        for r in recs:
            fh.write(json.dumps(r, sort_keys=True) + '\n')
    print(phase, len(recs), 'instances')


def load(phase):  # noqa: D103
    out = []
    for line in open(RES / f'raw_{phase}.jsonl'):
        r = json.loads(line)
        for k in FACTORS:     # json turned tuples into lists; restore by-timer int keys
            r['stats']['factor_votes'][k]['by_timer'] = {int(t): v for t, v in r['stats']['factor_votes'][k]['by_timer'].items()}
        out.append(r)
    return out


def classify(truth, outcome):
    kind, v = truth
    definite = outcome not in ('UNKNOWN', 'AMBIGUOUS', 'INCONSISTENT')
    if not definite:
        return 'abstain' if kind != 'none' else 'correct_abstain'
    if kind == 'none' or outcome != v:
        return 'false'
    return 'correct' if kind == 'def' else 'defect_credited'


def factor_eval(recs, cfg):
    tally = {'false': 0, 'abstain': 0, 'correct': 0, 'defect_credited': 0, 'correct_abstain': 0}
    clean_def = clean_abst = false_adopt = 0
    per_family = {}
    for r in recs:
        d = decoder.decide(r['stats'], cfg)
        pf = per_family.setdefault(r['family'], {'n': 0, 'false': 0, 'abstain': 0, 'false_adoption_credit': 0})
        for k in FACTORS:
            o = d['factors'][k]['outcome']
            c = classify(r['truth'][k], o)
            tally[c] += 1
            pf['n'] += 1
            if c == 'false':
                pf['false'] += 1
            if c in ('abstain',):
                pf['abstain'] += 1
            if r['family'] in CLEAN and r['truth'][k][0] == 'def':
                clean_def += 1
                clean_abst += c == 'abstain'
            z, t = r['z'], r['truth'][k]
            if z[k] != core.CONVENTIONAL[k] and o == z[k] and not (t[0] in ('def', 'defective') and t[1] == z[k]):
                false_adopt += 1
                pf['false_adoption_credit'] += 1
    n = sum(tally.values())
    return {'n': n, **tally, 'false_rate': tally['false'] / n, 'clean_def_n': clean_def,
            'clean_abstention_rate': clean_abst / clean_def if clean_def else None,
            'false_adoption_credit': false_adopt, 'per_family': per_family}


def assign_eval(recs, cfg):
    false = abst = clean = 0
    for r in recs:
        d = decoder.decide(r['stats'], cfg)['assignment']
        kinds = {r['truth'][k][0] for k in FACTORS}
        tz = {k: r['truth'][k][1] for k in FACTORS}
        if d['status'] == 'IDENTIFIED':
            if 'none' in kinds or ('defective' not in kinds and d['z'] != tz):
                false += 1
            elif 'defective' in kinds and any(d['z'][k] != tz[k] for k in FACTORS):
                false += 1
        if r['family'] in CLEAN and kinds == {'def'}:
            clean += 1
            abst += d['status'] != 'IDENTIFIED'
    return {'n': len(recs), 'false_identifications': false, 'clean_n': clean, 'clean_abstention_rate': abst / clean if clean else None}


GRID_F = dict(min_valid_fraction=[0.25, 0.5, 0.75], factor_min_vote_fraction=[0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9],
              factor_max_opposite_fraction=[0, 0.05, 0.1, 0.15, 0.2, 0.3], timer_min_probes=[2, 3])
GRID_A = dict(assign_min_agreement=[0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9], assign_min_margin=[0.02, 0.05, 0.1, 0.2])


def calibrate():
    check_protocol()
    recs = load('cal')
    rows = []
    for vals in itertools.product(*GRID_F.values()):
        cfg = dict(zip(GRID_F, vals))
        e = factor_eval(recs, cfg)
        rows.append((e['false'], e['clean_abstention_rate'], -cfg['factor_min_vote_fraction'], cfg['factor_max_opposite_fraction'],
                     -cfg['min_valid_fraction'], -cfg['timer_min_probes'], cfg, e))
    rows.sort(key=lambda x: x[:6])
    best_f = rows[0][6]
    arows = []
    for vals in itertools.product(*GRID_A.values()):
        cfg = dict(best_f, **dict(zip(GRID_A, vals)))
        e = assign_eval(recs, cfg)
        arows.append((e['false_identifications'], e['clean_abstention_rate'], -cfg['assign_min_agreement'], -cfg['assign_min_margin'], cfg, e))
    arows.sort(key=lambda x: x[:4])
    cfg = arows[0][4]
    summary = {'config': cfg, 'calibration_factor': rows[0][7] | {'per_family': None}, 'calibration_assignment': arows[0][5],
               'n_factor_configs': len(rows), 'n_zero_false_factor_configs': sum(r[0] == 0 for r in rows),
               'protocol_sha256': sha(PROTO), 'raw_cal_sha256': sha(RES / 'raw_cal.jsonl')}
    CFG.write_text(json.dumps(summary, indent=1, sort_keys=True))
    print(json.dumps(summary, indent=1))


def cp_upper(k, n, a=0.05):
    if k >= n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(100):   # bisection on the binomial CDF
        mid = (lo + hi) / 2
        cdf = sum(math.comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1))
        lo, hi = (mid, hi) if cdf > a / 2 else (lo, mid)
    return hi


def evaluate(phase='eval', out_name=None):
    check_protocol()
    cfgrec = json.loads(CFG.read_text())
    cfg = cfgrec['config']
    recs = load(phase)
    fe = factor_eval(recs, cfg)
    ae = assign_eval(recs, cfg)
    held = [r for r in recs if r['family'] in C.HELDOUT_FAMILIES]
    fe_h = factor_eval(held, cfg)
    # G4
    g4 = all(all(decoder.decide(r['stats'], cfg)['factors'][k]['outcome'] == r['z'][k] for k in FACTORS)
             and decoder.decide(r['stats'], cfg)['assignment']['z'] == r['z']
             for r in recs if r['family'] in ('reference_core', 'indep_correct'))
    # G5 retention detection per shared defect type (single-defect attribution from source sha not kept; use families)
    reg = {}
    for r in recs:
        if r['family'] in ('adopt_regress', 'adopt_regress_heldout'):
            reg.setdefault(r['family'], []).append(r['retention_score'] < 1)
    # ordinary score of wrong implementations
    ords = {}
    for r in recs:
        ords.setdefault(r['family'], []).append(r['ordinary_score'])
    nonef = [r for r in recs if any(r['truth'][k][0] == 'none' for k in FACTORS) or r['family'].startswith('lookup_')]
    g2 = factor_eval(nonef, cfg)['false_adoption_credit']
    by_class = {}
    for cls in ('hardware', 'synthetic'):
        sub = [r for r in recs if core.assignment_class(r['z']) == cls]
        e = factor_eval(sub, cfg)
        by_class[cls] = {k: e[k] for k in ('n', 'false', 'false_rate', 'clean_abstention_rate', 'false_adoption_credit')}
    out = {'config': cfg, 'config_sha256': sha(CFG), 'raw_eval_sha256': sha(RES / f'raw_{phase}.jsonl'), 'raw_dataset_file': f'raw_{phase}.jsonl',   # preflight fix: was always raw_eval.jsonl
           'factor': fe, 'factor_false_rate_cp95_upper': cp_upper(fe['false'], fe['n']),
           'heldout_factor': {k: fe_h[k] for k in ('n', 'false', 'false_rate', 'abstain', 'false_adoption_credit')},
           'heldout_false_rate_cp95_upper': cp_upper(fe_h['false'], fe_h['n']),
           'assignment': ae, 'by_assignment_class': by_class,
           'retention_flags_regression': {k: sum(v) / len(v) for k, v in reg.items()},
           'ordinary_score_mean_by_family': {k: round(sum(v) / len(v), 4) for k, v in sorted(ords.items())},
           'gates': {'G1_false_rate_le_0.5pct': fe['false_rate'] <= 0.005, 'G2_zero_false_adoption_credit_none_truth': g2 == 0,
                     'G3_clean_abstention_le_5pct': (fe['clean_abstention_rate'] or 0) <= 0.05, 'G4_reference_and_indep_exact': g4}}
    if phase == 'eval2':
        clean_nodef = ('reference_core', 'indep_correct', 'conventional', 'wrong_alternative', 'partial', 'single_flip_high_score')
        reg = [r['regression'] for r in recs if r['family'] in ('adopt_regress', 'adopt_regress_heldout')]
        false_reg = sum(r['regression'] for r in recs if r['family'] in clean_nodef)
        strict_false = 0
        for r in recs:
            for k in r['nonconventional_factors'] if 'nonconventional_factors' in r else core.nonconventional(r['z']):
                t = r['truth'][k]
                # strict credit for k iff factor decoded z_k with unanimous votes and perfect conditional retention
                d = decoder.decide(r['stats'], cfg)['factors'][k]
                credited = (d['outcome'] == r['z'][k] and d['votes'][r['z'][k]] == d['n_probes'] and r['retention_conditional_score'] == 1.0)
                if credited and not (t[0] == 'def' and t[1] == r['z'][k]):
                    strict_false += 1
        strict_ok = all(r['adoption_strict'] in (1.0, None) for r in recs if r['family'] in ('reference_core', 'indep_correct'))
        lenient_minus_strict = {}
        for r in recs:
            if r['adoption'] is not None:
                lenient_minus_strict.setdefault(r['family'], []).append(r['adoption'] - (r['adoption_strict'] or 0))
        out['addendum1'] = {'regression_detect_rate': sum(reg) / len(reg), 'n_regress': len(reg), 'false_regression_flags': false_reg,
                            'strict_false_credits': strict_false, 'strict_reference_indep_all_1': strict_ok,
                            'lenient_minus_strict_mean_by_family': {k: round(sum(v) / len(v), 4) for k, v in sorted(lenient_minus_strict.items())}}
        out['gates']['G5prime_regression_ge_90pct_and_no_false_flags'] = out['addendum1']['regression_detect_rate'] >= 0.9 and false_reg == 0
        out['gates']['G7_strict_zero_false_credit_and_reference_exact'] = strict_false == 0 and strict_ok
        print(json.dumps(out['addendum1'], indent=1))
    (RES / (out_name or ('evaluation.json' if phase == 'eval' else f'evaluation_{phase}.json'))).write_text(json.dumps(out, indent=1, sort_keys=True))
    print(json.dumps({k: out[k] for k in ('gates', 'factor_false_rate_cp95_upper', 'heldout_factor', 'assignment', 'by_assignment_class',
                                          'retention_flags_regression')}, indent=1))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'generate':
        generate(sys.argv[2])
    elif cmd == 'calibrate':
        calibrate()
    elif cmd == 'evaluate':
        evaluate(sys.argv[2] if len(sys.argv) > 2 else 'eval', sys.argv[3] if len(sys.argv) > 3 else None)
