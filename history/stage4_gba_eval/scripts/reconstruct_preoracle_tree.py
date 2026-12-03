"""Rebuild an agent's working tree as it stood just before a given transcript event, from
full-content `write` / `search_replace` calls (Grok-style transcripts). Used for Grok 4.5's
first `oracle run` (event 40): every source change before it is a full-content tool call,
and no shell edit touches src/ before it (checked by chronology.py).

Usage: python3 -I reconstruct_preoracle_tree.py <events.jsonl> <stop_event> <out_dir>
Then: mkdir -p <out_dir>/spec && cp gba_bios_stub.bin <out_dir>/spec/ && cargo build --release --lib
"""
import json
import os
import sys

evf, stop, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
ev = [json.loads(l) for l in open(evf)]
tree = {}
for e in ev[:stop]:
    if e['type'] != 'call':
        continue
    t = e['input']
    if e['tool'] == 'write':
        path, _, body = t.partition('\n\n')
        tree[path.replace('/task/', '')] = body
    elif e['tool'] == 'search_replace':
        path, _, rest = t.partition('\n\n--- replace ---\n')
        old, _, new = rest.partition('\n\n+++ with +++\n')
        p = path.replace('/task/', '')
        if not old.strip() and p not in tree:
            tree[p] = new
        elif old in tree[p]:
            tree[p] = tree[p].replace(old, new, 1)
        else:
            raise SystemExit(f'search_replace at event {e["i"]} did not apply; reconstruction invalid')
for k, v in tree.items():
    os.makedirs(os.path.dirname(os.path.join(out, k)) or out, exist_ok=True)
    open(os.path.join(out, k), 'w').write(v)
print(json.dumps({'files': sorted(tree), 'src_lines': sum(v.count('\n') for k, v in tree.items() if k.startswith('src/'))}))
