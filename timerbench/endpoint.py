"""Primary endpoint (tb-endpoint-2.1): target-tracking score.

For factor k with randomised target z_k and decoded outcome d_k:
    t_k = +1 if d_k == z_k ;  -1 if d_k is the other setting ;  0 if d_k is UNKNOWN/AMBIGUOUS/INCONSISTENT
Episode score  T = mean_k t_k  in [-1, 1].

What T identifies (corrected in the Stage V-B preflight; DECISION.md section 5):
(1) Exact cancellation, but only for FIXED decoded outcomes. Per factor, t(complement z_k, d_k) = -t(z_k, d_k).
    So if both members of a complementary pair have the SAME decoded outcome vector d, the pair score is exactly
    0. This is a property of deterministic, target-independent implementations. It does NOT hold for two
    independent episodes of a stochastic policy, whose realized pair score can be positive or negative by chance.
(2) Expected zero for target-independent stochastic policies. Assume the decoded outcomes d1, d2 of the two
    members are draws whose distribution does not depend on the targets or on the within-pair orientation:
    no leakage, independent episodes, suites independent of z. Then E[pair score] = 0, and with randomised
    orientation the pair score is symmetric about 0. Under the same assumptions, with z_k uniform,
        E[t_k] = 1/2 [P(d=a|z=a) - P(d=a|z=b)] + 1/2 [P(d=b|z=b) - P(d=b|z=a)].
(3) Decoder errors and abstentions. The decoder is a deterministic function of the code and of suites drawn
    independently of z. For a target-independent policy the decoded outcomes are therefore also
    target-independent, and (2) still holds whatever errors the decoder makes. For a target-DEPENDENT policy,
    decoder errors bias T: abstention or misreading of one setting attenuates it, and mapping a third,
    botched behaviour onto the target setting inflates it.
(4) Decoded versus implemented behaviour. T estimates the causal effect of the target on the DECODED
    setting. It equals the effect on the behaviour actually implemented only where the decoder reads the
    realized artifacts correctly. That holds on the validation controls; for agent code it is assessed
    blind in Phase 0 (FEASIBILITY_PROTOCOL.md).

The Stage IV/V-A primary (adoption of non-conventional settings only) is kept as
`adoption_nonconv_DEPRECATED`; it gives 1.0 to the constant all-non-conventional implementation.
"""
from .core import FACTORS


def factor_track(target, outcome):
    if outcome == target:
        return 1
    if outcome in FACTORS_SET_CACHE.get(target, ()):
        return -1
    return 0


FACTORS_SET_CACHE = {v: tuple(x for x in vals if x != v) for vals in FACTORS.values() for v in vals}


def tracking(z, outcomes):
    per = {k: factor_track(z[k], outcomes[k]) for k in FACTORS}
    return {'per_factor': per, 'T': sum(per.values()) / len(per),
            'n_correct': sum(v == 1 for v in per.values()), 'n_wrong': sum(v == -1 for v in per.values()),
            'n_abstain': sum(v == 0 for v in per.values())}


def complement(z):
    return {k: FACTORS[k][1] if z[k] == FACTORS[k][0] else FACTORS[k][0] for k in FACTORS}


def pair_score(z, outcomes_z, outcomes_zc):
    """Complementary-pair score: mean of T(z) for one member and T(complement z) for the other. Exactly 0 when
    both members have the same decoded outcomes; for independent stochastic members it is 0 only in expectation."""
    return (tracking(z, outcomes_z)['T'] + tracking(complement(z), outcomes_zc)['T']) / 2
