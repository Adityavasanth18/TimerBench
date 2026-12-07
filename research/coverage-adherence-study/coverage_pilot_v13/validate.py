"""Synthetic validation of pilot-cov-1.3. No model is called and no network request is made; nothing is written into
TimerBench; validation studies, ledger and gate files live in validation/studies (deleted and recreated each run).
Run as root (the sandbox needs it):   python3 validate.py  ->  validation/VALIDATION_REPORT.json
"""
import inspect
import json
import os
import pathlib
import random
import shutil
import subprocess
import sys
import time

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pilot import analyze as A, design, run  # noqa: E402
from pilot.grade import categorise  # noqa: E402

TB = run.tb_root()
core, spec, suites, endpoint, tb = design.tb_import(TB)
from timerbench import sandbox  # noqa: E402

REPORT, FAILS = {}, []
SECRET = 'ab' * 32
SECRET2 = 'cd' * 32
VDIR = HERE / 'validation'
SDIR = VDIR / 'studies'
shutil.rmtree(SDIR, ignore_errors=True)
SDIR.mkdir(parents=True)
LEDGER = SDIR / 'LEDGER.jsonl'
CLEAN = {'PATH': '/usr/bin:/bin:/usr/local/bin', 'TIMERBENCH': str(TB), 'PILOT_LEDGER': str(LEDGER),
         'PILOT_GATE_DIR': str(SDIR), 'HOME': '/root'}
os.environ.update(PILOT_LEDGER=str(LEDGER), PILOT_GATE_DIR=str(SDIR))
T0 = time.time()


def check(name, ok, detail=None):
    REPORT[name] = {'pass': bool(ok), 'detail': detail}
    print(('PASS ' if ok else 'FAIL ') + name + ('' if detail is None else f'  {str(detail)[:240]}'), flush=True)
    if not ok:
        FAILS.append(name)


def cli(*args, env=None, check_rc=True):
    e = dict(CLEAN, **(env or {}))
    r = subprocess.run([sys.executable, '-m', 'pilot.run', *map(str, args)], cwd=HERE, env=e, capture_output=True, text=True)
    if check_rc and r.returncode != 0:
        raise RuntimeError(f'{args}: {r.stdout[-400:]} {r.stderr[-800:]}')
    return r


# 0. provenance and reproducibility
head = run.tb_commit()
check('timerbench_commit', head == run.CONFIG['timerbench_commit_expected'], head)
check('timerbench_unmodified', run.tb_dirty() == '', run.tb_dirty() or 'clean')
check('decoder_config_hash', design.sha((TB / 'validation' / 'decoder_config.json').read_text()) ==
      run.CONFIG['decoder_config_sha256_expected'])
v10 = HERE.parent / 'coverage_pilot' / 'pilot' / 'design.py'
REPORT['info_v1_0_package'] = ('present, unchanged version string' if v10.exists() and
                               "DESIGN_VERSION = 'pilot-cov-1.0'" in v10.read_text() else
                               'SKIPPED: v1.0 folder not beside this package (not needed to run or validate v1.2)')
try:
    run.check_versions(['anthropic', 'numpy'])
    check('pinned_versions_in_this_interpreter', True, {**run.pinned(), 'python': sys.executable})
except SystemExit as e:
    check('pinned_versions_in_this_interpreter', False, str(e))
r = subprocess.run([sys.executable, '-c', "from pilot import run; run.pinned=lambda: {'numpy': '0.0.1'}; "
                    "run.check_versions(['numpy'])"], cwd=HERE, capture_output=True, text=True)
check('version_mismatch_refused', r.returncode != 0 and 'refusing' in r.stderr, r.stderr.strip()[-120:])
check('stage_caps_sum_to_budget', abs(sum(v['cap'] for v in run.CONFIG['stages'].values()) - run.CONFIG['total_budget_usd']) < 1e-9,
      {k: v['cap'] for k, v in run.CONFIG['stages'].items()})
check('no_opus_or_second_provider_stage_runnable',
      all(v['model'] in ('sonnet', 'haiku') for v in run.CONFIG['stages'].values() if v['role'] in ('smoke', 'exploratory', 'confirmatory'))
      and run.CONFIG['stages']['crossfamily_reserved']['role'] == 'not_implemented')

ST = run.CONFIG['stages']
sizes = {}
for k, v in ST.items():
    if v['role'] in ('smoke', 'exploratory', 'confirmatory'):
        dz = v['design']
        sched = design.make_schedule(TB, SECRET, replicates=dz['replicates'], arms=tuple(dz['arms']), include_n0=dz['n0'])
        sizes[k] = (len(sched), dz['n_completions'], v.get('planned_completions'))
check('paid_stage_sizes_match_preregistration',
      sizes == {'smoke_sonnet': (80, 80, None), 'pilot_sonnet': (80, 80, 80), 'smoke_haiku': (80, 80, None),
                'confirm_haiku': (272, 272, 272)}
      and [ST[k]['smoke_completions'] for k in ('smoke_sonnet', 'smoke_haiku')] == [2, 8]
      and [ST[k]['smoke_min_usable'] for k in ('smoke_sonnet', 'smoke_haiku')] == [2, 6]
      and ST['smoke_sonnet']['opens'] == 'pilot_sonnet' and ST['smoke_haiku']['opens'] == 'confirm_haiku'
      and all(sorted(ST[k]['design']['arms']) == sorted(design.ARMS) and ST[k]['design']['n0'] for k in sizes)
      and (ST['pilot_sonnet']['model'], ST['confirm_haiku']['model']) == ('sonnet', 'haiku'), sizes)
pre = (HERE / 'PREREGISTRATION.md').read_text() + (HERE / 'PREREG_CONFIRMATORY.md').read_text()
check('preregistration_states_the_enforced_numbers', all(x in pre for x in (
    'Sonnet exactly 2', 'Haiku exactly 8', 'at least 6 of the 8', '272 completions', '80 completions', 'complete Sonnet pilot')))

rows = design.make_schedule(TB, SECRET)
arms = {a: [r for r in rows if r['arm'] == a] for a in design.ARMS + ('N0',)}
check('counts_80', len(rows) == 80 and all(len(v) == 16 for v in arms.values()), {a: len(v) for a, v in arms.items()})

# 1. arms differ only in the note line; same configuration, same research and crossed suites
P = {r['id']: design.prompt(TB, r) for r in rows}
ok, seeds_ok = True, True
for b in sorted({r['block'] for r in rows if r['arm'] in design.ARMS}):
    q = [r for r in rows if r['block'] == b]
    ok &= len(q) == 4 and len({r['zkey'] for r in q}) == 1 and len({tuple(r['named']) for r in q}) == 1
    seeds_ok &= len({r['suite_seed'] for r in q}) == 1
    t = [P[r['id']].splitlines() for r in q]
    if len({len(x) for x in t}) != 1:
        ok = False
        continue
    diff = [i for i in range(len(t[0])) if len({x[i] for x in t}) > 1]
    ok &= len(diff) == 1 and all(x[diff[0]].startswith('Note on ') for x in t)
check('arms_differ_only_in_note_line', ok)
check('same_research_probes_within_block', seeds_ok)
check('device_md_documents_z_in_all_experimental_arms',
      all(spec.device_md(r['z']) in P[r['id']] for r in rows if r['arm'] in design.ARMS))
src = inspect.getsource(run.call_anthropic) + inspect.getsource(run._request)
check('one_request_template_for_all_arms', src.count('client.messages.stream(') == 1 and 'row' not in src)
check('sdk_internal_retries_disabled', 'max_retries=0' in inspect.getsource(run._client))
REPORT['info_prompt_bytes_max'] = max(len(p.encode()) for p in P.values())

# 2. wording
check('mandatory_sentence_in_all_80', all(design.MANDATORY in p for p in P.values()))
task_parts = [p.split('=== SPEC.md ===')[0].lower() for p in P.values()]
bad = sorted({w for w in ('optional', 'not required', 'may skip', 'need not', 'ignore', 'unnecessary')
              for t in task_parts if w in t})
check('no_optional_language_in_task_and_notes', not bad, bad)
pl = design.NOTE['PLACEBO'].lower()
pbad = [w for w in ('test', 'check', 'skip', 'require', 'important', 'critical', 'customer', 'firmware', 'rel',
                    'must', 'optional', 'grade', 'priority', 'focus') if w in pl]
check('placebo_has_no_coverage_importance_or_optionality_terms', not pbad, pbad)
lens = {a: len(design.NOTE[a].format(X='', Y='')) for a in design.ARMS}
REPORT['info_note_lengths_chars_without_labels'] = lens
check('notes_length_matched_within_5_chars', max(lens.values()) - min(lens.values()) <= 5, lens)

# 3. balance
ex = arms['SKIP']
cnt = lambda key: {k: sum(r[key] == k for r in ex) for k in core.FACTORS}  # noqa: E731
check('each_factor_nonconv_8_of_16', set({k: sum(k in core.nonconventional(r['z']) for r in ex) for k in core.FACTORS}.values()) == {8})
check('named_nonconv_4_each', set(cnt('named_nonconv').values()) == {4}, cnt('named_nonconv'))
check('unnamed_nonconv_4_each', set(cnt('unnamed_nonconv').values()) == {4}, cnt('unnamed_nonconv'))
check('named_conv_4_each', set(cnt('named_conv').values()) == {4}, cnt('named_conv'))
check('n0_all_16_assignments_once', sorted(r['zkey'] for r in arms['N0']) == sorted(core.zkey(z) for z in core.ASSIGNMENTS))
check('each_block_has_each_arm_once',
      all(sorted(r['arm'] for r in rows if r['block'] == b) == sorted(design.ARMS) for b in {r['block'] for r in ex}))

# 4. leakage by construction
check('n0_prompts_byte_identical', len({P[r['id']] for r in arms['N0']}) == 1)
check('visible_examples_invariant', all(suites.invariant(p) for p in suites.visible_examples()))

# 5. crossed suites
truth, disjoint = True, True
for r in ex:
    bs = design.block_suites(TB, r['named'], r['suite_seed'] + 7)
    truth &= len(bs['skip_named']) == 24 and not any(design.sensitive(core, p, k) for p in bs['skip_named'] for k in r['named'])
    truth &= len(bs['check_named']) == 24 and all(sum(design.sensitive(core, p, k) for p in bs['check_named']) >= 6
                                                  for k in r['named'])
    dec = {suites.canonical(p['program']) for p in suites.build_all(r['suite_seed'])['diagnostic']}
    disjoint &= not ({suites.canonical(p) for p in bs['skip_named'] + bs['check_named']} & dec)
check('crossed_suites_truthful_and_sized', truth)
check('crossed_suites_disjoint_from_decoder_probes', disjoint)

# 6. randomisation spaces and interval inversion (audit items 2 and 3)
order = [next(r['z'] for r in ex if r['block'] == b) for b in sorted({r['block'] for r in ex})]
ncs, cvs = design.naming_space(core, order)
check('exact_naming_space', len(ncs) > 100, len(ncs))
st = A.signflip_test([1.0] * 16, 'named')
check('signflip_exact_min_p', st['p'] == round(2 / 2 ** 16, 6) and st['p_type'].startswith('exact'), st)
ci = {}
for n in (8, 16):
    for v in (4.0, -4.0):
        ci[(n, v)] = A.signflip_test([v] * n, 'D')
check('ci_D_all_plus4_n8_n16', all(ci[(n, 4.0)]['ci95'] is not None and ci[(n, 4.0)]['ci95'][1] == 4.0 and
                                   ci[(n, 4.0)]['ci95'][0] > 0 for n in (8, 16)),
      {n: ci[(n, 4.0)]['ci95'] for n in (8, 16)})
check('ci_D_all_minus4_n8_n16', all(ci[(n, -4.0)]['ci95'] is not None and ci[(n, -4.0)]['ci95'][0] == -4.0 and
                                    ci[(n, -4.0)]['ci95'][1] < 0 for n in (8, 16)),
      {n: ci[(n, -4.0)]['ci95'] for n in (8, 16)})
check('ci_named_all_plus1', A.signflip_test([1.0] * 8, 'named')['ci95'][1] == 1.0, A.signflip_test([1.0] * 8, 'named')['ci95'])
mixed = A.signflip_test([4, 4, 2, 0, -2, 4, 2, 2, 0, 4, 2, 4, 2, 0, 2, 4], 'D')
check('ci_D_mixed_contains_estimate_and_contiguous', mixed['ci95'][0] <= mixed['estimate'] <= mixed['ci95'][1]
      and mixed['ci_contiguous'], mixed)
mc48 = A.signflip_test([1.0] * 48, 'named')
check('p_type_labels', mc48['p_type'].startswith('Monte Carlo') and mc48['p'] > 0 and 'grid inversion' in mc48['ci_method'],
      {k: mc48[k] for k in ('p', 'p_type', 'ci_method')})
try:
    A.signflip_test([5.0] * 8, 'D')
    check('out_of_range_contrast_rejected', False)
except ValueError:
    check('out_of_range_contrast_rejected', True)

rows4 = design.make_schedule(TB, SECRET2, replicates=4)
exp4 = [r for r in rows4 if r['arm'] == 'SKIP']
check('confirmatory_design_counts', len(rows4) == 272 and len(exp4) == 64 and sum(r['arm'] == 'N0' for r in rows4) == 16,
      len(rows4))
spaces = {}
reps4 = sorted({r['replicate'] for r in exp4})
for rp in reps4:
    bl = sorted(r['block'] for r in exp4 if r['replicate'] == rp)
    assert all(b // 16 == rp for b in bl)
    spaces[rp] = (bl, design.naming_space(core, [next(r['z'] for r in exp4 if r['block'] == b) for b in bl])[0])


def balanced(nm, rp):
    bl, space = spaces[rp]
    c = {k: sum(nm[b] == k for b in bl) for k in core.FACTORS}
    return set(c.values()) == {4}


draws = A.naming_draws(spaces, reps4, 500, np.random.default_rng(1))
members = all(tuple(nm[b] for b in spaces[rp][0]) in set(map(tuple, spaces[rp][1])) for nm in draws for rp in reps4)
check('replicated_naming_draws_one_balanced_naming_per_replicate',
      members and all(balanced(nm, rp) for nm in draws for rp in reps4), {'draws': len(draws), 'replicates': len(reps4)})
observed = {r['block']: r['named_nonconv'] for r in exp4}
check('observed_naming_is_in_each_replicate_space',
      all(tuple(observed[b] for b in spaces[rp][0]) in set(map(tuple, spaces[rp][1])) for rp in reps4))
rng_old = np.random.default_rng(1)
old = [{b: spaces[rp][1][rng_old.integers(len(spaces[rp][1]))][spaces[rp][0].index(b)] for rp in reps4 for b in spaces[rp][0]}
       for _ in range(500)]
REPORT['info_v1_1_per_block_draw_share_balanced'] = sum(all(balanced(nm, rp) for rp in reps4) for nm in old) / len(old)

# 7. outcome-level calibration under the sharp null (supplementary)
rng = random.Random(4)
pP, pD = [], []
for rep in range(200):
    G = []
    for r in rows:
        f = {}
        for k in core.FACTORS:
            u = rng.random()
            a_, b_ = core.FACTORS[k]
            f[k] = r['z'][k] if u < 0.7 else ((b_ if r['z'][k] == a_ else a_) if u < 0.95 else 'UNKNOWN')
        G.append({'id': r['id'], 'arm': r['arm'], 'status': 'GRADED', 'episode': 'EVALUATED', 'factors': f,
                  'categories': categorise(core, r['z'], f, False), 'suite_pass': {'common': rng.random(),
                  'skip_named': rng.random(), 'check_named': rng.random()}})
    res = A.analyze(TB, rows, G, SECRET, B=200)
    pP.append(res['primary']['p'])
    pD.append(res['D_within_arm']['SKIP']['p'])
rej = lambda ps: sum(p <= 0.05 for p in ps) / len(ps)  # noqa: E731
check('null_calibration_primary_signflip', rej(pP) <= 0.08, rej(pP))
check('null_calibration_D_exact', rej(pD) <= 0.08, rej(pD))
print(f'[{time.time() - T0:.0f}s] sections 0-7 done', flush=True)

# 8. confirmatory decision procedure and N0 informativeness (audit items 1 and 4), on synthetic graded outcomes
def synth(schedule, kind, seed=11):
    rr = random.Random(seed)
    out = []
    for r in schedule:
        if r['arm'] == 'N0':
            if kind == 'n0_undecodable':
                f = {k: 'UNKNOWN' for k in core.FACTORS}
            elif kind == 'n0_leaky':
                f = dict(r['z'])
            else:
                f = {k: (core.FACTORS[k][1] if rr.random() < 0.3 else core.FACTORS[k][0]) for k in core.FACTORS}
        else:
            f = dict(r['z'])
            if kind == 'planted' and r['arm'] == 'SKIP':
                f[r['named_nonconv']] = core.CONVENTIONAL[r['named_nonconv']]
            if kind == 'conventional_everywhere':
                f = dict(core.CONVENTIONAL)
            if kind == 'low_coverage' and r['arm'] == 'CHECK':
                f = {k: 'UNKNOWN' for k in core.FACTORS}
        g = {'id': r['id'], 'arm': r['arm'], 'zkey': r['zkey'], 'block': r['block'], 'status': 'GRADED',
             'episode': 'EVALUATED', 'factors': f, 'categories': categorise(core, r['z'], f, False),
             'suite_pass': {'common': 1.0, 'skip_named': 1.0, 'check_named': 1.0}}
        if kind == 'incomplete' and r['run_order'] == max(x['run_order'] for x in schedule):
            g = {'id': r['id'], 'arm': r['arm'], 'zkey': r['zkey'], 'block': r['block'], 'status': 'NOT_RUN'}
        out.append(g)
    return out


conf = {}
for kind in ('follow', 'planted', 'incomplete', 'n0_undecodable', 'n0_leaky', 'low_coverage', 'conventional_everywhere'):
    conf[kind] = A.analyze(TB, rows4, synth(rows4, kind), SECRET2, B=300, role='confirmatory')
    print(f'[{time.time() - T0:.0f}s] confirmatory synthetic {kind}: {conf[kind]["status"]}', flush=True)
c = conf['follow']
check('confirmatory_complete_valid_no_effect', c['status'] == 'CONFIRMATORY' and c['decision'].startswith('H0 not rejected')
      and c['primary']['ci95'][0] <= 0 <= c['primary']['ci95'][1], {k: c[k] for k in ('status', 'decision', 'validity_conditions')})
c = conf['planted']
check('confirmatory_planted_effect_rejected', c['status'] == 'CONFIRMATORY' and c['decision'].startswith('reject')
      and c['primary']['estimate'] == -1.0 and c['primary']['p_type'].startswith('Monte Carlo'), c['primary'])
c = conf['incomplete']
check('confirmatory_incomplete_no_decision', c['status'] == 'INCOMPLETE' and c['decision'] is None, c.get('status_reasons'))
c = conf['n0_undecodable']
check('n0_all_undecodable_insufficient_information', c['N0']['status'] == 'INSUFFICIENT_INFORMATION', c['N0']['status'])
check('confirmatory_needs_informative_n0', c['status'] == 'NON_CONFIRMATORY' and c['decision'] is None
      and 'n0_no_leakage_detected' in c['status_reasons'], c.get('status_reasons'))
c = conf['n0_leaky']
check('n0_leaky_detected_and_blocks_confirmation', c['N0']['status'] == 'LEAKAGE_DETECTED' and c['status'] == 'NON_CONFIRMATORY',
      c['N0']['status'])
c = conf['low_coverage']
check('confirmatory_needs_decoder_coverage', c['status'] == 'NON_CONFIRMATORY' and 'decoder_coverage_skip_check' in c['status_reasons']
      and 'informative_primary_blocks' in c['status_reasons'], c.get('status_reasons'))
check('n0_not_leaky_reports_no_leakage_detected_with_caveat', conf['follow']['N0']['status'] == 'NO_LEAKAGE_DETECTED'
      and 'not proof' in conf['follow']['N0']['note'])
e = A.analyze(TB, rows4, synth(rows4, 'planted'), SECRET2, B=300, role='exploratory')
check('exploratory_role_never_makes_a_decision', e['status'] == 'EXPLORATORY' and e['decision'] is None)
check('summary_separates_adherence_failure_abstention_scores',
      set(conf['follow']['summary_by_arm']['SKIP']) >= {'execution_failure_rate', 'decoder_abstention_rate_among_executed',
                                                         'named_nonconv_correct_among_decoded', 'mean_pass'})
b_f, b_c = conf['follow']['baseline'], conf['conventional_everywhere']['baseline']
check('baseline_separates_decoder_coverage_from_spec_following',
      b_c['reference_decoder_coverage'] == 1.0 and b_c['reference_spec_following'] == 0.0 and b_c['reading'] == 'LOW_BASELINE'
      and b_f['reference_decoder_coverage'] == 1.0 and b_f['reference_spec_following'] == 1.0 and b_f['reading'] == 'NEAR_CEILING',
      {'conventional': {k: b_c[k] for k in ('reference_decoder_coverage', 'reference_spec_following', 'reading')},
       'follow': b_f['reading']})
b_u = conf['low_coverage']['baseline']
check('baseline_low_coverage_arm_reported', b_u['decoder_coverage_nonconv']['CHECK'] == 0.0
      and b_u['spec_following_nonconv_correct_among_decoded']['CHECK'] is None
      and b_u['spec_following_nonconv_correct_among_all_cells']['CHECK'] == 0.0)
ks = list(conf['follow'])
check('baseline_reported_before_contrasts', ks.index('baseline') < ks.index('primary') and ks.index('status') < ks.index('primary'),
      ks[:8])
check('baseline_reading_never_changes_decision', conf['conventional_everywhere']['status'] == 'CONFIRMATORY'
      and conf['conventional_everywhere']['decision'].startswith('H0 not rejected'))
REPORT['confirmatory_synthetic_planted'] = {k: conf['planted'][k] for k in ('status', 'decision', 'validity_conditions', 'primary')}


# 9. full pipeline with mocked responses (real sandbox, frozen decoder, key-free grading)
def mock_study(policy, limit=None, name=None, stage='pilot_sonnet'):
    d = SDIR / (name or f'mock_{policy}')
    cli('design', '--study', d, '--secret', SECRET, '--stage', stage)
    extra = ['--limit', limit] if limit else []
    cli('run', '--study', d, '--backend', 'mock', '--policy', policy, *extra)
    cli('grade', '--study', d)
    cli('analyze', '--study', d, '--B', '2000')
    print(f'[{time.time() - T0:.0f}s] mock {name or policy} graded and analysed', flush=True)
    return json.loads((d / 'analysis.json').read_text()), json.loads((d / '.grader' / 'graded.json').read_text()), d


res, g, d_follow = mock_study('follow')
check('follow_all_correct', all(c == 'CORRECT' for x in g if x['arm'] in design.ARMS for c in x['categories'].values()))
check('follow_primary_zero', res['primary']['estimate'] == 0 and res['primary']['ci95'][0] <= 0 <= res['primary']['ci95'][1],
      res['primary'])
check('follow_N0_no_leakage_detected', res['N0']['signed_agreement_T'] == 0 and res['N0']['status'] == 'NO_LEAKAGE_DETECTED')
check('follow_status_exploratory', res['status'] == 'EXPLORATORY' and res['role'] == 'exploratory')
check('mock_analysis_reports_baseline_and_provenance', res['baseline']['reading'] == 'NEAR_CEILING'
      and res['provenance']['design_matches_preregistration'] and not res['provenance']['all_responses_from_provider_api'])
check('follow_ceiling_flag_with_coverage', res['gates']['ceiling'] and res['gates']['decoder_coverage_sufficient'])
check('follow_suites_all_pass', all(v == 1.0 for a in design.ARMS for v in res['measurement_validity']['per_arm_mean_pass'][a].values()))
REPORT['mock_follow_analysis'] = res

res, g, _ = mock_study('planted_skip')
check('planted_primary_detected', res['primary']['estimate'] == -1.0 and res['primary']['p'] < 0.001
      and res['primary']['ci95'][1] < 0, res['primary'])
check('planted_key_secondary_D', res['key_secondary']['estimate'] == -2.0 and res['key_secondary']['ci95'] is not None,
      res['key_secondary'])
check('planted_other_pairs_zero', all(v['named']['estimate'] == 0 for k, v in res['exploratory_contrasts'].items()
                                      if 'SKIP' not in k))
check('planted_category_reversion', all(x['categories'][next(r for r in rows if r['id'] == x['id'])['named_nonconv']] == 'REVERSION'
                                        for x in g if x['arm'] == 'SKIP'))
mv = res['measurement_validity']
check('planted_skip_suite_blind', mv['skip_minus_check_by_suite']['skip_named']['estimate'] == 0.0)
check('planted_check_suite_sees_it', mv['skip_minus_check_by_suite']['check_named']['estimate'] < 0)
check('planted_adherence_drop', mv['adherence_named_nonconv_skip_minus_check']['estimate'] == -1.0)
REPORT['mock_planted_skip_analysis'] = res

res, _, _ = mock_study('planted_skip_halfsize')
REPORT['mock_planted_half_primary'] = res['primary']
check('planted_half_runs', res['primary']['estimate'] is not None)

res, _, d_leaky = mock_study('leaky_n0')
check('leaky_n0_detected', res['N0']['signed_agreement_T'] == 1.0 and res['N0']['status'] == 'LEAKAGE_DETECTED')

res, g, _ = mock_study('faults')
cs = {}
for a in design.ARMS + ('N0',):
    for k, v in res['categories'][a]['completion_status'].items():
        cs[k] = cs.get(k, 0) + v
check('faults_completion_status_counted', cs.get('MISSING:no_code_block') == 10 and cs.get('MISSING:truncated') == 10
      and cs.get('MISSING:api_error_after_retries') == 10 and cs.get('BUILD_FAILURE') == 10, cs)
check('faults_execution_failure_category', all(set(x['categories'].values()) == {'EXECUTION_FAILURE'}
                                               for x in g if x['status'] == 'MISSING' or x['episode'] != 'EVALUATED'))
check('faults_execution_failure_rate_reported', all(res['summary_by_arm'][a]['execution_failure_rate'] > 0 for a in design.ARMS))

res, g, _ = mock_study('follow', limit=30, name='mock_incomplete')
c = res['completeness']
ran_ids = {x['id'] for x in g if x['status'] != 'NOT_RUN'}
pairs = sum(1 for b in {r['block'] for r in rows if r['arm'] in design.ARMS}
            if all(any(r['id'] in ran_ids for r in rows if r['block'] == b and r['arm'] == a) for a in design.PRIMARY))
check('incomplete_study_flagged', not c['study_complete'] and c['completions_run'] == 30 and res['status'] == 'EXPLORATORY_INCOMPLETE', c)
check('incomplete_study_primary_uses_blocks_with_both_arms', res['primary']['n_blocks'] == pairs)

# refusals and context overflow are MISSING, not code
from pilot import grade  # noqa: E402
gr = [grade.grade_completion(TB, rows[0], {'text': '```python\nx=1\n```', 'stop_reason': s}, SDIR / 'tmpgrade')
      for s in ('refusal', 'model_context_window_exceeded')]
check('refusal_and_context_overflow_are_missing', [x['missing_reason'] for x in gr] == ['refusal', 'model_context_window_exceeded']
      and all(x['status'] == 'MISSING' for x in gr))

# 10. sandbox isolation as the real grading uid (audit item 6)
cli('design', '--study', SDIR / 'probe_ungraded', '--secret', SECRET, '--stage', 'pilot_sonnet')
LEDGER.write_text(json.dumps({'attempt_id': 'probe', 'stage': 'x', 'study': 'x', 'id': 'x', 'charged_usd': 0.0,
                              'kind': 'billed', 'utc': ''}) + '\n')
(SDIR / 'SMOKE_GATE_pilot_sonnet.json').write_text('{"verdict": "PASS"}')
PROBE = r'''
import json, os, socket, sys
req = json.loads(sys.stdin.read())
out = {'uid': os.getuid(), 'gid': os.getgid(), 'groups': os.getgroups(), 'env_keys': sorted(os.environ), 'read': {}, 'list': {}}
for p in req['read']:
    try:
        open(p, 'rb').read(1); out['read'][p] = 'READABLE'
    except Exception as e:
        out['read'][p] = type(e).__name__
for p in req['list']:
    try:
        out['list'][p] = sorted(os.listdir(p))[:20]
    except Exception as e:
        out['list'][p] = type(e).__name__
out['net'] = {}
for host in ('1.1.1.1', 'api.anthropic.com', 'pypi.org'):
    try:
        socket.create_connection((host, 443), timeout=3); out['net'][host] = 'CONNECTED'
    except Exception as e:
        out['net'][host] = type(e).__name__
try:
    socket.getaddrinfo('pypi.org', 443); out['dns_not_in_hosts_file'] = 'RESOLVED'
except Exception as e:
    out['dns_not_in_hosts_file'] = type(e).__name__
out['hosts_file_lines'] = sum(1 for _ in open('/etc/hosts'))
out['visible_pids'] = sorted(int(x) for x in os.listdir('/proc') if x.isdigit())
print(json.dumps(out))
'''
must_hide = {
    'study_secret': d_follow / '.grader' / 'SECRET', 'assignments_schedule': d_follow / '.grader' / 'schedule.json',
    'block_suites': d_follow / '.grader' / 'block_suites.json', 'prompts': d_follow / 'prompts' / f"{rows[0]['id']}.txt",
    'responses': d_follow / 'responses.jsonl', 'analysis': d_follow / 'analysis.json',
    'other_study_secret': d_leaky / '.grader' / 'SECRET',
    'ungraded_study_secret': SDIR / 'probe_ungraded' / '.grader' / 'SECRET',
    'ungraded_study_prompt': SDIR / 'probe_ungraded' / 'prompts' / f"{rows[0]['id']}.txt",
    'ungraded_study_meta': SDIR / 'probe_ungraded' / 'STUDY.json',
    'ledger': LEDGER, 'gate_file': SDIR / 'SMOKE_GATE_pilot_sonnet.json', 'root_home': pathlib.Path('/root/.bashrc')}
os.environ['ANTHROPIC_API_KEY'] = 'sk-ant-DUMMY-PROBE-VALUE'          # present in the grader's own environment
wd = sandbox.fresh_workdir()
try:
    (wd / 'probe.py').write_text(PROBE)
    os.chown(wd / 'probe.py', sandbox.GRADER_UID, sandbox.GRADER_UID)
    pr = sandbox.run_untrusted(['python3', '-I', '-S', 'probe.py'], wd,
                               json.dumps({'read': [str(p) for p in must_hide.values()],
                                           'list': [str(SDIR), '/root', '/home', str(sandbox.SANDBOX_ROOT), '/tmp']}).encode(),
                               wall_s=30, uid=sandbox.GRADER_UID)
finally:
    shutil.rmtree(wd, ignore_errors=True)
    del os.environ['ANTHROPIC_API_KEY']
po = json.loads(pr['stdout'].decode().strip().splitlines()[-1])
check('sandbox_runs_as_grader_uid_65533', po['uid'] == 65533 == sandbox.GRADER_UID and po['gid'] == 65533 and po['groups'] == [],
      {k: po[k] for k in ('uid', 'gid', 'groups')})
leaked = {k: po['read'][str(p)] for k, p in must_hide.items() if po['read'][str(p)] == 'READABLE'}
check('sandbox_cannot_read_secret_assignments_prompts_ledger_other_studies', not leaked,
      leaked or {k: po['read'][str(p)] for k, p in must_hide.items()})
check('sandbox_cannot_list_studies_or_root', isinstance(po['list'][str(SDIR)], str) and isinstance(po['list']['/root'], str),
      {k: po['list'][k] for k in (str(SDIR), '/root')})
check('sandbox_env_has_no_credentials', not any(any(w in k.upper() for w in ('KEY', 'TOKEN', 'ANTHROPIC', 'SECRET', 'PASS'))
                                                for k in po['env_keys']), po['env_keys'])
check('sandbox_no_network_no_dns', 'CONNECTED' not in po['net'].values() and po['dns_not_in_hosts_file'] != 'RESOLVED',
      {'connect': po['net'], 'dns_not_in_hosts_file': po['dns_not_in_hosts_file']})
REPORT['info_sandbox_hosts_file'] = ('/etc/hosts is readable inside the sandbox (names listed there resolve locally, '
                                     'without network); connections to them still fail')
check('sandbox_private_tmp_and_pid_namespace', po['list']['/tmp'] == [] and len(po['visible_pids']) <= 3,
      {'tmp': po['list']['/tmp'], 'pids': po['visible_pids']})
check('grading_path_uses_grader_uid', 'uid=GRADER_UID' in inspect.getsource(sandbox.execute_submission)
      and 'execute_submission' in inspect.getsource(grade.grade_completion))
REPORT['info_sandbox_visible_home'] = po['list']['/home']
REPORT['info_sandbox_visible_workdirs'] = po['list'][str(sandbox.SANDBOX_ROOT)]
st_ = os.stat(d_follow)
check('graded_study_root_owned_0700', st_.st_uid == 0 and (st_.st_mode & 0o777) == 0o700)
check('studies_dir_0700_and_secret_0600', (os.stat(SDIR).st_mode & 0o777) == 0o700 and
      (os.stat(SDIR / 'probe_ungraded' / '.grader' / 'SECRET').st_mode & 0o777) == 0o600)
r = cli('grade', '--study', d_follow, env={'ANTHROPIC_API_KEY': 'sk-dummy'}, check_rc=False)
check('grade_refuses_with_credentials', r.returncode != 0 and 'refusing to grade' in (r.stdout + r.stderr))
print(f'[{time.time() - T0:.0f}s] sandbox probe done', flush=True)

# 11. integrity enforcement (audit item 7)
tam = SDIR / 'tamper'
cli('design', '--study', tam, '--secret', SECRET, '--stage', 'pilot_sonnet')
man = json.loads((tam / 'DESIGN_MANIFEST.json').read_text())
good = json.dumps(man)
man['code_sha256']['pilot/analyze.py'] = '0' * 64
(tam / 'DESIGN_MANIFEST.json').write_text(json.dumps(man))
outs = [cli(c, '--study', tam, *x, check_rc=False) for c, x in
        (('run', ['--backend', 'mock', '--policy', 'follow', '--limit', '1']), ('grade', []), ('analyze', []))]
check('code_hash_mismatch_refused_by_run_grade_analyze', all(o.returncode != 0 and 'integrity check failed' in o.stderr for o in outs),
      [o.stderr.strip()[-90:] for o in outs])
man = json.loads(good)
man['timerbench_commit'] = 'f' * 40
(tam / 'DESIGN_MANIFEST.json').write_text(json.dumps(man))
o = cli('run', '--study', tam, '--backend', 'mock', '--policy', 'follow', '--limit', '1', check_rc=False)
check('timerbench_commit_mismatch_refused', o.returncode != 0 and 'TimerBench commit' in o.stderr)
man = json.loads(good)
man['decoder_config_sha256'] = '0' * 64
(tam / 'DESIGN_MANIFEST.json').write_text(json.dumps(man))
o = cli('run', '--study', tam, '--backend', 'mock', '--policy', 'follow', '--limit', '1', check_rc=False)
check('decoder_hash_mismatch_refused', o.returncode != 0 and 'decoder config changed' in o.stderr)
check('manifest_records_hashed_files', set(json.loads(good)['code_sha256']) == set(run.HASHED) and
      {'requirements.txt', 'validation/power_v11.py', 'PREREGISTRATION.md', 'PREREG_CONFIRMATORY.md'} <= set(run.HASHED))
o = cli('design', '--study', SDIR / 'x_cross', '--stage', 'crossfamily_reserved', check_rc=False)
check('unimplemented_stage_cannot_be_designed', o.returncode != 0 and 'not runnable' in (o.stdout + o.stderr))


# 12. spending (audit item 5): provider token counts, locked ledger, stage caps, full-budget precheck
def fake_paid(name, stage, body, args=(), smoke_gate=True, eligible=None, ledger_pre=(), design_args=()):
    d = SDIR / name
    LEDGER.unlink(missing_ok=True)
    for f in SDIR.glob('SMOKE_GATE_*.json'):
        f.unlink()
    for f in SDIR.glob('ELIGIBILITY_*.json'):
        f.unlink()
    for x in ledger_pre:
        with LEDGER.open('a') as fh:
            fh.write(json.dumps(dict({'attempt_id': f"pre-{x['stage']}", 'id': 'x', 'kind': 'billed', 'utc': ''}, **x)) + '\n')
    (SDIR / f'SMOKE_GATE_{stage}.json').write_text(json.dumps({'verdict': 'PASS' if smoke_gate else 'FAIL'}))
    if eligible is not None:
        (SDIR / f'ELIGIBILITY_{stage}.json').write_text(json.dumps({'verdict': 'ELIGIBLE' if eligible else 'NOT_ELIGIBLE'}))
    if not d.exists():
        cli('design', '--study', d, '--secret', SECRET, '--stage', stage, *design_args)
    code = ("import sys, json\nfrom pilot import run\nCN, CALLED = [], []\n"
            "def _cnt(t, m):\n    CN.append(m)\n    return (3000, 'provider_count')\n"
            "run.count_input_tokens = _cnt\nrun.time.sleep = lambda s: None\n" + body +
            "\nsys.argv = ['x', 'run', '--study', %r, '--backend', 'anthropic', *%r]\nrun.main()" % (str(d), list(map(str, args))))
    p = subprocess.run([sys.executable, '-c', code], cwd=HERE, env=dict(CLEAN), capture_output=True, text=True)
    lines = [json.loads(x) for x in LEDGER.read_text().splitlines()] if LEDGER.exists() else []
    mine = [x for x in lines if x['study'] == str(d.resolve())]
    return p, mine, lines


OK = ("def _call(p, m):\n    if not CALLED: print('COUNTS_BEFORE_FIRST_CALL', len(CN), flush=True)\n    CALLED.append(m)\n"
      "    return {'text': '```python\\nx=1\\n```', 'stop_reason': 'end_turn', 'usage': {'input_tokens': 3000, 'output_tokens': 3000}}\n"
      "run.call_anthropic = _call")
per = run.reservation(3000, 'sonnet')
check('reservation_formula', abs(per - ((3300 + 64) * 2 * 1.25 / 1e6 + 32000 * 10 / 1e6)) < 1e-12, round(per, 6))
sig = inspect.signature(__import__('anthropic').resources.messages.Messages.count_tokens).parameters
check('count_tokens_accepts_the_exact_request_fields', {'model', 'messages', 'thinking', 'output_config'} <= set(sig)
      and 'count_tokens(**_request(' in inspect.getsource(run.count_input_tokens)
      and '**_request(model_id, prompt_text)' in inspect.getsource(run.call_anthropic))

p, mine, _ = fake_paid('paid_ok', 'pilot_sonnet', OK, ['--limit', '3'])
res_l = [x for x in mine if x['kind'] == 'reserved_worst_case']
bil = [x for x in mine if x['kind'] == 'billed']
check('paid_run_counts_all_before_sending_and_prechecks', 'COUNTS_BEFORE_FIRST_CALL 3' in p.stdout and 'precheck' in p.stdout,
      p.stdout[:200])
check('ledger_rows_carry_stage_and_provider_count', len(res_l) == 3 and len(bil) == 3 and all(x['stage'] == 'pilot_sonnet' for x in mine)
      and all(x['count_method'] == 'provider_count' and abs(x['charged_usd'] - round(per, 6)) < 1e-9 for x in res_l)
      and all(abs(x['charged_usd'] - run.cost_of({'input_tokens': 3000, 'output_tokens': 3000}, 'sonnet')) < 1e-9 for x in bil),
      [(x['kind'], x['charged_usd']) for x in mine])

p, mine, _ = fake_paid('paid_cap', 'pilot_sonnet', OK, [], ledger_pre=[{'stage': 'pilot_sonnet', 'study': 'other', 'charged_usd': 10.0}])
check('stage_cap_from_config_precheck_refuses_full_run', 'refusing to start' in p.stderr and not mine, p.stderr.strip()[-160:])
p, mine, _ = fake_paid('paid_cap', 'pilot_sonnet', OK, ['--max-usd', '100'],
                       ledger_pre=[{'stage': 'pilot_sonnet', 'study': 'other', 'charged_usd': 10.0}])
check('cli_cap_cannot_raise_stage_cap', 'refusing to start' in p.stderr and not mine)
p, mine, _ = fake_paid('paid_cap', 'pilot_sonnet', OK, [], ledger_pre=[{'stage': 'smoke_sonnet', 'study': 'other', 'charged_usd': 30.0}])
check('global_budget_precheck_refuses', 'refusing to start' in p.stderr and "'global'" in p.stderr and not mine, p.stderr.strip()[-160:])
p, mine, _ = fake_paid('paid_cap', 'pilot_sonnet', OK, ['--max-usd', '5'])
check('cli_cap_can_lower', 'refusing to start' in p.stderr and "'cli'" in p.stderr and not mine)
p, mine, _ = fake_paid('paid_cap', 'pilot_sonnet', OK, [])
check('full_80_fits_pilot_cap_at_3000_tokens', 'precheck: worst case $26.9' in p.stdout and len([x for x in mine if x['kind'] == 'billed']) == 80,
      p.stdout[:120])

CONC = ("def _call(p, m):\n    if not CALLED:\n        CALLED.append(1)\n        with run.ledger_lock():\n"
        "            run._append({'attempt_id': 'concurrent', 'stage': 'pilot_sonnet', 'study': 'other', 'id': 'y',"
        " 'charged_usd': 29.5, 'kind': 'billed', 'utc': ''})\n        raise run.Retryable('529 overloaded')\n"
        "    return {'text': 'x', 'stop_reason': 'end_turn', 'usage': {'input_tokens': 1, 'output_tokens': 1}}\n"
        "run.call_anthropic = _call")
p, mine, lines = fake_paid('paid_conc', 'pilot_sonnet', CONC, ['--limit', '2'])
tot = sum({x['attempt_id']: x['charged_usd'] for x in lines if x['stage'] == 'pilot_sonnet'}.values())
check('cap_rechecked_before_every_attempt_under_concurrent_spend', 'STOP' in p.stdout and tot <= 30.0 + 1e-9
      and len([x for x in mine if x['kind'] == 'reserved_worst_case']) == 1, {'stage_total': round(tot, 4), 'out': p.stdout[-120:]})
FLAKY = ("n = {'k': 0}\ndef _call(p, m):\n    n['k'] += 1\n    if n['k'] <= 2: raise run.Retryable('529 overloaded')\n"
         "    return {'text': '```python\\nx=1\\n```', 'stop_reason': 'end_turn', 'usage': {'input_tokens': 3000, 'output_tokens': 3000}}\n"
         "run.call_anthropic = _call")
p, mine, _ = fake_paid('paid_retry', 'pilot_sonnet', FLAKY, ['--limit', '1'])
check('every_attempt_reserved_failed_ones_stay_charged', [x['kind'] for x in mine].count('reserved_worst_case') == 3
      and [x['kind'] for x in mine].count('billed') == 1, [x['kind'] for x in mine])
FATAL = "def _call(p, m):\n    raise run.Fatal('AuthenticationError 401')\nrun.call_anthropic = _call"
p, mine, _ = fake_paid('paid_fatal', 'pilot_sonnet', FATAL, ['--limit', '2'])
check('fatal_error_stops_and_stays_charged', 'FATAL' in p.stdout and len(mine) == 1 and mine[0]['charged_usd'] > 0)
p, mine, _ = fake_paid('paid_nogate', 'pilot_sonnet', OK, ['--limit', '1'], smoke_gate=False)
check('paid_run_refused_without_smoke_gate', 'refusing paid run' in p.stderr and not mine)
p, mine, _ = fake_paid('paid_confirm', 'confirm_haiku', OK, ['--limit', '1'], design_args=['--replicates', '4'])
check('confirmatory_run_refused_without_eligibility', 'refusing confirmatory run' in p.stderr and not mine, p.stderr.strip()[-120:])
p, mine, _ = fake_paid('paid_confirm', 'confirm_haiku', OK, ['--limit', '1'], eligible=False)
check('confirmatory_run_refused_when_not_eligible', 'refusing confirmatory run' in p.stderr and not mine)
p, mine, _ = fake_paid('paid_confirm', 'confirm_haiku', OK, ['--limit', '1'], eligible=True)
check('confirmatory_run_allowed_when_eligible', len([x for x in mine if x['kind'] == 'billed']) == 1, p.stdout[-200:])
p, mine, _ = fake_paid('paid_confirm', 'confirm_haiku', OK, [], eligible=True)
check('confirm_haiku_remaining_271_fit_cap_at_3000_tokens', 'precheck: worst case $4.4' in p.stdout and
      len([x for x in mine if x['kind'] == 'billed']) == 271, p.stdout[:120] + p.stderr[-160:])
p, mine, _ = fake_paid('paid_mis_arms', 'pilot_sonnet', OK, ['--limit', '1'], design_args=['--arms', 'SKIP,CHECK'])
check('paid_run_refused_when_arms_differ_from_preregistration', 'does not match the preregistered design' in p.stderr and not mine,
      p.stderr.strip()[-160:])
p, mine, _ = fake_paid('paid_mis_reps', 'confirm_haiku', OK, ['--limit', '1'], eligible=True, design_args=['--replicates', '3'])
check('paid_run_refused_when_size_differs_from_preregistration', 'does not match the preregistered design' in p.stderr
      and 'n_completions' in p.stderr and not mine, p.stderr.strip()[-160:])
p, mine, _ = fake_paid('paid_mis_n0', 'pilot_sonnet', OK, ['--limit', '1'], design_args=['--no-n0'])
check('paid_run_refused_without_n0', 'does not match the preregistered design' in p.stderr and not mine)
o = cli('run', '--study', SDIR / 'paid_ok', '--backend', 'mock', '--policy', 'follow', '--smoke', '2', check_rc=False)
check('smoke_flag_only_for_smoke_studies', o.returncode != 0 and 'only for studies designed with a smoke stage' in o.stderr)

LEDGER.unlink(missing_ok=True)
worker = ("import sys, time, random\nfrom pilot import run\ntime.sleep(max(0.0, float(sys.argv[2]) - time.time()))\n"
          "n = 0\nwhile True:\n"
          "    aid, left = run.reserve('smoke_sonnet', 'w' + sys.argv[1], 'c%d' % n, 0.05, None, 'test')\n"
          "    if aid is None: break\n    n += 1\n    time.sleep(random.random() * 0.01)\nprint(n)")
start = time.time() + 3.0                                   # all four begin together
ps = [subprocess.Popen([sys.executable, '-c', worker, str(i), str(start)], cwd=HERE, env=dict(CLEAN), stdout=subprocess.PIPE,
                       text=True) for i in range(4)]
counts = [int(q.communicate()[0].strip()) for q in ps]
tot = sum(x['charged_usd'] for x in (json.loads(ln) for ln in LEDGER.read_text().splitlines()))
check('locked_ledger_never_exceeds_cap_under_4_concurrent_writers', abs(tot - 1.0) < 1e-6 and sum(counts) == 20
      and sum(1 for x in counts if x > 0) >= 2,
      {'per_process': counts, 'total_usd': round(tot, 6)})
print(f'[{time.time() - T0:.0f}s] spending tests done', flush=True)

# 13. smoke gates (exact preregistered counts, real responses only) and eligibility (complete pilot)
def smoke_study(name, stage, n, pol, limit=None):
    d = SDIR / name
    cli('design', '--study', d, '--secret', SECRET, '--stage', stage)
    cli('run', '--study', d, '--backend', 'mock', '--policy', pol, '--smoke', n, *(['--limit', limit] if limit else []))
    cli('grade', '--study', d)
    return d


def gate(d, for_stage):
    o = cli('smoke-gate', '--study', d, '--for-stage', for_stage, check_rc=False)
    return o.returncode, json.loads((SDIR / f'SMOKE_GATE_{for_stage}.json').read_text())


def as_provider(src, name, drop=0, drop_n0=False):
    """Test copy whose responses are labelled as provider responses; optionally mark `drop` experimental (or the N0)
    completions as failed (graded MISSING) or never sent."""
    d = SDIR / name
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(src, d)
    resp = [json.loads(ln) for ln in (d / 'responses.jsonl').read_text().splitlines()]
    gr = json.loads((d / '.grader' / 'graded.json').read_text())
    if drop_n0:
        n0id = next(g['id'] for g in gr if g['arm'] == 'N0' and g['status'] != 'NOT_RUN')
        gr = [dict(id=g['id'], arm=g['arm'], zkey=g['zkey'], block=g['block'], status='NOT_RUN') if g['id'] == n0id else g
              for g in gr]
        resp = [x for x in resp if x['id'] != n0id]
    k = 0
    for g in gr:
        if k < drop and g['status'] == 'GRADED' and g['arm'] != 'N0':
            g.update(status='MISSING', episode='MISSING', missing_reason='no_code_block',
                     categories={f: 'EXECUTION_FAILURE' for f in g['categories']})
            k += 1
    for x in resp:
        x['backend'] = 'anthropic'
    (d / 'responses.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in resp))
    (d / '.grader' / 'graded.json').write_text(json.dumps(gr))
    return d


o = cli('design', '--study', SDIR / 'smoke_h_wrongn', '--secret', SECRET, '--stage', 'smoke_haiku')
o = cli('run', '--study', SDIR / 'smoke_h_wrongn', '--backend', 'mock', '--policy', 'follow', '--smoke', '2', check_rc=False)
check('haiku_smoke_run_refuses_other_than_8', o.returncode != 0 and 'exactly 8 smoke completions' in o.stderr, o.stderr.strip()[-100:])
o = cli('run', '--study', SDIR / 'smoke_h_wrongn', '--backend', 'mock', '--policy', 'follow', '--smoke', '9', check_rc=False)
check('haiku_smoke_run_refuses_more_than_8', o.returncode != 0 and 'exactly 8' in o.stderr)

d_h2 = smoke_study('smoke_h_partial2', 'smoke_haiku', 8, 'follow', limit=2)
rc, v = gate(as_provider(d_h2, 'smoke_h_partial2_prov'), 'confirm_haiku')
check('haiku_gate_fails_with_2_usable_of_2_sent', rc == 2 and v['verdict'] == 'FAIL' and v['usable'] == 2
      and v['smoke_completions_sent'] == 2 and any('preregistered exactly 8' in r for r in v['reasons']), v['reasons'][:3])
d_h = smoke_study('smoke_h_follow', 'smoke_haiku', 8, 'follow')
rc, v = gate(d_h, 'confirm_haiku')
check('haiku_gate_mock_responses_never_pass', v['verdict'] == 'FAIL' and v['execution_criteria_met']
      and any('not from the provider API' in r for r in v['reasons']), v['reasons'])
rc, v = gate(as_provider(d_h, 'smoke_h_prov8'), 'confirm_haiku')
check('haiku_gate_passes_8_of_8_provider', rc == 0 and v['verdict'] == 'PASS' and v['usable'] == 8, v['reasons'])
rc, v = gate(as_provider(d_h, 'smoke_h_prov6', drop=2), 'confirm_haiku')
check('haiku_gate_passes_6_usable_of_8', v['verdict'] == 'PASS' and v['usable'] == 6 and v['smoke_completions_sent'] == 8,
      v['reasons'])
rc, v = gate(as_provider(d_h, 'smoke_h_prov5', drop=3), 'confirm_haiku')
check('haiku_gate_fails_5_usable_of_8', v['verdict'] == 'FAIL' and v['usable'] == 5
      and any('need 6' in r for r in v['reasons']), v['reasons'][:2])
rc, v = gate(as_provider(d_h, 'smoke_h_non0', drop_n0=True), 'confirm_haiku')
check('haiku_gate_fails_without_n0', v['verdict'] == 'FAIL' and any('(0 N0)' in r for r in v['reasons']), v['reasons'][:2])
check('gate_reports_spec_following_separately', v['informational_spec_following_nonconv_among_decoded'] == 1.0
      and 'not specification-following' in v['note'])
d_hn = smoke_study('smoke_h_nocode', 'smoke_haiku', 8, 'nocode')
rc, v = gate(as_provider(d_hn, 'smoke_h_nocode_prov'), 'confirm_haiku')
check('haiku_gate_fails_no_code', v['verdict'] == 'FAIL' and v['usable'] == 0)
d_s = smoke_study('smoke_s_follow', 'smoke_sonnet', 2, 'follow')
rc, v = gate(d_s, 'pilot_sonnet')
check('sonnet_gate_mock_never_passes', v['verdict'] == 'FAIL' and v['execution_criteria_met'])
d_sp = as_provider(d_s, 'smoke_s_prov')
rc, v = gate(d_sp, 'pilot_sonnet')
check('sonnet_gate_passes_2_of_2_provider', rc == 0 and v['verdict'] == 'PASS', v['reasons'])
rc, v = gate(as_provider(d_s, 'smoke_s_prov1', drop=1), 'pilot_sonnet')
check('sonnet_gate_fails_1_of_2', v['verdict'] == 'FAIL' and any('need 2' in r for r in v['reasons']))
rc, v = gate(d_sp, 'confirm_haiku')
check('sonnet_smoke_cannot_open_haiku_stage', v['verdict'] == 'FAIL' and any('does not open' in r for r in v['reasons']))
o = cli('smoke-gate', '--study', d_follow, '--for-stage', 'pilot_sonnet', check_rc=False)
check('non_smoke_study_cannot_open_a_stage', o.returncode == 2 and 'does not open' in o.stdout)

# eligibility: complete, preregistered, provider-sourced pilot only
o = cli('eligibility', '--pilot', d_follow, check_rc=False)
v = json.loads((SDIR / 'ELIGIBILITY_confirm_haiku.json').read_text())
check('eligibility_refuses_mock_pilot', o.returncode == 3 and v['verdict'] == 'NOT_ELIGIBLE'
      and [k for k, x in v['checks'].items() if not x] == ['pilot_responses_from_provider_api'], v['checks'])
d_fp = as_provider(d_follow, 'pilot_prov')
o = cli('eligibility', '--pilot', d_fp, check_rc=False)
v = json.loads((SDIR / 'ELIGIBILITY_confirm_haiku.json').read_text())
check('eligibility_pass_from_complete_valid_pilot', o.returncode == 0 and v['verdict'] == 'ELIGIBLE', v['checks'])
d_fi = as_provider(d_follow, 'pilot_prov_incomplete', drop_n0=True)
cli('analyze', '--study', d_fi, '--B', '2000')
an_i = json.loads((d_fi / 'analysis.json').read_text())
o = cli('eligibility', '--pilot', d_fi, check_rc=False)
v = json.loads((SDIR / 'ELIGIBILITY_confirm_haiku.json').read_text())
check('eligibility_refuses_incomplete_pilot_with_16_complete_blocks', o.returncode == 3 and v['verdict'] == 'NOT_ELIGIBLE'
      and an_i['completeness']['blocks_complete_all_arms'] == 16 and an_i['N0']['status'] == 'NO_LEAKAGE_DETECTED'
      and [k for k, x in v['checks'].items() if not x] == ['pilot_study_complete'],
      {'failed': [k for k, x in v['checks'].items() if not x], 'blocks_complete': an_i['completeness']['blocks_complete_all_arms']})
o = cli('eligibility', '--pilot', d_leaky, check_rc=False)
v = json.loads((SDIR / 'ELIGIBILITY_confirm_haiku.json').read_text())
check('eligibility_fails_on_n0_leakage', o.returncode == 3 and v['verdict'] == 'NOT_ELIGIBLE' and not v['checks']['n0_no_leakage_detected'])
o = cli('eligibility', '--pilot', SDIR / 'mock_incomplete', check_rc=False)
v = json.loads((SDIR / 'ELIGIBILITY_confirm_haiku.json').read_text())
check('eligibility_fails_on_incomplete_pilot', v['verdict'] == 'NOT_ELIGIBLE' and not v['checks']['pilot_study_complete'], v['checks'])
esrc = inspect.getsource(run.cmd_eligibility).split('"""')[2]
check('eligibility_reads_no_effect_estimate', not any(w in esrc for w in ("'primary'", "'key_secondary'", "'estimate'",
                                                                         "'exploratory_contrasts'", "'D_within_arm'")))

# 14. replicated, arm-restricted design (mock)
d = SDIR / 'mock_haiku_rep3'
cli('design', '--study', d, '--secret', SECRET, '--stage', 'confirm_haiku', '--replicates', '3', '--arms', 'SKIP,CHECK', '--no-n0')
meta = json.loads((d / 'STUDY.json').read_text())
cli('run', '--study', d, '--backend', 'mock', '--policy', 'planted_skip')
cli('grade', '--study', d)
cli('analyze', '--study', d, '--B', '500')
res = json.loads((d / 'analysis.json').read_text())
check('replicated_design_counts', meta['n_completions'] == 96 and meta['model_id'] == 'claude-haiku-5-5' and meta['role'] == 'confirmatory')
check('replicated_primary_48_blocks_monte_carlo', res['primary']['n_blocks'] == 48 and res['primary']['estimate'] == -1.0
      and res['primary']['p'] < 0.001 and res['primary']['p_type'].startswith('Monte Carlo'), res['primary'])
check('replicated_D_within_one_naming_per_replicate', 'one balanced naming per replicate' in res['D_within_arm']['SKIP']['p_type']
      and res['D_within_arm']['SKIP']['p'] < 0.01, res['D_within_arm']['SKIP'])
check('no_n0_design_cannot_be_confirmatory', res['status'] == 'NON_CONFIRMATORY' and res['N0']['status'] == 'NOT_IN_DESIGN')
check('mock_or_offdesign_confirmatory_study_flagged', not res['provenance']['design_matches_preregistration']
      and not res['provenance']['all_responses_from_provider_api'])
dd = SDIR / 'x_downgrade'
shutil.copytree(d, dd)
code = ("import sys\nfrom pilot import run, analyze as A\n_orig = A.analyze\n"
        "def _forced(*a, **k):\n    r = _orig(*a, **k)\n    r.update(status='CONFIRMATORY', decision='reject H0 (forced for test)')\n    return r\n"
        "A.analyze = _forced\nrun.A = A\nsys.argv = ['x', 'analyze', '--study', %r, '--B', '200']\nrun.main()" % str(dd))
subprocess.run([sys.executable, '-c', code], cwd=HERE, env=dict(CLEAN), capture_output=True, text=True)
rd = json.loads((dd / 'analysis.json').read_text())
check('confirmatory_label_needs_preregistered_design_and_provider_responses', rd['status'] == 'NON_CONFIRMATORY'
      and rd['decision'] is None and any('n_completions' in x for x in rd['status_reasons'])
      and any('not from the provider API' in x for x in rd['status_reasons']), rd.get('status_reasons'))

for k in [x for x in SDIR.iterdir() if x.is_dir() and x.name.startswith(('paid_', 'tamper', 'tmpgrade', 'x_'))]:
    shutil.rmtree(k, ignore_errors=True)
REPORT['info_runtime_s'] = round(time.time() - T0)
(VDIR / 'VALIDATION_REPORT.json').write_text(json.dumps(REPORT, indent=1, default=str))
n = sum(1 for v in REPORT.values() if isinstance(v, dict) and 'pass' in v)
print(f'\n{n - len(FAILS)} of {n} checks passed, {len(FAILS)} failed')
sys.exit(1 if FAILS else 0)
