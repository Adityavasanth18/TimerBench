"""Addendum 2 runner (docs/CALIBRATION_PROTOCOL_ADDENDUM_2.md)."""
import hashlib, json, multiprocessing as mp, pathlib, random, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'validation')]
from timerbench import core, suites, decoder, harness
from timerbench.core import ASSIGNMENTS, FACTORS
import controls as C
FAMS = ['reference_core', 'indep_correct', 'adopt_regress', 'adopt_regress_heldout', 'defect_combo', 'defect_combo_heldout', 'per_timer_single']
rec = (ROOT / 'results' / 'addendum2_protocol.sha256').read_text().split()
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()  # noqa: E731
assert rec[0] == sha(ROOT / 'docs/CALIBRATION_PROTOCOL_ADDENDUM_2.md') and rec[2] == sha(ROOT / 'validation/decoder_config.json')
CFG = json.loads((ROOT / 'validation/decoder_config.json').read_text())['config']


def run_seed(seed):
    S = suites.build_all(seed)
    names = ['diagnostic', 'compositional', 'retention', 'retention_conditional']
    progs = {n: ([p['program'] for p in S[n]] if n == 'diagnostic' else S[n]) for n in names}
    flat = [p for n in names for p in progs[n]]
    f = pathlib.Path(tempfile.mkdtemp()) / 'timer_device.py'
    out = []
    for fam in FAMS:
        for z in ASSIGNMENTS:
            src, truth = C.build(fam, z, random.Random(f'{fam}-{seed}-{core.zkey(z)}'), [])
            if src is None:
                r = [{'status': 'ok', 'trace': core.run_reference(z, p)} for p in flat]
            else:
                f.write_text(src); r = harness.execute(str(f), flat, 0.5)['results']
            res, i = {}, 0
            for n in names:
                res[n] = r[i:i + len(progs[n])]; i += len(progs[n])
            d = decoder.decode(res, S, CFG); sc = decoder.score(d, res, S, z)
            strict_false = 0
            for k in core.nonconventional(z):
                fk = d['factors'][k]
                credited = fk['outcome'] == z[k] and fk['votes'][z[k]] == fk['n_probes'] and sc['retention_conditional_score'] == 1.0
                strict_false += credited and not (truth[k][0] == 'def' and truth[k][1] == z[k])
            out.append({'seed': seed, 'family': fam, 'z': core.zkey(z), 'strict_false': int(strict_false),
                        'adoption_strict': sc['nc_diag_unanimous_and_cond_retained'], 'regression': sc['regression'], 'T': sc['tracking']['T']})
    return out


if __name__ == '__main__':
    with mp.Pool(2) as p:
        rows = [r for c in p.map(run_seed, [501, 502, 503, 504, 505]) for r in c]
    reg = [r['regression'] for r in rows if r['family'].startswith('adopt_regress')]
    clean = [r for r in rows if r['family'] in ('reference_core', 'indep_correct')]
    res = {'n': len(rows), 'strict_false_total': sum(r['strict_false'] for r in rows),
           'strict_false_by_family': {f: sum(r['strict_false'] for r in rows if r['family'] == f) for f in FAMS},
           'clean_strict_all_1': all(r['adoption_strict'] in (1.0, None) for r in clean),
           'clean_T_all_1': all(r['T'] == 1.0 for r in clean),
           'regression_detect_rate': sum(reg) / len(reg), 'false_regression_flags_clean': sum(r['regression'] for r in clean)}
    res['G7prime'] = res['strict_false_total'] == 0 and res['clean_strict_all_1']
    res['G5dprime'] = res['regression_detect_rate'] >= 0.9 and res['false_regression_flags_clean'] == 0
    (ROOT / 'results/addendum2.json').write_text(json.dumps({'summary': res, 'rows': rows}, indent=1))
    print(json.dumps(res, indent=1))
