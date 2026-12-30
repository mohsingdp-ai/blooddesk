"""Times the same tasks on blooddesk and cua-driver, in one private desktop with one GTK test window.

  python3 cua.py PATH/TO/blooddesk <wayland|x11> BLOCKS ROUNDS OUT.jsonl [variants]

Only one tool runs at a time: each block starts one server, does ROUNDS rounds and closes it, and the
blocks run in random order. A step only counts when the window's own log shows the right input.
cua gets the reads it needs before a step (view number, control names) for free.
"""
import json, os, random, re, sys, time
from bench import SYM, URDU, Desktop, Tool, batched, correct, one_by_one, pictures

NAME, MAIL = 'Ada Lovelace', 'ada@example.com'
text = lambda r: ' '.join(c.get('text', '') for c in r['content'])

class Default:
    """cua's default tools: act on named controls, one call per task."""
    def __init__(self, t, d): self.t = t; t.call('apps', select=d.pid)
    def prepare(self):
        r = text(self.t.call('computer', query='Add one')); m = re.search(r'[Vv]iew (\d+)', r)
        if not m: raise SystemExit('no view: ' + r[:1500])
        self.view = int(m[1])
    def do(self, st, d):
        act = lambda *a: self.t.call('computer', view=self.view, actions=list(a))
        if st == 'shot': return self.t.call('computer')
        if st == 'click': return act(dict(click=dict(name='Add one')))
        if st in ('sym', 'urdu'): return act(dict(type=dict(name='Name field', value=SYM if st == 'sym' else URDU)))
        if st == 'scroll':
            x, y = [a - b for a, b in zip(d.pt['list'], d.at)]
            return act(dict(scroll=dict(x=x, y=y, direction='down', amount=5)))
        if st == 'key': return act(dict(shortcut='save'))
        if st == 'ten': return act(*[dict(click=dict(name='Add one'))] * 10)
        return act(dict(set=dict(name='Name field', value=NAME)), dict(set=dict(name='Email field', value=MAIL)),
                   dict(click=dict(name='I agree')), dict(click=dict(name='Submit form')))

class Full:
    """cua's individual tools: act on named controls, no picture."""
    def __init__(self, t, d): self.t, self.w = t, dict(pid=d.pid, window_id=d.window)
    def prepare(self):
        s = self.t.call('get_window_state', **self.w, include_screenshot=False, max_elements=12)['structuredContent']
        self.token = {m[2]: f"{s['snapshot_id']}:{m[1]}" for m in re.finditer(r'- \[(\d+)\] \S[^"\n]*"([^"]*)"', s['tree_markdown'])}
    def do(self, st, d):
        c = lambda tool, **a: self.t.call(tool, **self.w, **a)
        k = self.token
        if st == 'shot': return c('get_window_state', include_accessibility_tree=False)
        if st == 'click': return c('click', element_token=k['Add one'])
        if st in ('sym', 'urdu'): return c('type_text', element_token=k['Name field'], text=SYM if st == 'sym' else URDU)
        if st == 'scroll':
            x, y = [a - b for a, b in zip(d.pt['list'], d.at)]
            return c('scroll', x=x, y=y, direction='down', amount=5)
        if st == 'key': return c('press_key', key='s', modifiers=['ctrl'])
        step = lambda tool, name, **a: dict(tool=tool, args=dict(element_token=k[name], **a))
        if st == 'ten': return c('run_steps', steps=[step('click', 'Add one')] * 10)
        return c('run_steps', steps=[step('set_value', 'Name field', value=NAME), step('set_value', 'Email field', value=MAIL),
                                     step('click', 'I agree'), step('click', 'Submit form')])

class Position:
    """cua's desktop scope: real pointer and keyboard at a position, like blooddesk. No picture."""
    def __init__(self, t, d): self.t = t
    def prepare(self): pass
    def do(self, st, d):
        c = lambda tool, **a: self.t.call(tool, scope='desktop', **a)
        click = lambda k: c('click', x=d.pt[k][0], y=d.pt[k][1])
        if st == 'shot': return self.t.call('get_desktop_state')
        if st == 'click': return click('add')
        if st in ('sym', 'urdu'): click('name'); return c('type_text', text=SYM if st == 'sym' else URDU)
        if st == 'scroll': return c('scroll', x=d.pt['list'][0], y=d.pt['list'][1], direction='down', amount=5)
        if st == 'key': return c('press_key', key='s', modifiers=['ctrl'])
        if st == 'ten': return [click('add') for _ in range(10)][-1]
        for k, v in (('name', NAME), ('mail', MAIL)): click(k); c('type_text', text=v)
        click('agree'); return click('sub')

class Blood:
    def __init__(self, how, **opt): self.how, self.opt = how, opt
    def __call__(self, t, d): self.t = t; return self
    def prepare(self): pass
    def do(self, st, d):
        if st == 'ten': return self.t.call('batch', steps=[dict(action='left_click', coordinate=d.pt['add'])] * 10, **self.opt)
        return self.how(self.t, d, st, **self.opt)

ALL, TYPED = ['shot', 'click', 'sym', 'urdu', 'scroll', 'key', 'form', 'ten'], ['sym', 'urdu', 'form', 'ten']
# variant: server, adapter, tasks, whether actions return a picture
VARIANTS = {
    'blood': ('blood', Blood(one_by_one), ALL[:-1], True),
    'blood_batch': ('blood', Blood(batched), TYPED, True),
    'blood_nopic': ('blood', Blood(one_by_one, screenshot=False), ALL[1:-1], False),
    'blood_batch_nopic': ('blood', Blood(batched, screenshot=False), TYPED, False),
    'cua': ('cua-driver mcp', Default, ALL, True),
    'cua_tools': ('cua-driver mcp --legacy-mcp', Full, ALL, False),
    'cua_position': ('cua-driver mcp --legacy-mcp', Position, ALL, False),
}

def landed(st, r, rows, picture):
    if st != 'ten': return correct(st, r, rows, picture)
    return not r.get('isError') and picture == bool(pictures(r)) and sum(e['e'] == 'click' for e in rows) == 10

def main():
    binary, backend, blocks, rounds, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), open(sys.argv[5], 'a')
    use = sys.argv[6].split(',') if len(sys.argv) > 6 else list(VARIANTS)
    quiet = dict(BLOODDESK_START_HIDDEN='true', BLOODDESK_IDLE_STOP_MINUTES='0', BLOODDESK_PREVIEW='false', BLOODDESK_STOP_ON_EXIT='false')
    host = Tool([binary, 'mcp'], quiet)
    try:
        host.call('desktop', action='start')
        host.call('open', command='/usr/lib/at-spi2-registryd')  # without it cua sees no controls
        d = Desktop(host, backend, f'cua-{backend}')
        w = [c for c in json.loads(d.hypr('clients', '-j')) if c['title'] == 'CuaBench'][0]
        d.at, d.window = w['at'], int(w['address'], 16)
        inside = dict(x.split('=', 1) for x in open(f'/proc/{d.pid}/environ').read().split('\0') if '=' in x)
        inside = {k: inside[k] for k in ('WAYLAND_DISPLAY', 'DISPLAY', 'HYPRLAND_INSTANCE_SIGNATURE', 'DBUS_SESSION_BUS_ADDRESS')}
        inside |= dict(XDG_SESSION_TYPE='wayland', XDG_CURRENT_DESKTOP='Hyprland')
        for b in range(blocks):
            for v in random.sample(use, len(use)):
                server, make, tasks, picture = VARIANTS[v]
                t = Tool([binary, 'mcp'], quiet) if server == 'blood' else Tool(server.split(), inside)
                try:
                    a = make(t, d)
                    for i in range(rounds):
                        for st in tasks:
                            d.reset(); a.prepare(); n = len(d.rows()); err = None
                            t0 = time.monotonic()
                            try: r = a.do(st, d)
                            except Exception as e: r, err = dict(isError=True, content=[]), repr(e)
                            ms = (time.monotonic() - t0) * 1000
                            time.sleep(.3)
                            rows = d.rows()[n:]; good = landed(st, r, rows, picture or st == 'shot')
                            if not good and not err: err = text(r)[:300]
                            out.write(json.dumps(dict(be=backend, v=v, i=b * rounds + i, st=st, ms=round(ms, 2), ok=good, err=err,
                                                      got=None if good else rows[-4:]), ensure_ascii=False) + '\n'); out.flush()
                finally: t.close()
        os.kill(d.pid, 15)
    finally:
        host.call('desktop', action='stop'); host.close()

if __name__ == '__main__': main()
