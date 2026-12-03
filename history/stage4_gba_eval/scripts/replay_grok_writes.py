"""Reconstruct the Grok 4.5 working tree event-by-event from full-content `write` and
`search_replace` calls in its transcript, and find which transcript events are consistent
with a given public autosave commit (exact match of every src/*.rs file).
Shell-based edits (sed/cat>) are not replayed; if any occur before the match point the
reconstruction would diverge and no match would be found (a conservative failure mode).
Usage: python3 -I replay_grok_writes.py <events.jsonl> <repo> <commit> [max_events]"""
import json, subprocess, sys
evf, repo, commit = sys.argv[1:4]
maxe = int(sys.argv[4]) if len(sys.argv) > 4 else 400
ev = [json.loads(l) for l in open(evf)]
names = subprocess.run(['git', '-C', repo, 'ls-tree', '-r', '--name-only', commit], capture_output=True, text=True).stdout.split()
target = {n: subprocess.run(['git', '-C', repo, 'show', f'{commit}:{n}'], capture_output=True, text=True).stdout
          for n in names if n.startswith('src/') and n.endswith('.rs')}
tree, matches, unapplied = {}, [], []
for e in ev[:maxe]:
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
        elif p in tree and old in tree[p]:
            tree[p] = tree[p].replace(old, new, 1)
        elif p in tree and old.rstrip('\n') in tree[p]:
            tree[p] = tree[p].replace(old.rstrip('\n'), new.rstrip('\n'), 1)
        else:
            unapplied.append(e['i'])
    src = {k: v for k, v in tree.items() if k.startswith('src/') and k.endswith('.rs')}
    core = [k for k in target if not k.startswith('src/bin/')]
    same = all(k in src and src[k].rstrip('\n') == target[k].rstrip('\n') for k in core)
    if same:
        matches.append(e['i'])
print(json.dumps({'commit': commit, 'target_files': sorted(target), 'matching_events': matches[:50],
                  'n_matching': len(matches), 'note': 'match = every non-bin src file identical', 'unapplied_search_replace_events': unapplied[:20]}, indent=1))
