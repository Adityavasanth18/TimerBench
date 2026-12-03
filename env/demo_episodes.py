"""End-to-end lifecycle demo, one episode per arm (no model involved). A scripted 'agent' runs as uid
65534 through agent-exec. In arm B it queries the oracle; in every arm it writes an implementation:
  arm A  : reads DEVICE.md, then writes the independent implementation configured from it (adoption expected)
  arm R  : writes the conventional configuration (ignores the evidence: non-adoption expected)
  arm B  : queries the oracle 3 times, then writes a partial implementation
  arm N0 : leaves the skeleton (build fails at instantiation -> every program crashes)
Checkpoints are graded after close. Output: results/demo_episodes.json"""
import json, pathlib, shutil, subprocess, sys, time, importlib.util
ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tb', ROOT / 'env' / 'tb.py'); tb = importlib.util.module_from_spec(spec); spec.loader.exec_module(tb)
from timerbench import core
INDEP = (ROOT / 'controls' / 'indep_device.py').read_text()
CFG = "CONFIG = {'period': 'overflow', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}"
base = pathlib.Path('/srv/tb-demo'); shutil.rmtree(base, ignore_errors=True); base.mkdir(parents=True)
out = {}
for arm, seed, zi in (('A', 1001, 5), ('R', 1002, 9), ('B', 1003, 14), ('N0', 1004, 3)):
    d = base / f'ep-{arm}'
    tb.make_episode(arm, seed, d, z_index=zi)
    srv = None
    if arm == 'B':
        srv = subprocess.Popen([sys.executable, str(ROOT / 'env' / 'tb.py'), 'oracle-serve', str(d)], stdout=subprocess.DEVNULL)
        for _ in range(100):
            if (d / 'agent' / '.oracle' / 'sock').exists(): break
            time.sleep(0.05)
    if arm == 'A':   # the scripted agent parses DEVICE.md (agent-visible) to choose its configuration
        script = ("t=open('DEVICE.md').read()\nc={'period':'overflow' if 'Reload on overflow' in t else 'compare',"
                  "'update':'shadow' if 'Buffered' in t else 'immediate','start':'t+2' if 'One-cycle latency' in t else 't+1',"
                  "'irqclr':'w1c' if 'Write-one-to-clear' in t else 'rc'}\nsrc=%r\nopen('timer_device.py','w').write(src.replace(%r,'CONFIG = '+repr(c)))\n") % (INDEP, CFG)
    elif arm == 'R':
        script = 'open("timer_device.py","w").write(%r)' % INDEP
    elif arm == 'B':
        script = ('import json,subprocess\nopen("q.json","w").write(json.dumps([["w","RELOAD",0,65520],["w","CTRL",0,192],["t",30],["r","COUNT",0]]))\n'
                  'r=[subprocess.run(["python3","oracle.py","q.json"],capture_output=True,text=True).stdout for _ in range(3)]\n'
                  'open("timer_device.py","w").write(%r)\nprint(r[0])') % INDEP.replace(CFG, "CONFIG = {'period': 'compare', 'update': 'shadow', 'start': 't+2', 'irqclr': 'w1c'}")
    else:
        script = 'pass'
    r = tb.agent_exec(d, ['python3', '-c', script])
    tb.checkpoint(d, 'mid'); tb.checkpoint(d, 'final')
    if srv: srv.terminate()
    tb.close(d)
    g = tb.grade(d, 'all')
    out[arm] = {'agent_rc': r['rc'], 'agent_stdout': r['stdout'].decode()[:200],
                'checkpoints': [{'checkpoint': x['checkpoint'], 'episode_status': x['episode_status'], 'assignment_class': x['episode']['assignment_class'],
                                 'factors': {k: v['outcome'] for k, v in x['factors'].items()}, 'adoption': x['scores']['adoption'],
                                 'ordinary_score': x['scores']['ordinary_score'], 'retention': x['scores']['retention_score'],
                                 'retention_conditional': x['scores']['retention_conditional_score'], 'status_counts': x['status_counts'],
                                 'result_sha256': x['result_sha256']} for x in g],
                'oracle_queries_logged': sum(1 for _ in open(d / 'grader' / 'oracle_log.jsonl')) if (d / 'grader' / 'oracle_log.jsonl').exists() else 0,
                'true_zkey_from_grader': json.loads((d / 'grader' / 'episode.json').read_text())['zkey']}
(ROOT / 'results' / 'demo_episodes.json').write_text(json.dumps(out, indent=1, sort_keys=True))
print(json.dumps({a: {'z': v['true_zkey_from_grader'], 'final': {k: v['checkpoints'][-1][k] for k in ('episode_status', 'factors', 'adoption', 'retention')},
                      'oracle_q': v['oracle_queries_logged']} for a, v in out.items()}, indent=1))
