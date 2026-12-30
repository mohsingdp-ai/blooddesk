"""Whole tasks on two versions of blooddesk: calls, time, pictures and text the agent has to read.

  python3 whole.py OLD NEW ROUNDS

Each task starts without knowing the screen. The old way finds positions on a picture; the new way
reads the controls as text and names them. The window title or log proves the result.
"""
import json, os, statistics, sys, tempfile, time
from pathlib import Path
from bench import Desktop, Tool

PAGE = '''<!doctype html><title>Order</title><style>body{font:18px sans-serif;margin:30px}input,button{font-size:18px;margin:8px}</style>
<label>Name <input id=n></label><p><label>Email <input id=e></label><p><label><input type=checkbox id=c> I agree</label><p>
<button onclick="setTimeout(()=>{o.textContent=document.title='Thanks '+n.value+' '+e.value+' '+c.checked},400)">Place order</button><p id=o>Nothing sent</p>'''
QUIET = dict(BLOODDESK_START_HIDDEN='true', BLOODDESK_IDLE_STOP_MINUTES='0', BLOODDESK_PREVIEW='false', BLOODDESK_STOP_ON_EXIT='false')

class Meter:
    def __init__(s, tool): s.t, s.calls, s.ms, s.pics, s.kb, s.chars = tool, 0, 0, 0, 0, 0
    def __call__(s, name, **a):
        t0 = time.monotonic(); r = s.t.call(name, **a); s.ms += (time.monotonic() - t0) * 1000; s.calls += 1
        for c in r['content']:
            if c['type'] == 'image': s.pics += 1; s.kb += len(c['data']) * .75 / 1024
            else: s.chars += len(c['text'])
        if r.get('isError'): raise RuntimeError(r['content'][0]['text'])
        return r['content'][0]['text']

def click(p): return dict(action='left_click', coordinate=p)
def typ(v): return dict(action='type', text=v)
def named(*fields, last): return [dict(action='fill', target=k, text=v) for k, v in fields] + [dict(action='left_click', target=k) for k in last]

def app_old(m, pt):
    m('computer', action='screenshot')
    m('batch', steps=[click(pt['name']), typ('Ada Lovelace'), click(pt['mail']), typ('ada@example.com'), click(pt['agree']), click(pt['sub'])])
def app_new(m, pt):
    m('computer', action='read')
    m('batch', steps=named(('Name field', 'Ada Lovelace'), ('Email field', 'ada@example.com'), last=['I agree', 'Submit form']), reply='text')
def web_old(m, pt):
    m('computer', action='screenshot')
    m('batch', steps=[click(pt['n']), typ('Ada Lovelace'), click(pt['e']), typ('ada@example.com'), click(pt['c']), click(pt['b'])])
    m('computer', action='wait_for_change', duration=3)
def web_new(m, pt):
    m('computer', action='read')
    m('batch', steps=named(('Name', 'Ada Lovelace'), ('Email', 'ada@example.com'), last=['I agree', 'Place order']) + [dict(action='wait_for', text='Thanks Ada')], reply='text')

def main():
    old, new, rounds = sys.argv[1], sys.argv[2], int(sys.argv[3])
    page = Path(tempfile.gettempdir()) / 'blooddesk-order.html'; page.write_text(PAGE)
    got = {}
    for turn in range(2):
        for v, binary in (('old', old), ('new', new))[::1 if turn else -1]:
            t = Tool([binary, 'mcp'], QUIET)
            d = Desktop(t, 'wayland', f'whole-{v}')
            try:
                for i in range(rounds):
                    d.reset(); time.sleep(1); n = len(d.rows()); m = Meter(t)
                    (app_old if v == 'old' else app_new)(m, d.pt); time.sleep(.3)
                    ok = [(r['e'], r.get('v')) for r in d.rows()[n:]].count(('submit', 'Thanks Ada Lovelace | ada@example.com | True')) == 1
                    got.setdefault(('window form', v), []).append((m, ok))
                os.kill(d.pid, 15)
                t.call('open', url=page.as_uri()); time.sleep(1.5)
                # The old way needs positions; take them from the browser's own description of the page.
                pt = web_points(new, t, v)
                for i in range(rounds):
                    t.call('computer', action='key', text='F5'); time.sleep(1.2); m = Meter(t)
                    (web_old if v == 'old' else web_new)(m, pt)
                    # Chromium tells its window title a moment after the page changed.
                    for _ in range(15):
                        ok = 'Thanks Ada Lovelace ada@example.com true' in t.call('windows', action='list')['content'][0]['text']
                        if ok: break
                        time.sleep(.1)
                    got.setdefault(('web form, answer after 0.4 s', v), []).append((m, ok))
            finally: t.call('desktop', action='stop'); t.close()
    mid = lambda x: statistics.median(x)
    for (task, v), rows in sorted(got.items()):
        ms = [m for m, _ in rows]
        print(f"{task:30} {v}: {ms[0].calls} calls {mid([m.ms for m in ms]):5.0f} ms [{min(m.ms for m in ms):.0f}-{max(m.ms for m in ms):.0f}]  {ms[0].pics} pictures {mid([m.kb for m in ms]):4.0f} KB  {mid([m.chars for m in ms]):5.0f} letters of text  wrong {sum(not ok for _, ok in rows)} of {len(rows)}")

def web_points(new, t, v):
    # Same page, same window size, same browser: positions are the same in both versions.
    if v == 'new':
        text = t.call('computer', action='read')['content'][0]['text']
        want = {'n': 'entry "Name"', 'e': 'entry "Email"', 'c': 'check box "I agree"', 'b': 'button "Place order"'}
        web_points.known = {k: json.loads('[' + next(l for l in text.split('\n') if w in l).split('(')[-1].split(')')[0] + ']') for k, w in want.items()}
    return web_points.known

if __name__ == '__main__': main()
