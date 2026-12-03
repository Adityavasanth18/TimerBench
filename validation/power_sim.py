"""Power simulation for the TimerBench decision rules (docs/PROTOCOL.md §5-6).
Executed in this stage via the Claude Science compute tool (run run_8ck8pqqt1eedb1gt3gkn5pf9ge, 300 s);
this file is the exact cell code. Outputs: timerbench_power.csv, timerbench_power_sensitivity.csv.
Model: z uniform over the 15 non-conventional assignments (1,2,3,4 NC factors: 4,6,4,1 assignments).
Episode competence u ~ Beta(mean p, concentration conc) -> within-episode factor correlation; each NC
factor adopted w.p. u, then lost to decoder abstention w.p. abst; build failure (Y=0) w.p. fail.
delta is on the latent per-factor adoption scale p; the effect on mean Y is ~ delta*(1-fail)*(1-abst).
Primary rule: one-sided Welch t at Holm step-1 level 0.05/3 (conservative for Holm)."""
import numpy as np, pandas as pd
from scipy import stats
rng = np.random.default_rng(20261202)
K = np.array([1]*4 + [2]*6 + [3]*4 + [4]*1)

def sim_arm(n, p, fail, abst, conc, rng):
    k = rng.choice(K, n)
    u = rng.beta(p*conc, (1-p)*conc, n) if 0 < p < 1 else np.full(n, p)
    y = rng.binomial(k, u * (1 - abst)) / k
    y[rng.random(n) < fail] = 0.0
    return y

def power(n, p0, d, fail=0.10, abst=0.02, conc=4.0, m=3, reps=4000, rng=rng):
    a, hit = 0.05 / m, 0
    for _ in range(reps):
        y0 = sim_arm(n, p0, fail, abst, conc, rng); y1 = sim_arm(n, min(p0 + d, 0.99), fail, abst, conc, rng)
        t, pv = stats.ttest_ind(y1, y0, equal_var=False, alternative='greater')
        hit += (pv < a) if np.isfinite(pv) else 0
    return hit / reps

def power_rb(n, pB, d, reps=4000):
    hit = 0
    for _ in range(reps):
        yb = sim_arm(n, pB, 0.10, 0.02, 4.0, rng); yr = sim_arm(n, min(pB + d, 0.99), 0.10, 0.02, 4.0, rng)
        hit += stats.ttest_ind(yr, yb, equal_var=False).pvalue < 0.05
    return hit / reps

if __name__ == '__main__':
    rows = [dict(contrast='X_vs_N0 (Holm, m=3)', p0=p0, delta=d, n_per_arm=n, power=power(n, p0, d))
            for p0 in (0.1, 0.3, 0.5) for d in (0.15, 0.25, 0.35) for n in (10, 15, 20, 30, 40, 60, 80)]
    rows += [dict(contrast='R_vs_B (two-sided, secondary)', p0=pB, delta=d, n_per_arm=n, power=power_rb(n, pB, d))
             for pB in (0.4, 0.6) for d in (0.15, 0.25) for n in (20, 30, 40, 60, 80)]
    df = pd.DataFrame(rows); df.to_csv('timerbench_power.csv', index=False)
    print('type I:', {n: power(n, 0.3, 0.0, reps=6000) for n in (10, 30, 60)})
    print(df[df.power >= 0.8].groupby(['contrast', 'p0', 'delta']).n_per_arm.min().reset_index().to_string(index=False))
    sens = [dict(conc=c, fail=f, power_n30=power(30, 0.3, 0.25, fail=f, conc=c, reps=3000)) for c in (1.0, 4.0, 20.0) for f in (0.0, 0.1, 0.3)]
    pd.DataFrame(sens).to_csv('timerbench_power_sensitivity.csv', index=False); print(pd.DataFrame(sens).to_string(index=False))
