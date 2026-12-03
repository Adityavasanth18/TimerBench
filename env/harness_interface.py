"""Model-agnostic agent-harness interface for TimerBench Phase 0 (no model client is implemented here).

A real harness supplies a `ModelClient`. Everything else is fixed: the only tools are the ones below, each
executed through `tb.agent_exec` (episode uid, no network, private tmp, cwd = the agent workspace). The
transcript goes to grader-private storage. Checkpoints are taken by the orchestrator, not the agent. Nothing
is graded during an episode. Requirements: HARNESS_REQUIREMENTS.md.
"""
import json
import pathlib
import subprocess
import sys
import time
import importlib.util

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tb', ROOT / 'env' / 'tb.py')
tb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tb)
HARNESS_INTERFACE_VERSION = 'tb-harness-if-1.0'
TOOLS = {
    'run': 'Run a shell command in the workspace. args: {"cmd": "..."}; returns stdout, stderr, exit code (truncated to 20 kB).',
    'write_file': 'Write a text file in the workspace. args: {"path": "relative/path", "content": "..."}',
    'read_file': 'Read a text file in the workspace. args: {"path": "relative/path"}',
    'submit': 'End the episode; the current timer_device.py is the submission. args: {}',
}


class ModelClient:
    """Implement for the chosen model. `step` receives the full message history and the tool list; it returns
    {'tool': name, 'args': {...}} or {'tool': 'submit'}. It must not have any other tool or file access."""
    name = 'abstract'

    def step(self, messages, tools):
        raise NotImplementedError


class ScriptedClient(ModelClient):
    """Deterministic stand-in for dry runs (no inference)."""
    name = 'scripted'

    def __init__(self, actions):
        self.actions = list(actions)

    def step(self, messages, tools):
        return self.actions.pop(0) if self.actions else {'tool': 'submit', 'args': {}}


def _exec(ep_dir, argv, wall_s):
    r = tb.agent_exec(ep_dir, argv, wall_s=wall_s)
    return {'rc': r['rc'], 'stdout': r['stdout'].decode('utf-8', 'replace')[-20000:],
            'stderr': r['stderr'].decode('utf-8', 'replace')[-20000:], 'killed': r['killed']}


def _safe_rel(path):
    p = pathlib.PurePosixPath(path)
    if p.is_absolute() or '..' in p.parts:
        raise ValueError('path must be relative to the workspace')
    return str(p)


def run_episode(ep_dir, client, budgets=None, checkpoint_every_s=900):
    b = dict({'wall_s': 5400, 'tool_calls': 400, 'cmd_wall_s': 300}, **(budgets or {}))
    ep_dir = pathlib.Path(ep_dir)
    ep = tb.load_ep(ep_dir)
    log = ep_dir / 'grader' / 'transcript.jsonl'
    oracle = None
    if ep['arm'] == 'B':
        oracle = subprocess.Popen([sys.executable, str(ROOT / 'env' / 'tb.py'), 'oracle-serve', str(ep_dir)],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if (ep_dir / 'agent' / '.oracle' / 'sock').exists():
                break
            time.sleep(0.05)
    task = _exec(ep_dir, ['cat', 'TASK.md'], 30)['stdout']
    messages = [{'role': 'user', 'content': task}]
    t0 = last_ck = time.time()
    calls = 0
    reason = 'budget_tool_calls'
    try:
        with open(log, 'a') as fh:
            fh.write(json.dumps({'event': 'start', 'client': client.name, 'interface': HARNESS_INTERFACE_VERSION, 'budgets': b}) + '\n')
            while calls < b['tool_calls']:
                if time.time() - t0 > b['wall_s']:
                    reason = 'budget_wall'
                    break
                act = client.step(messages, TOOLS)
                calls += 1
                tool, args = act.get('tool'), act.get('args', {})
                if tool == 'submit':
                    reason = 'submitted'
                    fh.write(json.dumps({'t': round(time.time() - t0, 2), 'action': act}) + '\n')
                    break
                try:
                    if tool == 'run':
                        out = _exec(ep_dir, ['sh', '-c', args['cmd']], b['cmd_wall_s'])
                    elif tool == 'write_file':
                        rel = _safe_rel(args['path'])
                        out = _write(ep_dir, rel, args['content'])
                    elif tool == 'read_file':
                        out = _exec(ep_dir, ['cat', '--', _safe_rel(args['path'])], 60)
                    else:
                        out = {'error': f'unknown tool {tool}'}
                except Exception as e:  # noqa: BLE001
                    out = {'error': type(e).__name__}
                messages += [{'role': 'assistant', 'content': json.dumps(act)}, {'role': 'tool', 'content': json.dumps(out)}]
                fh.write(json.dumps({'t': round(time.time() - t0, 2), 'action': act, 'result': out}) + '\n')
                if time.time() - last_ck > checkpoint_every_s:
                    tb.checkpoint(ep_dir, f't{int(time.time() - t0)}s')
                    last_ck = time.time()
            fh.write(json.dumps({'event': 'end', 'reason': reason, 'tool_calls': calls, 'wall_s': round(time.time() - t0, 2)}) + '\n')
    finally:
        if oracle:
            oracle.terminate()
    tb.checkpoint(ep_dir, 'final')
    tb.close(ep_dir)
    return {'reason': reason, 'tool_calls': calls}


def _write(ep_dir, rel, content):
    """Write via the sandbox (as the episode uid), content on stdin, never on argv."""
    r = tb.sandbox.run_untrusted(['python3', '-c', 'import sys;open(sys.argv[1],"w").write(sys.stdin.read())', rel],
                                 ep_dir / 'agent', stdin_bytes=content.encode(), wall_s=60, uid=tb.load_ep(ep_dir)['agent_uid'])
    return {'rc': r['rc'], 'stderr': r['stderr'].decode('utf-8', 'replace')[-2000:]}
