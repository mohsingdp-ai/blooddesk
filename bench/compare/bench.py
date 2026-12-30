"""Times the same tasks on agentdesk (default and with its pauses at 0) and on blooddesk.

  python3 bench.py PATH/TO/blooddesk <wayland|x11> ROUNDS OUT.jsonl [variants]

Each tool gets a private desktop of its own with the same GTK test window. A step only counts when
the window's own log shows that the right input arrived. Variants run in random order each round.
"""
import json, os, queue, random, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYM = 'aZ 09 !@#$%^&*()_+-=[]{}|;:\'",.<>/?`~\\ é ü'
URDU = 'السلام علیکم، یہ ٹیسٹ ہے ۱۲۳'
AGENTDESK = Path.home() / '.claude/plugins/cache/omarchy-computer-use/omarchy-computer-use/0.2.5'
PRIVATE = f"""
import sys, os; from pathlib import Path
sys.path.insert(0, {str(AGENTDESK)!r})
from agentdesk import config
r = Path(os.environ['XDG_RUNTIME_DIR']) / 'agentdesk-bench'; r.mkdir(exist_ok=True, mode=0o700)
d = Path({tempfile.gettempdir()!r}) / 'agentdesk-bench-data'; d.mkdir(exist_ok=True)
config.runtime_dir = lambda: r
config.data_dir = lambda: d
from agentdesk import mcp; mcp.serve()
"""

class Tool:
    """One MCP server process."""
    def __init__(self, cmd, env):
        self.p = subprocess.Popen(cmd, stdin=-1, stdout=-1, stderr=subprocess.DEVNULL, text=True, bufsize=1, env={**os.environ, **env})
        self.q, self.i = queue.Queue(), 0
        threading.Thread(target=lambda: [self.q.put(l) for l in self.p.stdout], daemon=True).start()
        self.rpc('initialize', dict(protocolVersion='2025-06-18', capabilities={}, clientInfo=dict(name='bench', version='1')))
    def rpc(self, method, params, timeout=60):
        self.i += 1
        self.p.stdin.write(json.dumps(dict(jsonrpc='2.0', id=self.i, method=method, params=params)) + '\n'); self.p.stdin.flush()
        while True:
            r = json.loads(self.q.get(timeout=timeout))
            if r.get('id') == self.i: return r
    def call(self, tool, **args):
        return self.rpc('tools/call', dict(name=tool, arguments=args))['result']
    def close(self):
        self.p.stdin.close()
        try: self.p.wait(10)
        except subprocess.TimeoutExpired: self.p.kill()

class Desktop:
    """The test window on one tool's desktop."""
    def __init__(self, tool, backend, tag):
        self.log = Path(tempfile.gettempdir()) / f'bench-{tag}.log'; self.log.unlink(missing_ok=True)
        tool.call('desktop', action='start')
        tool.call('open', command=f'env GDK_BACKEND={backend} python3 {HERE}/app.py CuaBench {self.log}')
        end = time.time() + 15
        while time.time() < end and not [r for r in self.rows() if r['e'] == 'geo']: time.sleep(.1)
        geo = [r for r in self.rows() if r['e'] == 'geo'][0]
        self.pid = geo['pid']
        env = dict(x.split('=', 1) for x in open(f'/proc/{self.pid}/environ').read().split('\0') if '=' in x)
        self.instance = env['HYPRLAND_INSTANCE_SIGNATURE']
        assert self.instance != os.environ['HYPRLAND_INSTANCE_SIGNATURE'], 'would touch the real desktop'
        w = [c for c in json.loads(self.hypr('clients', '-j')) if c['title'] == 'CuaBench'][0]
        assert w['xwayland'] == (backend == 'x11')
        self.pt = {k: [w['at'][0] + v[0], w['at'][1] + v[1]] for k, v in geo['d'].items()}
    def hypr(self, *a): return subprocess.run(['hyprctl', '--instance', self.instance, *a], capture_output=True, text=True).stdout
    def rows(self): return [json.loads(l) for l in open(self.log)] if self.log.exists() else []
    def reset(self): os.kill(self.pid, 10); time.sleep(.2)

def pictures(r): return sum(c['type'] == 'image' and len(c['data']) > 5000 for c in r['content'])

def one_by_one(t, d, st, **opt):
    c = lambda **a: t.call('computer', **a, **opt)
    click = lambda k: c(action='left_click', coordinate=d.pt[k])
    if st == 'list': return t.call('windows', action='list')
    if st == 'shot': return c(action='screenshot')
    if st == 'click': return click('add')
    if st in ('sym', 'urdu'):
        click('name'); return c(action='type', text=SYM if st == 'sym' else URDU)
    if st == 'scroll': return c(action='scroll', coordinate=d.pt['list'], scroll_direction='down', scroll_amount=5)
    if st == 'key': return c(action='key', text='ctrl+s')
    if st == 'form':
        for k, v in (('name', 'Ada Lovelace'), ('mail', 'ada@example.com')): click(k); c(action='type', text=v)
        click('agree'); return click('sub')

def batched(t, d, st, **opt):
    click = lambda k: dict(action='left_click', coordinate=d.pt[k])
    typ = lambda v: dict(action='type', text=v)
    if st in ('sym', 'urdu'): steps = [click('name'), typ(SYM if st == 'sym' else URDU)]
    elif st == 'form': steps = [click('name'), typ('Ada Lovelace'), click('mail'), typ('ada@example.com'), click('agree'), click('sub')]
    else: return None
    return t.call('batch', steps=steps, **opt)

def correct(st, r, rows, picture):
    if r.get('isError'): return False
    if st == 'list': return 'CuaBench' in json.dumps(r)
    if picture != bool(pictures(r)): return False
    k = [(e['e'], e.get('v')) for e in rows]
    if st == 'click': return [x[0] for x in k].count('click') == 1
    if st in ('sym', 'urdu'): return [x[1] for x in k if x[0] == 'name'][-1:] == [SYM if st == 'sym' else URDU]
    if st == 'scroll': return any(x[0] == 'scroll' and x[1] > 0 for x in k)
    if st == 'key': return k.count(('save', None)) == 1
    if st == 'form': return k.count(('submit', 'Thanks Ada Lovelace | ada@example.com | True')) == 1
    return True

def main():
    binary, backend, rounds, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), open(sys.argv[4], 'a')
    quiet = lambda p: {f'{p}_START_HIDDEN': 'true', f'{p}_IDLE_STOP_MINUTES': '0', f'{p}_PREVIEW': 'false', f'{p}_STOP_ON_EXIT': 'false'}
    old = quiet('AGENTDESK') | dict(AGENTDESK_WORKSPACE='benchold')
    make = {
        'old': lambda: Tool([sys.executable, '-c', PRIVATE], old),
        'old_fast': lambda: Tool([sys.executable, '-c', PRIVATE], old | dict(AGENTDESK_SETTLE_MS='0', AGENTDESK_CURSOR_GLIDE_MS='0')),
        'new': lambda: Tool([binary, 'mcp'], quiet('BLOODDESK')),
    }
    # variant: server, how, options, whether a picture is expected
    variants = {
        'old': ('old', one_by_one, {}, True), 'old_fast': ('old_fast', one_by_one, {}, True),
        'new': ('new', one_by_one, {}, True), 'new_nopic': ('new', one_by_one, dict(screenshot=False), False),
        'new_batch': ('new', batched, {}, True), 'new_batch_nopic': ('new', batched, dict(screenshot=False), False),
    }
    use = sys.argv[5].split(',') if len(sys.argv) > 5 else list(variants)
    tools = {s: make[s]() for s in {variants[v][0] for v in use}}
    desks = {}
    for s, t in tools.items():
        side = s[:3]
        if side not in desks: desks[side] = Desktop(t, backend, f'{side}-{backend}')
    for i in range(rounds):
        for v in random.sample(use, len(use)):
            server, how, opt, picture = variants[v]
            t, d = tools[server], desks[server[:3]]
            for st in ['list', 'shot', 'click', 'sym', 'urdu', 'scroll', 'key', 'form']:
                if st in ('list', 'shot') and not picture or how is batched and st not in ('sym', 'urdu', 'form'): continue
                d.reset(); n = len(d.rows()); err = None
                t0 = time.monotonic()
                try: r = how(t, d, st, **opt)
                except Exception as e: r, err = dict(isError=True, content=[]), repr(e)
                ms = (time.monotonic() - t0) * 1000
                time.sleep(.3)
                rows = d.rows()[n:]; good = correct(st, r, rows, picture)
                if r.get('isError') and not err: err = json.dumps(r)[:300]
                out.write(json.dumps(dict(be=backend, v=v, i=i, st=st, ms=round(ms, 2), ok=good, err=err, got=None if good else rows[-4:]), ensure_ascii=False) + '\n'); out.flush()
    for d in desks.values(): os.kill(d.pid, 15)
    for s, t in tools.items():
        if s != 'old_fast': t.call('desktop', action='stop')
    for t in tools.values(): t.close()

if __name__ == "__main__": main()
