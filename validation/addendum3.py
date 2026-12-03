"""Addendum 3 runner (docs/CALIBRATION_PROTOCOL_ADDENDUM_3.md)."""
import collections, json, multiprocessing as mp, pathlib, random, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'validation')]
from timerbench import core, suites, decoder, harness
import controls as C
CFG = json.loads((ROOT / 'validation/decoder_config.json').read_text())['config']


def run_seed(seed):
    S = suites.build_all(seed)
    names = ['diagnostic', 'compositional', 'retention', 'retention_conditional']
    progs = {n: ([p['program'] for p in S[n]] if n == 'diagnostic' else S[n]) for n in names}
    flat = [p for n in names for p in progs[n]]
    f = pathlib.Path(tempfile.mkdtemp()) / 'timer_device.py'
    rows = []
    for fam in ('reference_core', 'indep_correct'):
        for z in core.ASSIGNMENTS:
            src, _ = C.build(fam, z, random.Random(0), [])
            if src is None:
                r = [{'status': 'ok', 'trace': core.run_reference(z, p)} for p in flat]
            else:
                f.write_text(src); r = harness.execute(str(f), flat, 0.5)['results']
            res, i = {}, 0
            for n in names:
                res[n] = r[i:i + len(progs[n])]; i += len(progs[n])
            sc = decoder.score(decoder.decode(res, S, CFG), res, S, z)
            rows.append({'seed': seed, 'family': fam, 'z': core.zkey(z), 'status_counts': dict(collections.Counter(x['status'] for x in r)),
                         'regression': sc['regression'], 'adoption_strict': sc['nc_diag_unanimous_and_cond_retained'], 'T': sc['tracking']['T']})
    return rows


if __name__ == '__main__':
    load = [subprocess.Popen([sys.executable, '-c', 'while True: pass']) for _ in range(3)]
    try:
        with mp.Pool(2) as p:
            rows = [r for c in p.map(run_seed, [511, 512, 513, 514, 515]) for r in c]
    finally:
        for q in load:
            q.kill()
    s = {'n': len(rows), 'non_ok_statuses': sum(sum(v for k, v in r['status_counts'].items() if k != 'ok') for r in rows),
         'regression_flags': sum(r['regression'] for r in rows), 'strict_not_1': sum(r['adoption_strict'] not in (1.0, None) for r in rows),
         'T_not_1': sum(r['T'] != 1.0 for r in rows)}
    s['G8'] = all(v == 0 for k, v in s.items() if k != 'n')
    (ROOT / 'results/addendum3.json').write_text(json.dumps({'summary': s, 'rows': rows}, indent=1))
    print(json.dumps(s, indent=1))
