"""Stage IV: operating characteristics of the Stage II GBA' pilot *as pre-registered*,
not just the simple t-test that pilot_power.py evaluated.

Stage II rules (verbatim intent, from the Stage II report):
  Positive : pooled 2h replay gap >= 0.7 logit AND 95% CI lower bound > 0.3
             AND standard-GBA intrusion on >= 50% of probes at the first checkpoint.
  Negative : TOST equivalence within +-0.35 logit AND intrusion < 15%.
  Inconclusive: anything else, or estimated run SD > 0.8.
Design: M=2 models x R=3 runs per arm (12 runs). Model fixed effects, pooled residual SD.

Score model is the one pilot_power.py used (Gaussian logit scores, model fixed effects).
The intrusion criterion has no specified data-generating process, so it is a *sensitivity
analysis*: each GBA' run has K probes; run-level intrusion propensity is
  logit(p_run) = logit(p_int) + tau * z_run,   z_run correlated (rho) with the run's score residual.
Pooled intrusion = mean over all probes of all GBA' runs. Scanned: p_int, rho, K.
Deterministic: seed fixed. Usage: python3 -I decision_rule_power.py
"""
from pathlib import Path

import numpy as np
from scipy import stats

rng = np.random.default_rng(20261201)
REPS = 200_000


def simulate(M, R, delta, sd, p_int=0.7, rho=0.0, K=10, tau=1.0, reps=REPS):
    base = rng.normal(0.8, 0.6, (reps, M, 1))
    eg = rng.normal(0, sd, (reps, M, R))
    ec = rng.normal(0, sd, (reps, M, R))
    g = base + eg                      # standard GBA arm
    c = base - delta + ec              # GBA' arm
    d_model = g.mean(2) - c.mean(2)
    dhat = d_model.mean(1)
    resid = np.concatenate([(g - g.mean(2, keepdims=True)).reshape(reps, -1),
                            (c - c.mean(2, keepdims=True)).reshape(reps, -1)], 1)
    df = M * 2 * (R - 1)
    s = np.sqrt((resid ** 2).sum(1) / df)
    se = s * np.sqrt(2 / R / M)
    t975, t95 = stats.t.ppf(0.975, df), stats.t.ppf(0.95, df)
    lo95 = dhat - t975 * se                                   # two-sided 95% CI lower bound
    simple_sig = dhat / se > t95                              # what pilot_power.py computed
    # intrusion: latent run-level propensity correlated with the GBA' run's (negative) score residual
    zc = -ec / sd                                             # higher = worse GBA' score
    zrun = rho * zc + np.sqrt(1 - rho ** 2) * rng.normal(size=zc.shape)
    p_run = 1 / (1 + np.exp(-(np.log(p_int / (1 - p_int)) + tau * zrun)))
    hits = rng.binomial(K, p_run)
    intr = hits.reshape(reps, -1).sum(1) / (K * M * R)
    pos_score = (dhat >= 0.7) & (lo95 > 0.3)
    pos = pos_score & (intr >= 0.5)
    # TOST at alpha=0.05 each side == 90% CI inside (-0.35, 0.35)
    tost = (dhat - t95 * se > -0.35) & (dhat + t95 * se < 0.35)
    neg = tost & (intr < 0.15)
    sd_flag = s > 0.8
    return dict(simple=simple_sig.mean(), pos_score=pos_score.mean(), pos=(pos & ~sd_flag).mean(),
                neg=(neg & ~sd_flag).mean(), tost=tost.mean(),
                inconclusive=1 - (pos & ~sd_flag).mean() - (neg & ~sd_flag).mean())


def pct(x):
    return f"{100 * x:5.1f}%"


out = []
P = lambda *a: (print(*a), out.append(" ".join(map(str, a))))
P("# Stage II pilot (2 models x 3 runs/arm), 200k reps per cell")
P("## A. Score conditions only (intrusion ignored => an UPPER bound on positive-decision power)")
P("true_gap  sd   simple_t(pilot_power.py)  gap>=0.7&CI_lo>0.3  TOST(+-0.35)")
for delta in (0.0, 0.7, 1.0, 1.5):
    for sd in (0.3, 0.5, 0.8):
        r = simulate(2, 3, delta, sd, p_int=0.99, K=10)
        P(f"{delta:7.1f} {sd:4.1f}   {pct(r['simple']):>22}  {pct(r['pos_score']):>18}  {pct(r['tost']):>11}")
P("")
P("## B. Full positive rule incl. intrusion>=50%, true gap 0.7, sd 0.5 (sensitivity)")
P("p_int  rho   K   P(positive)  P(negative)  P(inconclusive)")
for p_int in (0.4, 0.5, 0.6, 0.8):
    for rho in (0.0, 0.5):
        for K in (8, 12):
            r = simulate(2, 3, 0.7, 0.5, p_int=p_int, rho=rho, K=K)
            P(f"{p_int:4.1f}  {rho:4.1f}  {K:2d}   {pct(r['pos']):>10}  {pct(r['neg']):>10}  {pct(r['inconclusive']):>14}")
P("")
P("## C. Null (true gap 0, intrusion rate 5%): can the pilot return NEGATIVE?")
for sd in (0.3, 0.5, 0.8):
    r = simulate(2, 3, 0.0, sd, p_int=0.05, K=10)
    P(f"sd={sd}: P(negative)={pct(r['neg'])}  P(positive)={pct(r['pos'])}  P(inconclusive)={pct(r['inconclusive'])}")
P("")
P("## D. Runs per arm per model needed (M=2) for 80% power, sd=0.5")
for R in (3, 6, 10, 15, 20, 30, 40):
    a = simulate(2, R, 0.7, 0.5, p_int=0.99, K=10, reps=40_000)
    b = simulate(2, R, 0.0, 0.5, p_int=0.01, K=10, reps=40_000)
    a2 = simulate(2, R, 1.0, 0.5, p_int=0.99, K=10, reps=40_000)
    P(f"R={R:2d} (total runs {4*R:3d}): P(score-positive | gap 0.7)={pct(a['pos_score'])}  "
      f"P(score-positive | gap 1.0)={pct(a2['pos_score'])}  P(TOST | gap 0)={pct(b['tost'])}")
(Path(__file__).resolve().parent / "decision_rule_power_output.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
