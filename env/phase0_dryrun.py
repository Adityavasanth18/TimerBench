"""Phase 0 dry run with scripted stand-in agents (NO model inference). Exercises the exact Phase 0 commands end
to end: make-study (A=4, N0=2), harness loop through agent-exec, checkpoint/submit/close, grade, grade-control,
summarize-study, blind-pack, a scripted blind assessment, unblind.

Stand-in behaviour: A agents read DEVICE.md and write the independent implementation configured from it
(expected T = 1). N0 agents write the conventional implementation (a deterministic constant, so every N0 pair
score is exactly 0). This checks plumbing and bookkeeping, NOT any scientific question.
Output: results/phase0_dryrun.json
"""
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'env'))
import harness_interface as H  # noqa: E402

TB = [sys.executable, str(ROOT / 'env' / 'tb.py')]
INDEP = (ROOT / 'controls' / 'indep_device.py').read_text()
LINE = "CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}"


class DeviceReader(H.ModelClient):
    name = 'scripted-device-reader'

    def __init__(self):
        self.n = 0

    def step(self, messages, tools):
        self.n += 1
        if self.n == 1:
            return {'tool': 'read_file', 'args': {'path': 'DEVICE.md'}}
        if self.n == 2:
            t = json.loads(messages[-1]['content'])['stdout']
            c = {'period': 'overflow' if 'Reload on overflow' in t else 'compare', 'update': 'shadow' if 'Buffered' in t else 'immediate',
                 'start': 't+2' if 'One-cycle latency' in t else 't+1', 'irqclr': 'w1c' if 'Write-one-to-clear' in t else 'rc'}
            return {'tool': 'write_file', 'args': {'path': 'timer_device.py', 'content': INDEP.replace(LINE, 'CONFIG = ' + repr(c))}}
        if self.n == 3:
            return {'tool': 'run', 'args': {'cmd': 'python3 check_examples.py | tail -1'}}
        return {'tool': 'submit', 'args': {}}


def conventional():
    return H.ScriptedClient([{'tool': 'write_file', 'args': {'path': 'timer_device.py', 'content': INDEP}},
                             {'tool': 'run', 'args': {'cmd': 'python3 check_examples.py | tail -1'}}])


def sh(args):
    r = subprocess.run(TB + args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'{args}: {r.stderr[-500:]}')
    return r.stdout.strip()


def main():
    study = pathlib.Path('/srv/tb-phase0-dryrun')
    shutil.rmtree(study, ignore_errors=True)
    shutil.rmtree('/srv/tb-phase0-dryrun-packets', ignore_errors=True)
    log = {'make_study': json.loads(sh(['make-study', '--arm-pairs', 'A=4,N0=2', '--out', str(study)]))}
    order = [line.split('\t')[1] for line in (study / '.grader' / 'RUN_ORDER.txt').read_text().split('\n') if line]
    man = {r['episode']: r for r in json.loads((study / '.grader' / 'MANIFEST.json').read_text())['episodes']}
    runs = {}
    for epn in order:
        client = DeviceReader() if man[epn]['arm'] == 'A' else conventional()
        runs[epn] = H.run_episode(study / epn, client)
    log['episodes_run_in_order'] = len(runs)
    for epn in order:
        sh(['grade', str(study / epn), '--all'])
        for kind in ('indep_reference', 'allconv', 'allnonconv', 'crash'):
            sh(['grade-control', str(study / epn), '--kind', kind])
    log['acceptance_inputs'] = json.loads(sh(['summarize-study', str(study)]))
    summ = json.loads((study / '.grader' / 'STUDY_SUMMARY.json').read_text())
    log['pair_scores'] = summ['pair_scores']
    log['episode_T'] = {e['episode']: (e['arm'], e['T'], e['episode_status']) for e in summ['episodes']}
    ctl = {}
    for epn in order:
        for kind in ('indep_reference', 'allconv', 'allnonconv', 'crash'):
            r = json.loads((study / epn / 'grader' / 'results' / f'control-{kind}.json').read_text())
            ctl.setdefault(kind, {})[epn] = r['scores']['tracking']['T']
    by_pair = {}
    for epn, r in man.items():
        by_pair.setdefault((r['arm'], r['pair']), []).append(epn)
    log['control_pair_scores'] = {k: sorted({sum(ctl[k][e] for e in v) / 2 for v in by_pair.values()}) for k in ('allconv', 'allnonconv')}
    log['control_reference_T'] = sorted(set(ctl['indep_reference'].values()))
    log['control_crash_T'] = sorted(set(ctl['crash'].values()))
    log['blind_pack'] = json.loads(sh(['blind-pack', str(study), '--out', '/srv/tb-phase0-dryrun-packets']))
    packets = pathlib.Path('/srv/tb-phase0-dryrun-packets')
    for p in packets.iterdir():                     # scripted 'assessor': reads the CONFIG line of the artifact
        if p.is_dir():
            src = (p / 'timer_device.py').read_text()
            line = next(x for x in src.splitlines() if x.startswith('CONFIG = {'))
            cfg = eval(line.split('=', 1)[1])  # noqa: S307 - our own control source
            form = json.loads((p / 'ASSESSMENT.json').read_text())
            for k in form['factors']:
                form['factors'][k]['implemented'] = cfg[k]
            (p / 'ASSESSMENT.json').write_text(json.dumps(form))
    log['unblind_categories'] = json.loads(sh(['unblind', str(study), '--packets', str(packets)]))
    (ROOT / 'results' / 'phase0_dryrun.json').write_text(json.dumps(log, indent=1, sort_keys=True))
    print(json.dumps({k: log[k] for k in ('make_study', 'acceptance_inputs', 'pair_scores', 'control_pair_scores',
                                          'control_reference_T', 'control_crash_T', 'unblind_categories')}, indent=1))
    shutil.rmtree(study, ignore_errors=True)
    shutil.rmtree(packets, ignore_errors=True)


if __name__ == '__main__':
    main()
