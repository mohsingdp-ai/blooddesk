"""Counts pictures that Chromium had not finished: each is compared with one taken 0.8 s later.

  python3 web.py PATH/TO/blooddesk ROUNDS [real]

real does it in real-screen mode, on a stand-in for the user's desktop with an ordinary Chromium.
"""
import base64, collections, statistics, sys, tempfile, time
from pathlib import Path
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf
from bench import SYM, URDU, Tool

PAGE = '''<!doctype html><title>WebFresh</title><style>*{caret-color:transparent}::-webkit-scrollbar{display:none}body{font:18px sans-serif;margin:0}
.t{position:fixed;left:40px;width:300px;height:40px;font-size:18px;box-sizing:border-box}</style>
<input class=t id=a spellcheck=false style="top:20px"><button class=t style="top:80px" onclick="n.textContent=++i">Count</button>
<button class=t style="top:140px" onclick="requestAnimationFrame(()=>requestAnimationFrame(()=>{p.hidden=!p.hidden}))">Panel</button>
<button class=t style="top:200px" onclick="let e=performance.now()+120;while(performance.now()<e);n.textContent='slow '+ ++i">Busy</button>
<div class=t id=n style="top:20px;left:400px;background:#fff">0</div>
<div class=t id=p hidden style="top:80px;left:400px;height:400px;background:#f60">Open</div><div style="position:fixed;top:0;left:990px;width:20px;height:6px;background:#f0f"></div>
<script>let i=0;for(let k=0;k<200;k++){const d=document.createElement('p');d.textContent='Line '+k;d.style.cssText=`margin:0 0 0 850px;height:${20+k%17}px;background:hsl(${k*47%360} 70% 75%)`;document.body.append(d)}</script>'''

class Image:
    def __init__(self, r):
        l = GdkPixbuf.PixbufLoader(); l.write(base64.b64decode([c['data'] for c in r['content'] if c['type'] == 'image'][0])); l.close()
        p = l.get_pixbuf(); self.n, self.row, self.h, self.px = p.get_n_channels(), p.get_rowstride(), p.get_height(), p.get_pixels()
    def at(self, x, y): i = y * self.row + x * self.n; return tuple(self.px[i:i + 3])

def differs(a, b):
    """The rows in which a colour is clearly different."""
    rows = [y for y in range(a.h) if a.px[y * a.row:(y + 1) * a.row] != b.px[y * a.row:(y + 1) * a.row]
            and any(abs(p - q) > 24 for p, q in zip(a.px[y * a.row:(y + 1) * a.row], b.px[y * a.row:(y + 1) * a.row]))]
    return (rows[0], rows[-1], len(rows)) if rows else None

def main():
    page = Path(tempfile.gettempdir()) / 'webfresh.html'; page.write_text(PAGE)
    real = 'real' in sys.argv
    if real:
        from standin import RUN, StandIn
        st = StandIn(sys.argv[1]); st.run(f'chromium --user-data-dir={RUN}/chromium --no-first-run --ozone-platform=wayland --password-store=basic {page.as_uri()}', 'WebFresh'); time.sleep(1)
    t = st.tool() if real else Tool([sys.argv[1], 'mcp'], dict(BLOODDESK_START_HIDDEN='true', BLOODDESK_IDLE_STOP_MINUTES='0', BLOODDESK_PREVIEW='false', BLOODDESK_STOP_ON_EXIT='false'))
    c = lambda **a: t.call('computer', **a)
    got = collections.defaultdict(list)
    try:
        if not real: t.call('desktop', action='start'); t.call('open', url=page.as_uri()); time.sleep(2)
        t.call('windows', action='maximize', window='WebFresh'); time.sleep(1)
        first = Image(c(action='screenshot'))
        top = next(y for y in range(400) if first.at(1000, y) == (255, 0, 255))  # below the browser's own bars
        at = lambda y: [190, top + y]
        steps = {
            'count': lambda: c(action='left_click', coordinate=at(100)), 'panel': lambda: c(action='left_click', coordinate=at(160)),
            'busy': lambda: c(action='left_click', coordinate=at(220)), 'field': lambda: c(action='left_click', coordinate=at(40)),
            'type': lambda: c(action='type', text=SYM), 'all': lambda: c(action='key', text='ctrl+a'), 'urdu': lambda: c(action='type', text=URDU),
            'wheel': lambda: c(action='scroll', coordinate=[700, 500], scroll_direction='down', scroll_amount=5),
            'pgdn': lambda: (c(action='left_click', coordinate=[1000, 600]), c(action='key', text='Next'))[1], 'home': lambda: c(action='key', text='Home'),
        }
        for i in range(int(sys.argv[2])):
            for name, do in steps.items():
                a = time.monotonic(); r = do(); ms = (time.monotonic() - a) * 1000
                time.sleep(.8); box = differs(Image(r), Image(c(action='screenshot')))
                got[name].append((ms, box, r['content'][0]['text'].split('.', 1)[-1][-90:]))
    finally:
        if not real: t.call('desktop', action='stop')
        t.close()
        if real: st.close()
    for name, x in got.items():
        late = [y for y in x if y[1]]
        print(f"{name:7}{statistics.median(y[0] for y in x):7.0f} ms  late {len(late)}/{len(x)}", late[:2])

if __name__ == '__main__': main()
