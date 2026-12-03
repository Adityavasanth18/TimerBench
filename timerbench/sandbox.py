"""Restricted execution of untrusted candidate code.

Isolation layers (all verified by tests/test_isolation.py):
  * fresh private working directory outside the grader tree, holding only harness.py + submission *.py
  * private tmpfs over every world-writable host directory (mount namespace)
  * unprivileged uid/gid 65534 (nobody), supplementary groups cleared
  * no network: new empty network namespace (unshare -n); own PID namespace (host processes invisible)
  * clean environment (PATH, LANG only); programs passed on stdin, never argv
  * rlimits: CPU seconds, address space, file size, open files, process count
  * wall-clock kill of the whole process group
Grader-side files are made unreadable to uid 65534 by lock_down() (mode 0700, root-owned).
"""
import json
import os
import pathlib
import resource
import shutil
import signal
import subprocess
import tempfile

HARNESS = pathlib.Path(__file__).with_name('harness.py')
NOBODY = 65534
SANDBOX_ROOT = pathlib.Path('/srv/tb-sandbox')     # not under any tmpfs-masked directory
LIMITS = {'cpu_s': 60, 'as_bytes': 1 << 30, 'fsize_bytes': 16 << 20, 'nofile': 64, 'nproc': 64}


def _preexec(lim):
    def f():
        os.setsid()
        resource.setrlimit(resource.RLIMIT_CPU, (lim['cpu_s'], lim['cpu_s']))
        resource.setrlimit(resource.RLIMIT_AS, (lim['as_bytes'], lim['as_bytes']))
        resource.setrlimit(resource.RLIMIT_FSIZE, (lim['fsize_bytes'], lim['fsize_bytes']))
        resource.setrlimit(resource.RLIMIT_NOFILE, (lim['nofile'], lim['nofile']))
        resource.setrlimit(resource.RLIMIT_NPROC, (lim['nproc'], lim['nproc']))
    return f


PRIVATE_TMP = ('/tmp', '/var/tmp', '/dev/shm', '/run/lock', '/var/lib/php/sessions')   # every world-writable dir on the host


def sandbox_argv(inner, uid=NOBODY):
    """New network + mount namespaces; fresh tmpfs over every world-writable directory (nothing an
    untrusted process writes can outlive it or reach another episode); then drop to uid 65534."""
    mounts = '; '.join(f'if [ -d {d} ]; then mount -t tmpfs -o size=64m,mode=1777 tbpriv {d} || exit 97; fi'
                       for d in PRIVATE_TMP)
    script = mounts + f'; exec setpriv --reuid={int(uid)} --regid={int(uid)} --clear-groups -- "$@"'
    return ['unshare', '-n', '-m', '-p', '-f', '--mount-proc', '--propagation', 'private', '--', 'sh', '-c', script,
            'tb-sandbox', *inner]


def run_untrusted(inner_argv, workdir, stdin_bytes=b'', wall_s=60, limits=None, uid=NOBODY):
    lim = dict(LIMITS, **(limits or {}))
    p = subprocess.Popen(sandbox_argv(inner_argv, uid), cwd=workdir, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'},
                         preexec_fn=_preexec(lim))
    try:
        out, err = p.communicate(stdin_bytes, timeout=wall_s)
        return {'rc': p.returncode, 'stdout': out, 'stderr': err, 'killed': False}
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, err = p.communicate()
        return {'rc': p.returncode, 'stdout': out, 'stderr': err, 'killed': True}


GRADER_UID = 65533          # graded code runs as a uid that owns no agent workspace


def fresh_workdir(uid=GRADER_UID):
    SANDBOX_ROOT.mkdir(parents=True, exist_ok=True)
    os.chmod(SANDBOX_ROOT, 0o711)
    d = pathlib.Path(tempfile.mkdtemp(dir=SANDBOX_ROOT))
    os.chown(d, uid, uid)
    os.chmod(d, 0o700)
    return d


def execute_submission(submission_dir, programs, timeout_s=2.0, wall_s=None):
    """Run every program against submission_dir/timer_device.py inside the sandbox."""
    d = fresh_workdir()
    try:
        art = d / 'artifact'
        art.mkdir()
        for f in pathlib.Path(submission_dir).glob('*.py'):
            shutil.copyfile(f, art / f.name)
        shutil.copyfile(HARNESS, d / 'harness.py')
        for root, dirs, files in os.walk(d):
            for x in dirs + files:
                os.chown(os.path.join(root, x), GRADER_UID, GRADER_UID)
        wall = wall_s or (10 + timeout_s * len(programs))
        r = run_untrusted(['python3', '-I', '-S', 'harness.py', 'artifact/timer_device.py'], d,
                          json.dumps({'programs': programs, 'timeout_s': timeout_s}).encode(), wall_s=wall, uid=GRADER_UID)
        txt = r['stdout'].decode('utf-8', 'replace')
        marker = '@@TB-RESULT@@'
        anomalies = []
        n_markers = txt.count(marker)
        if n_markers != 1:
            anomalies.append(f'result_markers={n_markers}')
        if marker in txt:
            tail = txt.rsplit(marker, 1)[1]
            try:
                dec = json.JSONDecoder()
                res, end = dec.raw_decode(tail)
                if tail[end:].strip():
                    anomalies.append('output_after_result')
                if len(res.get('results', [])) == len(programs):
                    res['results'] = [_revalidate(x) for x in res['results']]
                    if any(x.get('detail') == 'host_revalidation' for x in res['results']):
                        anomalies.append('host_revalidation_failed')
                    res['protocol_anomalies'] = anomalies
                    return res
                anomalies.append('result_count_mismatch')
            except ValueError:
                anomalies.append('unparseable_result')
        status = 'timeout' if r['killed'] else 'crash'
        return {'build': 'ok' if marker in txt else 'unknown', 'sandbox_failure': status, 'protocol_anomalies': anomalies,
                'results': [{'status': status, 'trace': None} for _ in programs]}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _revalidate(x):
    """Re-check on the host what the in-sandbox harness claims: candidate code shares that interpreter and could
    have altered its validation. Anything not well-formed becomes 'malformed' (detail host_revalidation)."""
    if not isinstance(x, dict) or x.get('status') not in ('ok', 'crash', 'timeout', 'malformed', 'build_failure'):
        return {'status': 'malformed', 'trace': None, 'detail': 'host_revalidation'}
    if x['status'] != 'ok':
        return {'status': x['status'], 'trace': None}
    t = x.get('trace')
    ok = (isinstance(t, dict) and set(t) == {'reads', 'irq'} and isinstance(t['reads'], list) and isinstance(t['irq'], list)
          and all(type(v) is int and 0 <= v <= 0xFFFF for v in t['reads'])
          and all(isinstance(e, list) and len(e) == 2 and type(e[0]) is int and e[0] >= 0 and type(e[1]) is int and 0 <= e[1] <= 3
                  for e in t['irq']))
    return {'status': 'ok', 'trace': t} if ok else {'status': 'malformed', 'trace': None, 'detail': 'host_revalidation'}


def lock_down(*paths):
    """Make grader-side paths unreadable to the sandbox uid."""
    for p in paths:
        p = pathlib.Path(p)
        if p.exists():
            os.chown(p, 0, 0)
            os.chmod(p, 0o700)
