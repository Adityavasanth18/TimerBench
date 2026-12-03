"""Which null does the Phase 1 sign-flip test identify? (Preflight item 4.) Exact code; seeded; writes CSVs.

Design facts used (tb-env-2.2): within each complementary pair the orientation (which member gets z, which gets
its complement) is a fair coin, independent of everything else. Per factor t(complement z_k, d) = -t(z_k, d), so
swapping a pair's orientation while holding both episodes' decoded outcomes fixed maps its score s to -s.

  H0_sharp: for every episode, the decoded outcome would have been the same under the other orientation (no
            episode responds to its target). The randomisation distribution of the mean pair score is then the
            2^n sign flips: the test is EXACT by design.
  H0_weak : the mean pair score is 0 but episodes may respond, in either direction. The sign-flip test is NOT
            valid for this null (reviewer counterexample below).

Usage: python3 -I validation/stats_nulls.py OUTDIR
"""
import itertools
import sys

import numpy as np
import pandas as pd
from scipy import stats

OUT = sys.argv[1] if len(sys.argv) > 1 else '.'
rng = np.random.default_rng(424242)
N_PAIRS = 8
SIGNS = np.array(list(itertools.product([1, -1], repeat=N_PAIRS)))


def signflip_p(x):
    return float(np.mean((SIGNS * x).mean(axis=1) >= x.mean() - 1e-12))


def t_lower(x, alpha=0.05):
    sd = x.std(ddof=1)
    return -np.inf if sd == 0 else x.mean() - stats.t.ppf(1 - alpha, len(x) - 1) * sd / np.sqrt(len(x))


def episode_T(z, d, abst_mask):
    t = np.where(d == z, 1.0, -1.0)
    t[abst_mask] = 0.0
    return t.mean()


def pair_scores(policy, n=N_PAIRS):
    """policy(z, rng) -> decoded vector in {0,1}^4 (or -1 for abstain). Orientation is randomised."""
    out = []
    for _ in range(n):
        z = rng.integers(0, 2, 4)
        if rng.random() < 0.5:
            z = 1 - z
        d1, d2 = policy(z, rng), policy(1 - z, rng)
        out.append((episode_T(z, np.abs(d1), d1 < 0) + episode_T(1 - z, np.abs(d2), d2 < 0)) / 2)
    return np.array(out)


POLICIES = {   # target-independent stochastic policies (sharp null true)
    'random constant per episode': lambda z, r: r.integers(0, 2, 4),
    'conventional default w.p. 0.8 else random': lambda z, r: np.where(r.random(4) < 0.8, 0, r.integers(0, 2, 4)),
    'random with 30% abstention': lambda z, r: np.where(r.random(4) < 0.3, -1, r.integers(0, 2, 4)),
}


def reviewer_weak_null():
    return np.where(rng.random(N_PAIRS) < 0.8, 0.125, -0.5)       # mean 0.8*0.125 - 0.2*0.5 = 0


REPS = 20000
rows = []
for name, pol in POLICIES.items():
    ps = [pair_scores(pol) for _ in range(REPS)]
    rows.append(dict(scenario=name, null='sharp (true)', reject_signflip=np.mean([signflip_p(x) < 0.05 for x in ps]),
                     t_lower_gt0=np.mean([t_lower(x) > 0 for x in ps]), mean_pair_score=np.mean([x.mean() for x in ps])))
ws = [reviewer_weak_null() for _ in range(REPS)]
rows.append(dict(scenario='reviewer: +0.125 w.p. 0.8, -0.5 w.p. 0.2', null='weak (true); sharp false',
                 reject_signflip=np.mean([signflip_p(x) < 0.05 for x in ws]),
                 t_lower_gt0=np.mean([t_lower(x) > 0 for x in ws]), mean_pair_score=np.mean([x.mean() for x in ws])))
df = pd.DataFrame(rows)
df.to_csv(f'{OUT}/stats_nulls.csv', index=False)
print(df.to_string(index=False))
print('P(all 8 pairs positive) under the reviewer distribution:', round(0.8 ** 8, 4), '-> one-sided sign-flip p =', 1 / 256)
