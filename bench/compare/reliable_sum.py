"""Prints lost, stale and misreported counts from reliable.py's results."""
import collections, json, statistics, sys
g = collections.defaultdict(list)
for f in sys.argv[1:]:
    for l in open(f): r = json.loads(l); g[r['be'], r['mode'], r['st'], r['v']].append(r)
print(f"{'':28}{'runs':>5}{'lost':>6}{'stale':>6}{'unsaid':>7}{'ms':>7}")
for k in sorted(g):
    x = g[k]
    print(f"{' '.join(k):28}{len(x):5}{sum(not r['landed'] for r in x):6}{sum(r['fresh'] is False for r in x):6}{sum(not r['honest'] for r in x):7}{statistics.median(r['ms'] for r in x):7.0f}")
