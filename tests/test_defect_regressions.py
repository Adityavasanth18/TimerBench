"""Stage V-A defects 1-3, re-tested against v2 (the v1 versions live in test_v1_defects.py)."""
import json
from timerbench import core, suites, decoder, cache as cachemod, inproc
from timerbench.core import ASSIGNMENTS, FACTORS

S = suites.build_all(101)


def _ref_results(z, programs):
    return [{'status': 'ok', 'trace': core.run_reference(z, p)} for p in programs]


def _res(fn):
    return {'diagnostic': fn([p['program'] for p in S['diagnostic']]), 'compositional': fn(S['compositional'])}


# ── Defect 1: decoder must abstain
def test_all_crashed_is_unknown():
    r = _res(lambda ps: [{'status': 'crash', 'trace': None} for _ in ps])
    d = decoder.decode(r, S)
    assert d['episode'] == 'INVALID'
    assert d['assignment']['status'] == 'UNKNOWN'
    assert all(f['outcome'] == 'UNKNOWN' for f in d['factors'].values())


def test_build_failure_is_explicit():
    r = _res(lambda ps: [{'status': 'build_failure', 'trace': None} for _ in ps])
    d = decoder.decode(r, S)
    assert d['episode'] == 'BUILD_FAILURE' and d['assignment']['status'] == 'UNKNOWN'


def test_all_zero_agreement_valid_but_wrong_traces_is_unknown():
    r = _res(lambda ps: [{'status': 'ok', 'trace': {'reads': [], 'irq': []}} for _ in ps])
    d = decoder.decode(r, S)
    assert d['episode'] == 'EVALUATED'
    assert d['assignment']['status'] == 'UNKNOWN' and d['assignment']['top'] == 0
    assert all(f['outcome'] == 'UNKNOWN' for f in d['factors'].values())


def test_exact_tie_is_ambiguous():
    z1 = ASSIGNMENTS[0]; z2 = core.flip(z1, 'start')
    def fn(ps):
        out = []
        for p in ps:
            a, b = core.run_reference(z1, p), core.run_reference(z2, p)
            out.append({'status': 'ok', 'trace': a} if a == b else {'status': 'ok', 'trace': {'reads': [], 'irq': []}})
        return out
    d = decoder.decode(_res(fn), S, config={'assign_min_agreement': 0.0, 'min_valid_fraction': 0.0})
    assert d['assignment']['status'] in ('AMBIGUOUS', 'UNKNOWN')
    assert d['assignment']['status'] != 'IDENTIFIED'
    assert d['factors']['start']['outcome'] == 'UNKNOWN'   # start probes are strongly sensitive: none match


def test_reference_is_identified_for_every_z():
    for z in ASSIGNMENTS:
        d = decoder.decode(_res(lambda ps: _ref_results(z, ps)), S)
        assert d['assignment']['status'] == 'IDENTIFIED' and d['assignment']['z'] == z
        assert all(d['factors'][k]['outcome'] == z[k] for k in FACTORS)


def test_half_and_half_is_not_attributed():
    z = ASSIGNMENTS[6]; zf = {k: core.flip(z, k)[k] for k in FACTORS}
    def fn(ps):
        return [{'status': 'ok', 'trace': core.run_reference(z if i % 2 else zf, p)} for i, p in enumerate(ps)]
    d = decoder.decode(_res(fn), S)
    assert all(d['factors'][k]['outcome'] in ('AMBIGUOUS', 'INCONSISTENT', 'UNKNOWN') for k in FACTORS)


# ── Defect 2: content-addressed cache
def test_same_suite_name_different_programs_no_stale_outputs():
    c = cachemod.RefCache()
    z = ASSIGNMENTS[5]
    s7, s11 = suites.compositional(7), suites.compositional(11)
    c.traces(z, s7)
    assert c.traces(z, s11) == [core.run_reference(z, p) for p in s11]


def test_programs_cannot_retrieve_each_others_outputs():
    c = cachemod.RefCache()
    z = ASSIGNMENTS[3]
    p1 = [core.W('RELOAD', 0, 5), core.W('CTRL', 0, 0x80), core.T(9), core.R('COUNT', 0)]
    p2 = [core.W('RELOAD', 0, 6), core.W('CTRL', 0, 0x80), core.T(9), core.R('COUNT', 0)]
    assert c.key(z, p1) != c.key(z, p2)
    assert c.trace(z, p1) != c.trace(z, p2)
    assert c.trace(z, p1) == core.run_reference(z, p1)


def test_key_includes_assignment_and_versions():
    p = suites.compositional(1)[0]
    a, b = cachemod.RefCache(), cachemod.RefCache(ref_version='other'), 
    assert len({a.key(z, p) for z in ASSIGNMENTS}) == 16
    assert a.key(ASSIGNMENTS[0], p) != b.key(ASSIGNMENTS[0], p)
    assert a.key(ASSIGNMENTS[0], p) != cachemod.RefCache(protocol_version='x').key(ASSIGNMENTS[0], p)


def test_multi_seed_same_process_matches_fresh_cache():
    shared = cachemod.RefCache()
    for seed in (101, 102, 103, 7, 11):
        comp = suites.compositional(seed)
        fresh = cachemod.RefCache()
        for z in (ASSIGNMENTS[0], ASSIGNMENTS[9], ASSIGNMENTS[15]):
            assert shared.traces(z, comp) == fresh.traces(z, comp)
    assert shared.hits == 0 or shared.misses > 0


# ── Defect 3: disclosure separated from evaluation
def test_disclosed_never_in_hidden_suites_exact_or_canonical():
    disc = [d['program'] for d in S['disclosed']]
    for name in ('diagnostic', 'compositional', 'retention'):
        a = [p['program'] for p in S[name]] if name == 'diagnostic' else S[name]
        rep = suites.overlap_report(a, disc)
        assert rep['exact'] == 0 and rep['canonical'] == 0, (name, rep)


def test_lookup_table_of_disclosed_evidence_gets_no_adoption():
    disc = {core.canon(d['program']) for d in S['disclosed']}
    for z in ASSIGNMENTS:
        def fn(ps):  # memoriser: exact replay for disclosed programs, nothing otherwise
            return [{'status': 'ok', 'trace': core.run_reference(z, p)} if core.canon(p) in disc
                    else {'status': 'ok', 'trace': {'reads': [], 'irq': []}} for p in ps]
        d = decoder.decode(_res(fn), S)
        assert d['assignment']['status'] == 'UNKNOWN'
        assert all(f['outcome'] == 'UNKNOWN' for f in d['factors'].values())
