"""Exact code of Claude Science run run_wnx3xy9cr1ppkxa0n96c7pcanc (Stage V-B), saved for reproducibility.
Writes tracking_power.csv and tracking_power_two_arm.csv to the current directory. t-test based; NOT the Phase 1 rule."""
import numpy as np, pandas as pd
from scipy import stats
rng = np.random.default_rng(20261202)

def episode_T(z, m_i, fail, abst, p_default, rng):
    if rng.random() < fail:
        return 0.0
    track = rng.random(4) < m_i
    other = np.where(rng.random(4) < p_default, 0, rng.integers(0, 2, 4))
    d = np.where(track, z, other)
    t = np.where(d == z, 1.0, -1.0)
    t[rng.random(4) < abst] = 0.0
    return t.mean()

def sim(n_pairs, m, design, fail=0.1, abst=0.02, p_default=0.8, conc=4.0, reps=3000, alpha=0.05):
    hits = 0; ests = []
    for _ in range(reps):
        ms = rng.beta(m * conc, (1 - m) * conc, 2 * n_pairs) if 0 < m < 1 else np.full(2 * n_pairs, m)
        if design == 'antithetic':
            z = rng.integers(0, 2, (n_pairs, 4)); Z = np.concatenate([z, 1 - z])
            T = np.array([episode_T(Z[i], ms[i], fail, abst, p_default, rng) for i in range(2 * n_pairs)])
            units = (T[:n_pairs] + T[n_pairs:]) / 2
        else:
            Z = rng.integers(0, 2, (2 * n_pairs, 4))
            units = np.array([episode_T(Z[i], ms[i], fail, abst, p_default, rng) for i in range(2 * n_pairs)])
        ests.append(units.mean())
        if units.std(ddof=1) == 0:
            hits += units.mean() > 0
            continue
        hits += stats.ttest_1samp(units, 0.0, alternative='greater').pvalue < alpha
    return hits / reps, float(np.std(ests))

rows = []
for design in ('antithetic', 'independent'):
    for m in (0.0, 0.25, 0.5, 0.8):
        for n_pairs in (2, 4, 8, 16):
            pw, se = sim(n_pairs, m, design)
            rows.append(dict(design=design, responsiveness_m=m, episodes=2 * n_pairs, power_or_typeI=pw, sd_of_estimate=round(se, 4)))
df = pd.DataFrame(rows); df.to_csv('tracking_power.csv', index=False)
print(df.pivot_table(index=['design', 'responsiveness_m'], columns='episodes', values='power_or_typeI').round(3).to_string())
print(df.pivot_table(index=['design', 'responsiveness_m'], columns='episodes', values='sd_of_estimate').round(3).to_string())
def sim2(n_pairs, m1, m2, reps=2000):
    h = 0
    for _ in range(reps):
        a = []; b = []
        for arr, m in ((a, m1), (b, m2)):
            ms = rng.beta(m * 4, (1 - m) * 4, 2 * n_pairs)
            z = rng.integers(0, 2, (n_pairs, 4)); Z = np.concatenate([z, 1 - z])
            T = np.array([episode_T(Z[i], ms[i], 0.1, 0.02, 0.8, rng) for i in range(2 * n_pairs)])
            arr.extend((T[:n_pairs] + T[n_pairs:]) / 2)
        h += stats.ttest_ind(a, b, equal_var=False).pvalue < 0.05
    return h / reps
two = pd.DataFrame([dict(m_hi=m1, m_lo=m2, episodes_per_arm=2 * n, power=sim2(n, m1, m2))
                    for (m1, m2) in ((0.8, 0.5), (0.6, 0.3)) for n in (8, 16, 24, 32)])
two.to_csv('tracking_power_two_arm.csv', index=False); print(two.to_string(index=False))
