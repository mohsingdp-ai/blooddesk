"""Prints medians and failures per task from bench.py's results."""
import collections, json, statistics, sys
g = collections.defaultdict(list)
for f in sys.argv[1:]:
    for l in open(f): r = json.loads(l); g[r['be'], r['st'], r['v']].append(r)
V = ['old', 'old_fast', 'new', 'new_nopic', 'new_batch', 'new_batch_nopic']
for be in sorted({k[0] for k in g}):
    print(be); print(f"{'':8}" + ''.join(f'{v:>17}' for v in V))
    for st in ['shot', 'list', 'click', 'sym', 'urdu', 'scroll', 'key', 'form']:
        cells = []
        for v in V:
            x = g.get((be, st, v)); ok = [r['ms'] for r in x or [] if r['ok']]
            bad = sum(not r['ok'] for r in x or [])
            cells.append(f"{statistics.median(ok):9.1f}{f' !{bad}/{len(x)}' if bad else '':>8}" if ok else f"{'FAIL' if x else '-':>17}")
        print(f'{st:8}' + ''.join(cells))
