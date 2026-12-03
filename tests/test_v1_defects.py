"""Regression tests for the three defects found by the Stage V-A reviewer, written against the
Stage IV instrument (instrument/timerbench.py, v1) BEFORE any fix.  Expected to FAIL on v1.
The same three properties are re-tested against v2 in test_defect_regressions.py."""
import importlib.util, json, pathlib
import pytest

# These document defects of the Stage IV v1 instrument; they must keep failing on v1.
# strict=True turns an unexpected pass into a test-suite failure.
pytestmark = pytest.mark.xfail(strict=True, reason='Stage IV v1 defect (fixed in v2; see test_defect_regressions.py)')

_HERE = pathlib.Path(__file__).resolve()
# public repository layout first (history/v1_instrument/), then the original research-tree layout (../instrument/)
V1 = next((p for p in (_HERE.parents[1] / 'history' / 'v1_instrument' / 'timerbench.py',
                       _HERE.parents[2] / 'instrument' / 'timerbench.py') if p.exists()), None)
if V1 is None:
    pytest.skip('Stage IV v1 instrument not present (history/v1_instrument/timerbench.py)', allow_module_level=True)
spec = importlib.util.spec_from_file_location('tb_v1', V1)
tb = importlib.util.module_from_spec(spec); spec.loader.exec_module(tb)


def _suites(seed=7):
    return {'diagnostic': [p for v in tb.diagnostic_suite().values() for p in v], 'hidden': tb.hidden_suite(seed)}


# Defect 1 — decoder always returns an assignment
def test_v1_decoder_abstains_on_entirely_invalid_outputs():
    s = _suites()
    outs = {n: [None] * len(t) for n, t in s.items()}          # every program crashed / produced nothing
    z = tb.decode(outs, s)
    assert z is None or z == 'UNKNOWN', f'invalid outputs decoded as a valid assignment: {z}'


def test_v1_decoder_reports_ties():
    """Exact tie: output the shared trace of two single-factor neighbours only on programs where
    their references coincide, nothing elsewhere.  Both then have identical (maximal) agreement."""
    s = _suites()
    z1 = tb.ASSIGNMENTS[0]
    z2 = dict(z1, start=[v for v in tb.FACTORS['start'] if v != z1['start']][0])
    outs = {}
    for n, t in s.items():
        outs[n] = []
        for p in t:
            r1, r2 = tb.run(tb.impl_reference(z1), p), tb.run(tb.impl_reference(z2), p)
            outs[n].append(r1 if r1 == r2 else None)
    a1 = sum(tb.agree(outs[n], z1, n, s[n]) * len(s[n]) for n in s)
    a2 = sum(tb.agree(outs[n], z2, n, s[n]) * len(s[n]) for n in s)
    assert a1 == a2 > 0
    z = tb.decode(outs, s)
    assert z in (None, 'AMBIGUOUS'), f'exact tie ({a1} = {a2}) silently resolved to {tb.zkey(z)}'


# Defect 2 — reference cache keyed by (zkey, suite_name)
def test_v1_cache_not_stale_across_seeds():
    z = tb.ASSIGNMENTS[5]
    tb._REF.clear()
    tb.ref_traces(z, 'hidden', tb.hidden_suite(7))
    s11 = tb.hidden_suite(11)
    got = tb.ref_traces(z, 'hidden', s11)
    want = [tb.run(tb.impl_reference(z), p) for p in s11]
    assert got == want, 'seed-11 suite received cached seed-7 reference traces'


# Defect 3 — disclosed (replayed) evidence reused in decoding
def test_v1_disclosed_programs_not_used_for_decoding():
    z = tb.ASSIGNMENTS[9]
    disclosed = {json.dumps(r['program']) for r in json.loads(tb.bundle('R_replayed_evidence', z)['traces.json'])}
    decode_progs = {json.dumps(p) for p in _suites()['diagnostic']}
    overlap = disclosed & decode_progs
    assert not overlap, f'{len(overlap)} disclosed programs are also decoding programs'


def test_v1_lookup_table_without_implementation_gets_no_adoption_credit():
    """Memorise the R-arm evidence exactly; output nothing for every other program."""
    s = _suites()
    credited = 0
    for z in tb.ASSIGNMENTS:
        memo = {json.dumps(r['program']): r['trace'] for r in json.loads(tb.bundle('R_replayed_evidence', z)['traces.json'])}
        outs = {}
        for n, t in s.items():
            outs[n] = []
            for p in t:
                k = json.dumps(p)
                # traces.json round-trips through JSON; compare in the same representation the decoder uses
                outs[n].append(tb.run(tb.impl_reference(z), p) if k in memo else None)
        dz = tb.decode(outs, s)
        credited += isinstance(dz, dict) and dz == z
    assert credited == 0, f'lookup table credited with the exact assignment in {credited}/16 assignments'
