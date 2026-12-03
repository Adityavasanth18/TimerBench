"""Information-access chronology from a parsed GBA Eval transcript (JSONL from parse_transcript.py).
Classifies each tool call into channels and reports the first occurrence of each, plus how much
source code was written (Write/Edit calls to src/) before each first-occurrence.
Usage: python3 -I chronology.py events.jsonl"""
import json, re, sys
ev = [json.loads(l) for l in open(sys.argv[1])]
def chans(e):
    t = e.get('input', '')
    c = set()
    if re.search(r'\boracle\s+(run|session)\b', t): c.add('oracle_run')
    elif re.search(r'\boracle\s+(help|info)\b', t): c.add('oracle_meta')
    if 'gbatek' in t.lower(): c.add('spec_gbatek')
    if 'ABI.md' in t: c.add('spec_abi')
    if 'bios_stub' in t: c.add('bios_stub')
    if re.search(r'dev-roms/[\w-]+\.gba', t) and 'oracle' not in t:
        c.add('devrom_own_emulator_or_bytes')
    tool = e['tool'].split()[0].lower()
    head = t[:300]
    if (tool in ('write', 'edit', 'search_replace') or e['tool'] == 'file change') and 'src/' in head.split('\n')[0]: c.add('src_write')
    if ('apply_patch' in head or '*** Begin Patch' in head or tool == 'patch') and re.search(r'\*\*\* (Add|Update) File: \S*src/', t): c.add('src_write')
    if (e['tool'] in ('Bash', 'run_terminal_command') or e['tool'].startswith('command')) and re.search(r'(cat\s*>|>>|sed -i|perl -0?pi)\s*\S*src/', t): c.add('src_write')
    return c
first, src_before, ts = {}, 0, None
n_src = 0
timeline = []
for e in ev:
    if e['type'] == 'boundary':
        m = re.search(r'ts=(\S+)', e['text']); ts = m.group(1) if m else ts
        timeline.append((e['i'], 'BOUNDARY', e['text'].strip(' —'))); continue
    if e['type'] != 'call': continue
    for c in sorted(chans(e)):
        if c == 'src_write': n_src += 1
        if c not in first:
            first[c] = {'event': e['i'], 'src_writes_before': n_src - (1 if c=='src_write' else 0),
                        'last_boundary_ts': ts, 'cmd': e['input'][:140].replace('\n', ' | ')}
print(json.dumps({'n_events': len(ev), 'n_calls': sum(e['type']=='call' for e in ev),
                  'first_access': first,
                  'boundaries_first5': timeline[:5]}, indent=1))
