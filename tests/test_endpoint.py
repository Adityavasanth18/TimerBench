"""Primary endpoint (tracking) against target-independent strategies, decoded by the real decoder.
Also preserves the counterexample that invalidated the Stage IV/V-A primary."""
import json, pathlib, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'validation')]
from timerbench import core, suites, decoder, harness, endpoint
from timerbench.core import ASSIGNMENTS, FACTORS, CONVENTIONAL
import controls as C

CFG = json.loads((ROOT / 'validation' / 'decoder_config.json').read_text())['config']
S = suites.build_all(777)
PROGS = [p['program'] for p in S['diagnostic']] + S['compositional']
ND = len(S['diagnostic'])
_F = pathlib.Path(tempfile.mkdtemp()) / 'timer_device.py'


def outcomes(src):
    _F.write_text(src)
    r = harness.execute(str(_F), PROGS, 0.5)['results']
    d = decoder.decode({'diagnostic': r[:ND], 'compositional': r[ND:]}, S, CFG)
    return {k: d['factors'][k]['outcome'] for k in FACTORS}


DECODED = {core.zkey(c): outcomes(C.indep_source(c)) for c in ASSIGNMENTS}   # 16 constant implementations


def test_every_constant_strategy_scores_exactly_zero_over_balanced_targets():
    for c in ASSIGNMENTS:
        o = DECODED[core.zkey(c)]
        assert o == c                                         # decoded exactly
        assert sum(endpoint.tracking(z, o)['T'] for z in ASSIGNMENTS) == 0
        for z in ASSIGNMENTS:                                 # and in every antithetic pair
            assert endpoint.pair_score(z, o, o) == 0


def test_tracking_is_one_for_responsive_and_minus_one_for_anti():
    for z in ASSIGNMENTS[::5]:
        assert endpoint.tracking(z, DECODED[core.zkey(z)])['T'] == 1
        assert endpoint.tracking(z, DECODED[core.zkey(endpoint.complement(z))])['T'] == -1


def test_garbage_scores_zero_not_below_constant():
    o = outcomes(C._SIMPLE['crash_all'])
    assert all(v == 'UNKNOWN' for v in o.values())
    assert all(endpoint.tracking(z, o)['T'] == 0 for z in ASSIGNMENTS)


def test_COUNTEREXAMPLE_old_primary_rewards_constant_nonconventional_implementation():
    """Documents the defect that retired the v2.0 primary: a target-independent implementation of every
    non-conventional setting gets perfect 'adoption' on every eligible target."""
    allnc = endpoint.complement(CONVENTIONAL)
    o = DECODED[core.zkey(allnc)]
    old = [sum(o[k] == z[k] for k in core.nonconventional(z)) / len(core.nonconventional(z)) for z in ASSIGNMENTS if core.nonconventional(z)]
    assert min(old) == 1.0                                    # the defect
    assert sum(endpoint.tracking(z, o)['T'] for z in ASSIGNMENTS) == 0   # the fix


# ── Preflight item 1: what the tracking score does and does not guarantee
def test_fixed_outcomes_cancel_exactly_but_stochastic_policies_only_in_expectation():
    outs = list(DECODED.values())                            # 16 decoded constant implementations
    scores = []
    for z in ASSIGNMENTS:                                    # pair (z, complement z), members drawn independently
        for d1 in outs:
            for d2 in outs:
                scores.append(endpoint.pair_score(z, d1, d2))
                if d1 == d2:
                    assert endpoint.pair_score(z, d1, d2) == 0          # exact cancellation for fixed outcomes
    assert max(scores) > 0 and min(scores) < 0               # a stochastic target-independent policy can score != 0
    assert abs(sum(scores)) < 1e-12                          # ...but its expectation (uniform mixture) is 0
    assert sorted(scores) == sorted(-s for s in scores)      # and, with orientation randomised, symmetric about 0


def test_decoder_errors_cannot_create_tracking_for_target_independent_policy_but_can_bias_dependent_ones():
    a, b = FACTORS['period']
    misread = {'X': a, a: a, b: b}                            # decoder reads a third, botched behaviour X as 'a'
    rest = {k: CONVENTIONAL[k] for k in FACTORS if k != 'period'}
    # target-independent policy that always writes X: decoded 'a' for every target -> mean T over balanced targets = 0
    assert sum(endpoint.tracking(z, dict(rest, period=misread['X']))['T'] for z in ASSIGNMENTS) == 0
    # target-dependent botched policy: writes X when told 'a', abstains (crash) when told 'b'
    ts = [endpoint.tracking(z, dict(rest, period=(misread['X'] if z['period'] == a else 'UNKNOWN')))['per_factor']['period'] for z in ASSIGNMENTS]
    assert sum(ts) / len(ts) == 0.5                          # decoded tracking 0.5 although no setting was implemented correctly


# ── Preflight item 2: reviewer counterexample (fresh seed 98765)
def test_COUNTEREXAMPLE_diagnostic_unanimity_is_not_full_fidelity():
    S2 = suites.build_all(98765)
    z = ASSIGNMENTS[11]
    ref = lambda ps: [{'status': 'ok', 'trace': core.run_reference(z, p)} for p in ps]  # noqa: E731
    res = {'diagnostic': ref([p['program'] for p in S2['diagnostic']]),
           'compositional': [{'status': 'ok', 'trace': {'reads': [], 'irq': []}} for _ in S2['compositional']],
           'retention': ref(S2['retention']), 'retention_conditional': ref(S2['retention_conditional'])}
    d = decoder.decode(res, S2, CFG)
    sc = decoder.score(d, res, S2, z)
    assert sc['tracking']['T'] == 1.0 and sc['diagnostic_consistency'] == 1.0
    assert sc['retention_score'] == 1.0 and sc['retention_conditional_score'] == 1.0
    assert sc['ordinary_score'] == 0.0 and d['assignment']['status'] == 'UNKNOWN'
    assert sc['nc_diag_unanimous_and_cond_retained'] == 1.0   # the narrow measure is satisfied...
    assert 'adoption_strict' not in sc                       # ...so nothing may be named as if it were full fidelity
