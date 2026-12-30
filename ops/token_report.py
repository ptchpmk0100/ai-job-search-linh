#!/usr/bin/env python3
"""Token tally from Claude Code transcripts: per Berlin day, and per session from a given day. Usage: python3 -I ops/token_report.py [YYYY-MM-DD]. See ops/DAILY_COST_NOTES.md, "Measuring a run"."""
import json, glob, os, sys, collections, datetime
from zoneinfo import ZoneInfo
repo = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
encoded_repo = repo.replace(os.sep, "-")
base = os.path.expanduser(os.environ.get("CLAUDE_PROJECT_TRANSCRIPTS", f"~/.claude/projects/{encoded_repo}"))
B = ZoneInfo('Europe/Berlin')
rows = []
for f in glob.glob(base + '/**/*.jsonl', recursive=True):
    rel = os.path.relpath(f, base)
    sess = rel.split('/')[0].replace('.jsonl', '')
    sub = '/' in rel
    seen = {}
    first = None; last = None; model = None; first_user = None
    with open(f, errors='replace') as fh:
        for line in fh:
            try: d = json.loads(line)
            except Exception: continue
            ts = d.get('timestamp')
            if ts:
                first = first or ts; last = ts
            m = d.get('message') or {}
            if first_user is None and d.get('type') == 'user':
                c = m.get('content')
                if isinstance(c, list):
                    c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict))
                first_user = (c or '')[:60].replace('\n', ' ')
            u = m.get('usage')
            if u and m.get('id'):
                seen[m['id']] = (u, m.get('model'), ts)
    if not seen: continue
    tot = collections.Counter()
    for u, mo, ts in seen.values():
        for k in ('input_tokens', 'output_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'):
            tot[k] += u.get(k, 0) or 0
        model = mo
    day = datetime.datetime.fromisoformat(first.replace('Z', '+00:00')).astimezone(B).date().isoformat()
    rows.append((day, first, sess, sub, len(seen), model, first_user, tot))
rows.sort()
agg = collections.defaultdict(collections.Counter)
for day, first, sess, sub, n, model, fu, t in rows:
    a = agg[day]
    a['turns'] += n
    for k, v in t.items(): a[k] += v
    a['sub_turns' if sub else 'main_turns'] += n
print('PER DAY (Berlin day of first message), main+subagents')
print('day        turns  output   cache_create  cache_read')
for day in sorted(agg):
    a = agg[day]
    print(f"{day} {a['turns']:6d} {a['output_tokens']:8d} {a['cache_creation_input_tokens']:12d} {a['cache_read_input_tokens']:12d}")
if len(sys.argv) > 1:
    print('\nSESSIONS for', sys.argv[1])
    for day, first, sess, sub, n, model, fu, t in rows:
        if day >= sys.argv[1]:
            print(f"{day} {first[11:19]}Z {sess[:8]} {'SUB ' if sub else 'MAIN'} {n:4d}t out={t['output_tokens']:7d} cc={t['cache_creation_input_tokens']:8d} cr={t['cache_read_input_tokens']:9d} {model} | {fu}")
