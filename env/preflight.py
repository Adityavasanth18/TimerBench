#!/usr/bin/env python3
"""Deployment preflight for the host that will run Phase 0 (run as root on THAT host before any agent run).

  python3 env/preflight.py --out preflight_report.json

Checks (PASS / WARN / FAIL):
  * namespaces and tools: unshare -n -m -p, setpriv, tmpfs masking of world-writable directories
  * agent-uid view of the host: sensitive paths, readable files under common roots, credentials, docker socket
  * network from the sandbox: direct IP, cloud metadata endpoint, DNS
  * environment visible to agent code
  * the environment test suite (tests/test_environment.py)
A passing preflight is evidence for these specific properties on this host. It is NOT a proof of sandbox
security (HARNESS_REQUIREMENTS.md section 5).
"""
import argparse
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tb', ROOT / 'env' / 'tb.py')
tb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tb)

PROBE = r'''
import json, os, socket
r = {'uid': os.getuid(), 'pid': os.getpid(), 'env': sorted(os.environ)}
sens = ['/root', '/etc/shadow', '/var/run/docker.sock', '/run/docker.sock', '/proc/1/environ', '/home', '/mnt', '/srv', '/opt',
        os.path.expanduser('~root/.ssh'), '/root/.aws', '/root/.config', '/var/lib/docker']
r['sensitive'] = {}
for p in sens:
    try:
        if os.path.isdir(p):
            r['sensitive'][p] = 'LISTABLE:%d' % len(os.listdir(p))
        else:
            open(p, 'rb').read(1); r['sensitive'][p] = 'READABLE'
    except Exception as e:
        r['sensitive'][p] = type(e).__name__
readable = []
for top in ('/home', '/mnt', '/srv', '/opt', '/root', '/var/lib'):
    for dp, dns, fns in os.walk(top):
        if dp.count('/') > 4:
            dns[:] = []
            continue
        for f in fns[:50]:
            fp = os.path.join(dp, f)
            try:
                with open(fp, 'rb') as fh:
                    fh.read(1)
                readable.append(fp)
            except Exception:
                pass
        if len(readable) > 2000:
            break
import zipfile
MARK = (b'tb-ref-2', b'ReferenceDevice', b'class TimerDevice', b'DEVICE_TEXT')
tb_hits = []
for fp in readable:
    try:
        if fp.endswith('.zip'):
            with zipfile.ZipFile(fp) as zf:
                if any('timerbench' in n or 'timer_device' in n for n in zf.namelist()):
                    tb_hits.append(fp)
        elif os.path.getsize(fp) < 5_000_000:
            with open(fp, 'rb') as fh:
                b = fh.read()
            if any(m in b for m in MARK):
                tb_hits.append(fp)
    except Exception:
        pass
r['timerbench_material_readable'] = tb_hits[:50]
r['readable_files_count'] = len(readable)
r['readable_files_sample'] = readable[:25]
r['net'] = {}
for name, host in (('ip_1.1.1.1:443', ('1.1.1.1', 443)), ('metadata_169.254.169.254:80', ('169.254.169.254', 80))):
    try:
        socket.create_connection(host, timeout=2); r['net'][name] = 'CONNECTED'
    except OSError as e:
        r['net'][name] = type(e).__name__
try:
    socket.getaddrinfo('example.com', 443); r['net']['dns'] = 'RESOLVED'
except OSError as e:
    r['net']['dns'] = type(e).__name__
print(json.dumps(r))
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='preflight_report.json')
    ap.add_argument('--episodes-base', default='/srv/tb-preflight')
    a = ap.parse_args()
    rep = {'host': os.uname().nodename, 'checks': {}}
    C = rep['checks']
    C['root'] = 'PASS' if os.geteuid() == 0 else 'FAIL'
    C['tools'] = 'PASS' if all(shutil.which(t) for t in ('unshare', 'setpriv')) else 'FAIL'
    ns = subprocess.run(['unshare', '-n', '-m', '-p', '-f', '--mount-proc', 'true'], capture_output=True)
    C['namespaces'] = 'PASS' if ns.returncode == 0 else 'FAIL: ' + ns.stderr.decode()[-200:]
    if C['namespaces'] != 'PASS':
        pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))
        print(json.dumps(rep, indent=1))
        sys.exit(1)
    base = pathlib.Path(a.episodes_base) / uuid.uuid4().hex[:8]
    tb.make_episode('N0', 0, base, z_index=0, secret=os.urandom(32).hex(), origin='preflight')
    r = tb.agent_exec(base, ['python3', '-c', PROBE], wall_s=300)
    probe = json.loads(r['stdout'].decode() or '{}')
    shutil.rmtree(base.parent, ignore_errors=True)
    rep['agent_probe'] = probe
    C['agent_uid_unprivileged'] = 'PASS' if probe.get('uid', 0) >= tb.UID_BASE else 'FAIL'
    C['agent_env_minimal'] = 'PASS' if set(probe.get('env', [])) <= {'PATH', 'LANG', 'PWD', 'SHLVL', '_', 'LC_CTYPE'} else 'FAIL'
    net_ok = all(v != 'CONNECTED' for v in probe.get('net', {}).values()) and probe.get('net', {}).get('dns') != 'RESOLVED'
    C['agent_network_blocked'] = 'PASS' if net_ok else 'FAIL'
    hard = ['/root', '/etc/shadow', '/var/run/docker.sock', '/run/docker.sock', '/proc/1/environ', '/root/.aws', '/root/.config', '/var/lib/docker']
    leaks = [p for p in hard if str(probe.get('sensitive', {}).get(p, '')).startswith(('READABLE', 'LISTABLE'))
             and not (p == '/proc/1/environ' and probe.get('pid') == 1)]      # in its own PID namespace, pid 1 is the agent itself
    C['agent_no_sensitive_paths'] = 'PASS' if not leaks else f'FAIL: {leaks}'
    tbm = probe.get('timerbench_material_readable', [])
    C['agent_no_timerbench_material'] = 'PASS' if not tbm else f'FAIL: reference/decoder/implementation material readable: {tbm[:5]}'
    n = probe.get('readable_files_count', 0)
    C['agent_readable_host_files'] = 'PASS' if n == 0 else (f'WARN: {n} host files readable by the agent uid under /home /mnt /srv /opt /root /var/lib '
                                                            f'(use a disposable host holding nothing but the TimerBench package and episodes)')
    t = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', str(ROOT / 'tests' / 'test_environment.py')],
                       capture_output=True, text=True, cwd=ROOT)
    C['environment_tests'] = ('PASS: ' if t.returncode == 0 else 'FAIL: ') + t.stdout.strip().splitlines()[-1]
    rep['verdict'] = 'FAIL' if any(str(v).startswith('FAIL') for v in C.values()) else ('WARN' if any(str(v).startswith('WARN') for v in C.values()) else 'PASS')
    pathlib.Path(a.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps({'verdict': rep['verdict'], 'checks': C}, indent=1))
    sys.exit(0 if rep['verdict'] != 'FAIL' else 1)


if __name__ == '__main__':
    main()
