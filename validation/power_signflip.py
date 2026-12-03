"""Exact code of Claude Science run run_7dqa7b30ks52td76jz6h4yvmvf (Stage V-B), saved for reproducibility.
Writes signflip_power.csv and signflip_power_holm.csv. Orientation is random here (z drawn per pair, complement
to the other member), matching tb-env-2.2. Tests the SHARP null only (validation/stats_nulls.py)."""
import numpy as np, itertools, pandas as pd
rng = np.random.default_rng(7)
def episode_T(z, m_i, fail=0.1, abst=0.02, p_default=0.8):
    if rng.random() < fail: return 0.0
    track = rng.random(4) < m_i
    other = np.where(rng.random(4) < p_default, 0, rng.integers(0, 2, 4))
    d = np.where(track, z, other); t = np.where(d == z, 1.0, -1.0); t[rng.random(4) < abst] = 0.0
    return t.mean()
def signflip_p(x):
    n = len(x); obs = x.mean()
    signs = np.array(list(itertools.product([1, -1], repeat=n)))
    return np.mean((signs * x).mean(axis=1) >= obs - 1e-12)
rows = []
for n_pairs in (4, 8, 12, 16):
    for m in (0.0, 0.25, 0.5, 0.8):
        hit = 0; reps = 1500 if n_pairs <= 12 else 600
        for _ in range(reps):
            ms = rng.beta(m * 4, (1 - m) * 4, 2 * n_pairs) if m > 0 else np.zeros(2 * n_pairs)
            z = rng.integers(0, 2, (n_pairs, 4)); Z = np.concatenate([z, 1 - z])
            T = np.array([episode_T(Z[i], ms[i]) for i in range(2 * n_pairs)])
            pairs = (T[:n_pairs] + T[n_pairs:]) / 2
            hit += signflip_p(pairs) < 0.05 / (2 if n_pairs == 8 else 1) if False else signflip_p(pairs) < 0.05
        rows.append(dict(episodes=2 * n_pairs, m=m, power_signflip_alpha05=hit / reps))
rows2 = []
for m in (0.25, 0.5, 0.8):
    hit = 0
    for _ in range(1500):
        ms = rng.beta(m * 4, (1 - m) * 4, 16); z = rng.integers(0, 2, (8, 4)); Z = np.concatenate([z, 1 - z])
        T = np.array([episode_T(Z[i], ms[i]) for i in range(16)]); hit += signflip_p((T[:8] + T[8:]) / 2) < 0.025
    rows2.append(dict(episodes=16, m=m, power_signflip_alpha025_holm_step1=hit / 1500))
df = pd.DataFrame(rows); df.to_csv('signflip_power.csv', index=False)
print(df.pivot_table(index='m', columns='episodes', values='power_signflip_alpha05').round(3).to_string())
print(pd.DataFrame(rows2).round(3).to_string(index=False))
pd.DataFrame(rows2).to_csv('signflip_power_holm.csv', index=False)
