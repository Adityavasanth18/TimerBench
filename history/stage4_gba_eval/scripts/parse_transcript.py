"""Parse a GBA Eval transcript.html (as published in mechanize-work/gba-eval-attempt-* repos)
into an ordered JSONL event list: supervisor boundaries, tool calls, tool results.

Handles the Claude Code layout ("→ tool Bash"), the Grok layout ("→ tool run_terminal_command")
and the Codex layout ("→ command (exit 0, completed)", "→ patch ...").
Transcripts carry no per-call timestamps; only supervisor boundaries carry wall-clock times.

Usage: python3 -I parse_transcript.py <transcript.html> <out.jsonl>
"""
import html
import json
import re
import sys

src, out = sys.argv[1], sys.argv[2]
s = open(src, encoding='utf-8').read()

pat = re.compile(
    r'<div class="boundary">(?P<b>.*?)</div>'
    r'|<div class="tool-req"><span class="kind">→ (?:tool )?(?P<tool>[^<]+)</span>(?P<req>.*?)</div>'
    r'|<div class="tool-resp"><span class="kind">← [^<]*</span>(?P<resp>.*?)</div>(?=<div|</div>)',
    re.S)


def text(x):
    x = re.sub(r'<summary>.*?</summary>', '', x, flags=re.S)
    return html.unescape(re.sub(r'<[^>]+>', '', x))


ev = []
for m in pat.finditer(s):
    if m.group('b') is not None:
        ev.append({'i': len(ev), 'type': 'boundary', 'text': html.unescape(m.group('b'))})
    elif m.group('tool') is not None:
        ev.append({'i': len(ev), 'type': 'call', 'tool': html.unescape(m.group('tool')).strip(),
                   'input': text(m.group('req'))})
    else:
        ev.append({'i': len(ev), 'type': 'result', 'output': text(m.group('resp'))})
with open(out, 'w') as f:
    for e in ev:
        f.write(json.dumps(e) + '\n')
print(len(ev), 'events')
