"""Source of the sample-size simulations (power_primary_v11.json, power_named_vs_D_v11.json). No model calls.

Reproduce (from the package folder):
    python validation/power_v11.py --out-dir /tmp/power_repro
    python -c "import json;[print(f, json.load(open('validation/'+f))==json.load(open('/tmp/power_repro/'+f))) for f in ('power_primary_v11.json','power_named_vs_D_v11.json')]"

Outcome model (assumptions, not measurements): each non-conventional factor is CORRECT with probability
expit(logit(0.85) + u_b), u_b ~ N(0, 0.5^2) shared by a block's arms, otherwise REVERSION; 5% of factors are
undecodable (s = 0). In SKIP only, the named factor's probability of being CORRECT falls by delta. Signed adherence
s: CORRECT +1, REVERSION -1, undecodable 0. Block contrast: D(SKIP) - D(CHECK) (D = s_named - s_unnamed) or the
named contrast (s_named(SKIP) - s_named(CHECK)) / 2. Test: two-sided sign-flip at alpha 0.05; exact over all 2^16
patterns for 16 blocks, Monte Carlo with 4,000 patterns otherwise. 1,000 simulated studies per cell.
Part 1 uses numpy default_rng(20261205); part 2 uses default_rng(20261206).
"""
import argparse
import itertools
import json
import pathlib

import numpy as np

F16 = np.array(list(itertools.product([-1.0, 1.0], repeat=16)))


def lg(p):
    return np.log(p / (1 - p))


def ex(x):
    return 1 / (1 + np.exp(-x))


def make(rng):
    def p_signflip(d):
        n = len(d)
        F = F16 if n == 16 else np.where(rng.random((4000, n)) < 0.5, -1.0, 1.0)
        return float(np.mean(np.abs(F @ d) / n >= abs(d.mean()) - 1e-12))

    def s_draw(p, undec, n):
        u = rng.random(n)
        return np.where(u < undec, 0, np.where(u < undec + p * (1 - undec), 1, -1))
    return p_signflip, s_draw


def part1():
    rng = np.random.default_rng(20261205)
    p_signflip, s_draw = make(rng)

    def sim(n_rep, delta, base=0.85, undec=0.05, sd_block=0.5, reps=1000):
        rej = 0
        for _ in range(reps):
            n = 16 * n_rep
            pb = ex(lg(base) + rng.normal(0, sd_block, n))
            D_skip = s_draw(np.clip(pb - delta, 0, 1), undec, n) - s_draw(pb, undec, n)
            D_check = s_draw(pb, undec, n) - s_draw(pb, undec, n)
            rej += p_signflip((D_skip - D_check).astype(float)) <= 0.05
        return rej / reps
    res = {f'blocks={16 * k},delta={d}': sim(k, d) for k in (1, 2, 3, 4) for d in (0.10, 0.20, 0.30, 0.40)}
    return {'assumptions': {'base_correct_nonconv': 0.85, 'undecodable': 0.05, 'block_logit_sd': 0.5,
                            'effect': 'drop in P(correct) of the named non-conventional factor in SKIP only',
                            'test': 'exact sign-flip (16 blocks), Monte Carlo 4000 patterns otherwise', 'alpha': 0.05,
                            'reps': 1000, 'seed': 20261205},
            'power': res}


def part2():
    rng = np.random.default_rng(20261206)
    p_signflip, s_draw = make(rng)

    def sim(n_rep, delta, base=0.85, undec=0.05, sd_block=0.5, reps=1000):
        rejD = rejN = 0
        for _ in range(reps):
            n = 16 * n_rep
            pb = ex(lg(base) + rng.normal(0, sd_block, n))
            sk_named, sk_un = s_draw(np.clip(pb - delta, 0, 1), undec, n), s_draw(pb, undec, n)
            ch_named, ch_un = s_draw(pb, undec, n), s_draw(pb, undec, n)
            rejD += p_signflip(((sk_named - sk_un) - (ch_named - ch_un)).astype(float)) <= 0.05
            rejN += p_signflip(((sk_named - ch_named) / 2).astype(float)) <= 0.05
        return rejD / reps, rejN / reps
    out = {}
    for k in (1, 2, 3, 4, 6, 8):
        for d in (0.10, 0.20, 0.30):
            a, b = sim(k, d)
            out[f'blocks={16 * k},delta={d}'] = {'D_contrast': a, 'named_contrast': b}
    return {'assumptions': 'as power_primary_v11.json; seed 20261206', 'power': out}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out-dir', default=str(pathlib.Path(__file__).parent))
    o = pathlib.Path(ap.parse_args().out_dir)
    o.mkdir(parents=True, exist_ok=True)
    json.dump(part1(), open(o / 'power_primary_v11.json', 'w'), indent=1)
    json.dump(part2(), open(o / 'power_named_vs_D_v11.json', 'w'), indent=1)
    print('wrote', o)
