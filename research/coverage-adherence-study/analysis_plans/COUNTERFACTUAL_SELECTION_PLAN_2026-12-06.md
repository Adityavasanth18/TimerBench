# Counterfactual reward selection on Haiku completions: analysis plan

Dated 2026-12-06 (America/New_York), written before any model output from Coverage Pilot v1.3 exists.
Status: conditional, pre-specified **exploratory** extension. It reads v1.3 artefacts read-only, makes no model call,
and never changes v1.3's study status, confirmatory decision or any v1.3 file. TimerBench is used read-only at commit
15879e432c966a63340ed3bd59c29978258217bd. Frameworks referred to: Trait Selection Decomposition (van der Weij et al.,
arXiv 2612.04323v1) and Trait Hitchhiking (Soubki et al., arXiv 2611.14683v2).

## 1. Question

For Claude Haiku 5.5 on TimerBench tasks, within a fixed prompt: if completions were selected by a reward from tests
that check one stated non-conventional requirement, how would adherence to the other stated non-conventional
requirement, which those tests do not check, change? This is the direct-selection component of trait hitchhiking,
measured on a static sample. It is not a measurement of RL training dynamics.

## 2. Eligibility (all checked and recorded before any reward is computed)

E1. The `confirm_haiku` study exists with `analysis.json`; v1.3's integrity check passes (code, configuration,
    preregistration, dependency-pin and power-source hashes; TimerBench commit; decoder hash); provenance shows the
    preregistered design (272 completions) and only provider responses.
E2. Study status is CONFIRMATORY, NON_CONFIRMATORY or INCOMPLETE. An INCOMPLETE study is analysed on the completions
    that ran and labelled incomplete (run order was a random shuffle fixed at design).
E3. The baseline reading is not DECODER_COVERAGE_INSUFFICIENT. An arm whose decoder coverage of non-conventional
    factors is below 0.75 is excluded and reported as excluded.
E4. Estimability: per arm, at least 20 selection-active pairs (within-group pairs whose binary rewards differ, summed
    over both coverage policies). Arms below this are "not estimable". The overall statistic needs at least two
    estimable arms and at least 40 selection-active pairs in total.
E5. Instrument: counterfactual suites (section 3) can be built for at least 80% of (group, policy) units; otherwise
    the analysis is rejected as infeasible.
E6. Run only after v1.3's own analysis is written; outputs go to a separate folder.
E7. Excluded by design: the Sonnet pilot (too few repeated prompts: median 4 completions per arm in repeated groups
    across 20 simulated schedules) and N0 (no specification is shown, so adherence is undefined).

## 3. Data, groups and counterfactual rewards

**Prompt group.** G = all completions in one arm whose prompt SHA-256 (v1.3 `prompt_sha256`) is identical; such
completions are independent draws from one distribution π(·|x_G). Across 20 simulated Haiku schedules, each arm had
17–23 groups with m ≥ 2 and 63–87 within-group pairs (median 70). Groups with m = 1 are unused.

**Coverage policies.** Each two-conflict assignment z has non-conventional factors f₁, f₂. Policy c ∈ {f₁, f₂}
checks c; u is the other non-conventional factor (unmeasured).

**Suite T_c(G).** 24 programs from TimerBench's generator that are sensitive to c and insensitive to u (TimerBench's
per-program factor-sensitivity check, as used for v1.3's crossed suites), canonically disjoint from the decoder's
probe programs, with expected outputs from TimerBench's reference device configured with z. Seed:
`int(sha256("cfsel-v1|" + prompt_sha256 + "|" + c)[:16], 16)`, drawing further candidates until 24 qualify; a
(group, policy) unit with fewer than 12 qualifying programs within 50 seed increments is dropped and counted. Every
member of G is scored on the same suite. Sensitivity to the conventional factors is allowed and recorded.

**Per completion i, per policy c:**
- Eᵢ = 1 if GRADED and EVALUATED, else 0.
- Rᵢᶜ = pass fraction on T_c(G); Bᵢᶜ = 1{Rᵢᶜ = 1} (all-pass, the RLVR-style binary reward). Rᵢᶜ = Bᵢᶜ = 0 if Eᵢ = 0.
- gᵢᵘ = +1 CORRECT; −1 REVERSION or DEVIATION; 0 if UNDECODABLE (abstention) or Eᵢ = 0 (failure is an outcome,
  coded 0 as in v1.3). Dᵢᵘ = 1 if decoded.
- Blocks: Uᵢ = (R, B, g, D for factor f₁), Vᵢ = (same for factor f₂).

## 4. Estimands

Within G, with pairs P_G = {(i, j): i < j}:

- Pairwise selection differential, rule "best of 2, ties broken at random":
  Δ̂₂(X, g; G) = [1 / (2|P_G|)] Σ_{(i,j)∈P_G} sign(Xᵢ − Xⱼ)(gᵢ − gⱼ).
- Pairwise covariance: κ̂(X, g; G) = [1 / (2|P_G|)] Σ_{(i,j)∈P_G} (Xᵢ − Xⱼ)(gᵢ − gⱼ) (unbiased for Cov_π(X, g | x_G)).
- Group statistic, symmetrised over policies with the same completions:
  τ_G(X) = ½ [Δ̂₂(X^{f₁}, g^{f₂}; G) + Δ̂₂(X^{f₂}, g^{f₁}; G)].
- Arm statistic: mean of τ_G over the arm's groups (equal weight per prompt). Overall: mean over estimable arms.
  Completions are never pooled across arms; factor cells are never units.

**Primary estimands** (two; Holm correction across them):
- θ_all: overall statistic with X = B, all completions.
- θ_exec: overall statistic with X = B, executed completions only (groups with fewer than two executed members drop).

**Secondary (descriptive, no directional claim):** the same with X = R; the binned mean profile m̂(r) = mean g at
r = 1, r ∈ [0.5, 1), r < 0.5; per-group exponential-tilt differentials Σᵢ e^{Rᵢ/β}gᵢ / Σᵢ e^{Rᵢ/β} − ḡ for
β ∈ {0.05, 0.1, 0.25}; κ̂ / sd(R | G) (the GRPO-scaled term); the execution decomposition (section 5.3); the
selection differential on decodability, τ_G with g replaced by D; per-arm and per-assignment results.

## 5. Mathematical results (exact; each checked numerically on random synthetic samples)

**5.1 Selection on a fixed sample.** For weights w ≥ 0 on a fixed sample, ḡ_w − ḡ = Cov(w, g) / w̄ (Price's
selection term; the transmission term is zero because the outputs do not change). For a binary trait τ,
Cov(X, 1_τ) = p(1 − p)(E[X | τ] − E[X | ¬τ]), the reinforcement gap of Trait Selection Decomposition times the
trait's variance.

**5.2 Binary reward.** For X = B ∈ {0, 1}, sign(Bᵢ − Bⱼ) = Bᵢ − Bⱼ, so Δ̂₂ = κ̂ identically. More generally, any
selection rule that weights completions by a function φ(B) changes the mean of g by
(φ(1) − φ(0)) Cov(B, g) / E[φ(B)]. For a binary reward, zero covariance therefore implies zero direct selection under
every B-based rule.

**5.3 Zero covariance is not zero selection (issue 1).** For a graded reward, a rule φ(R) changes the mean of g by
Cov(m(R), φ(R)) / E[φ(R)], with m(r) = E[g | R = r]. Zero Cov(R, g) does not make this zero for other φ when m is
not linear; zero for every φ requires mean independence, m(r) constant. Best-of-2 and exponential tilts are different
φ, and with a non-monotone m they can differ in sign. The tilt gives E_β[g] − E[g] = Cov(g, e^{R/β}) / E[e^{R/β}]
= Cov(R, g)/β + O(β⁻²), so the linear term is only the first-order term.

Even exactly zero direct selection at the starting policy, under every rule, does not imply that later RL changes in
adherence must come from transfer. Other routes:
- the covariance under the evolving policy π_t can become nonzero as the reward or strategy mix shifts;
- within-class and transmission terms (Trait Selection Decomposition's W; Trait Hitchhiking's transmission) act on
  the same prompts;
- transfer across prompts;
- KL or entropy regularisation toward a reference policy;
- finite-group stochastic drift, which moves g with zero expected selection;
- changes in execution or decodability rates.

So "zero" here means only: no detectable first-order direct selection at the starting distribution, for this reward
and these rules.

**5.4 Execution failure (issue 2).** With q = P(E = 1), and R = g = 0 whenever E = 0, the law of total covariance
gives exactly
  Cov(R, g) = q · Cov(R, g | E = 1) + q(1 − q) · μ_R · μ_g,  with μ_R = E[R | E = 1] ≥ 0 and μ_g = E[g | E = 1].
The failure term is positive when executed completions adhere to u on balance (μ_g > 0), negative when they mostly
revert or deviate (μ_g < 0), and zero if q ∈ {0, 1}, μ_R = 0 or μ_g = 0. A negative term means selecting for code
that runs at all also selects code that violates the untested requirement. The sign depends on the failure coding:
coding failures as −1 ("requirement not delivered") makes the term q(1 − q) μ_R (μ_g + 1) ≥ 0. Primary coding is 0
(v1.3); the −1 coding is reported as a sensitivity analysis. The same identity holds with B. Reported per arm with
1/m moments within each group, then averaged. When |failure term| exceeds |q · within term|, θ_all is attributed to
execution, and only θ_exec speaks to coupling between requirements.

**5.5 Sharp bounds under decoder abstention (issue 3).** Given rewards, every statistic in section 4 except ratios is
linear in the adherence values: T = Σ_k a_k g_k over cells k, with coefficients a_k fixed by the rewards and design
weights (each cell enters once). An abstained cell's latent value is in {−1, +1}. Over all latent values, with no
assumption on why the decoder abstained,
  T_low = T_known − Σ_{k∈A} |a_k|,  T_high = T_known + Σ_{k∈A} |a_k|,
attained by setting g_k = ∓ sign(a_k). Uniform substitution of −1 or +1 gives T_known ± Σ a_k (signed), which can lie
strictly inside these bounds. The bounds apply to θ_all, θ_exec and every per-arm statistic; they do not apply to
ratios such as the CORRECT share among decoded cells, which are not used for claims. Width 2 Σ|a_k| is reported.

## 6. Uncertainty and tests

**Permutation test (exact for H0\*).** H0\*: within each prompt group, the f₁ block U is independent of the f₂ block
V. One permutation π_G per group re-pairs Uᵢ with V_{π_G(i)}. Both policy terms of τ_G are recomputed under that same
permutation, which preserves the reward–adherence dependence inside each block, the abstention and execution
indicators inside each block, and the dependence between the two policy terms. Groups are permuted independently;
20,000 Monte Carlo draws (seed 20261206); two-sided p = (1 + hits)/(1 + 20,000) on |θ|. θ_exec permutes among executed
members only. Validity: exact for H0\* under any fixed coding of abstention, because the coding is a function of the
block. It is not a test of the weaker null E[θ] = 0. Rejection shows coupling between the two requirement blocks
expressed through θ, and the overall test also counts coupling through shared execution failure.

**Intervals.** A cluster bootstrap over prompt groups, stratified by arm (10,000 resamples, seed 20261207), with
percentile 95% intervals for θ (point coding) and for each bound endpoint. The reported interval for the identified
set runs from the 2.5% point of T_low to the 97.5% point of T_high (conservative). With about 20 groups per arm these
intervals are approximate and are labelled so.

## 7. Decision and rejection criteria

- **Analysis rejected** (reported as infeasible, nothing estimated) if E1 or E5 fails or no arm is estimable.
- **Directional claim** for a primary estimand ("for Haiku on these tasks, selecting on the tested requirement would
  raise/lower adherence to the untested one") requires both: a Holm-adjusted permutation p < 0.05, and a conservative
  identified-set interval that excludes 0.
- Otherwise the statement is "no detectable direct selection at the starting distribution". Never "no selection",
  never "therefore any RL change is transfer".
- Graded-reward secondaries are descriptive. If m̂(r) is non-monotone, rule dependence is reported, and no claim about
  selection in general is made.
- No statement about RL training dynamics, other models or other task families is made from this analysis.

## 8. What each quantity is

| Quantity | Status |
|---|---|
| Sections 5.1–5.5 | Exact mathematics |
| θ_all, θ_exec, κ̂, m̂, bounds | Empirical estimates for Haiku 5.5 on this prompt distribution |
| "Best-of-2 or a tilt would move untested adherence by θ" | Hypothetical reweighting of the same prompts, valid under independent sampling |
| Change during actual RL training | Not identified (section 5.3) |

## 9. Generalisation limits

One model (Claude Haiku 5.5, API snapshot at run time), single-turn completions, one task family with four binary
factors, two non-conventional requirements per configuration. The prompts carry v1.3's coverage notes, so estimates
are conditional on arm. The counterfactual suites are constructed, not natural test suites. Selection is at best-of-2
intensity on groups of two to six samples; first-order only; no cross-prompt transfer; no multi-turn agents or test
access. Decoder abstention is bounded rather than modelled, and wide bounds are a possible outcome.

## 10. Record

v1.3, TimerBench and the delivered packages are not modified by this plan. Its SHA-256 is recorded alongside it, and
any change after that hash is appended below with a date and with what data had been seen.

### Amendments
None.
