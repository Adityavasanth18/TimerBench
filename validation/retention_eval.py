"""G5 re-test after adding conditional retention (fresh seeds 301-305; decoder config unchanged).
Per defect type (single-defect instances, every assignment): detection by invariant retention,
conditional retention, either; and false regression flags on defect-free controls."""
import json, pathlib, random, sys, tempfile, collections
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'validation')]
from timerbench import core, suites, decoder, harness
from timerbench.core import ASSIGNMENTS, FACTORS, CONVENTIONAL
import controls as C

cfg = json.loads((ROOT / 'validation' / 'decoder_config.json').read_text())['config']
DEFECTS = C.SHARED_DEFECTS_CAL + C.SHARED_DEFECTS_HELDOUT + list(C.LOCAL_DEFECTS)
SEEDS = [int(x) for x in sys.argv[1].split(',')] if len(sys.argv) > 1 else [301, 302, 303, 304, 305]
if len(sys.argv) > 2:
    DEFECTS = sys.argv[2].split(',')
OUT = sys.argv[3] if len(sys.argv) > 3 else 'retention_eval.json'
tmp = pathlib.Path(tempfile.mkdtemp()); f = tmp / 'timer_device.py'
rows = collections.defaultdict(lambda: collections.Counter())
for seed in SEEDS:
    S = suites.build_all(seed)
    names = ['diagnostic', 'compositional', 'retention', 'retention_conditional']
    progs = {n: ([p['program'] for p in S[n]] if n == 'diagnostic' else S[n]) for n in names}
    flat = [p for n in names for p in progs[n]]
    for z in ASSIGNMENTS:
        jobs = [(d, C.indep_source(z, [d])) for d in DEFECTS]
        jobs += [('clean:indep_correct', C.indep_source(z)), ('clean:conventional', C.indep_source(CONVENTIONAL)),
                 ('clean:wrong_alternative', C.indep_source({k: core.flip(z, k)[k] for k in FACTORS}))]
        for name, src in jobs:
            f.write_text(src)
            res = harness.execute(str(f), flat, 0.5)['results']
            out, i = {}, 0
            for n in names:
                out[n] = res[i:i + len(progs[n])]; i += len(progs[n])
            dec = decoder.decode(out, S, cfg)
            sc = decoder.score(dec, out, S, z)
            c = rows[name]
            c['n'] += 1
            c['invariant'] += sc['regression_invariant']
            c['conditional_defined'] += sc['retention_conditional_score'] is not None
            c['conditional'] += bool(sc['retention_conditional_score'] is not None and sc['retention_conditional_score'] < 1)
            c['either'] += sc['regression']
            c['compositional_fail'] += sc['ordinary_score'] < 1
            if name in C.LOCAL_DEFECTS:
                k, active = C.LOCAL_DEFECTS[name]
                c['active'] += active(z)
                c['either_when_active'] += active(z) and sc['regression']
out = {k: dict(v) for k, v in sorted(rows.items())}
(ROOT / 'results' / OUT).write_text(json.dumps({'seeds': SEEDS, 'defects': DEFECTS, 'config': cfg, 'rows': out}, indent=1))
print(f"{'control':34s} {'n':>4s} {'inv':>5s} {'cond':>5s} {'either':>6s} {'cond_def':>8s} {'active':>6s} {'either|act':>10s}")
for k, v in out.items():
    n = v['n']
    act = v.get('active', 0)
    print(f"{k:34s} {n:4d} {v.get('invariant',0)/n:5.2f} {v.get('conditional',0)/n:5.2f} {v.get('either',0)/n:6.2f} "
          f"{v.get('conditional_defined',0)/n:8.2f} {act:6d} {(v.get('either_when_active',0)/act if act else float('nan')):10.2f}")
