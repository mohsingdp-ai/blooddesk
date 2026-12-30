"""Counts lost input, wrong text and stale pictures on windows that react late.

  python3 reliable.py PATH/TO/blooddesk <wayland|x11> ROUNDS OUT.jsonl [old,old_fast,new]

`landed` means the window logged exactly the right event. `fresh` means the picture that came back
already showed the reaction. `honest` means it did, or the text said that it might not.
"""
import base64, collections, json, os, sys, tempfile, time
from pathlib import Path
import gi
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf
import bench
from bench import HERE, SYM, URDU, Tool

COLOURS = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (0, 1, 1), (1, 0, 1), (0, 0, 0)]

def pixel(r, x, y):
    data = [c['data'] for c in r['content'] if c['type'] == 'image']
    if not data: return None
    l = GdkPixbuf.PixbufLoader(); l.write(base64.b64decode(data[0])); l.close()
    p = l.get_pixbuf(); i = y * p.get_rowstride() + x * p.get_n_channels()
    return tuple(int(v > 127) for v in p.get_pixels()[i:i + 3])

class Window(bench.Desktop):
    def __init__(self, tool, backend, mode, tag):
        self.log = Path(tempfile.gettempdir()) / f'slow-{tag}.log'; self.log.unlink(missing_ok=True)
        tool.call('desktop', action='start')
        tool.call('open', command=f'env GDK_BACKEND={backend} python3 {HERE}/slow.py {mode} {self.log}')
        end = time.time() + 15
        while time.time() < end and not self.rows(): time.sleep(.1)
        geo = self.rows()[0]; self.pid = geo['pid']
        env = dict(x.split('=', 1) for x in open(f'/proc/{self.pid}/environ').read().split('\0') if '=' in x)
        self.instance = env['HYPRLAND_INSTANCE_SIGNATURE']
        assert self.instance != os.environ['HYPRLAND_INSTANCE_SIGNATURE']
        w = [c for c in json.loads(self.hypr('clients', '-j')) if c['title'] == 'SlowBench'][0]
        assert w['xwayland'] == (backend == 'x11')
        self.pt = {k: [w['at'][0] + v[0], w['at'][1] + v[1]] for k, v in geo['d'].items()}
        # Beside the cursor and its name tag, which are drawn into pictures.
        self.box = (self.pt['box'][0] - 200, self.pt['box'][1] + 40)
    def quiet(self):
        """Waits until nothing more is coming."""
        n = -1
        while n != len(self.rows()): n = len(self.rows()); time.sleep(.8)

def main():
    binary, backend, rounds, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), open(sys.argv[4], 'a')
    quiet = lambda p: {f'{p}_START_HIDDEN': 'true', f'{p}_IDLE_STOP_MINUTES': '0', f'{p}_PREVIEW': 'false', f'{p}_STOP_ON_EXIT': 'false'}
    old = quiet('AGENTDESK') | dict(AGENTDESK_WORKSPACE='benchold')
    make = {'old': lambda: Tool([sys.executable, '-c', bench.PRIVATE], old),
            'old_fast': lambda: Tool([sys.executable, '-c', bench.PRIVATE], old | dict(AGENTDESK_SETTLE_MS='0', AGENTDESK_CURSOR_GLIDE_MS='0')),
            'new': lambda: Tool([binary, 'mcp'], quiet('BLOODDESK'))}
    use = sys.argv[5].split(',') if len(sys.argv) > 5 else ['old', 'old_fast', 'new']
    for v in use:
        t = make[v]()
        for mode in ['fast', 'block', 'timer', 'child']:
            d = Window(t, backend, mode, f'{v}-{backend}-{mode}')
            c = lambda **a: t.call('computer', **a)
            for i in range(rounds):
                tests = {
                    'click': (lambda: c(action='left_click', coordinate=d.pt['button']), [('click', None)]),
                    'key': (lambda: c(action='key', text='F5'), [('key', None)]),
                    'type': (lambda: (c(action='left_click', coordinate=d.pt['first']), c(action='key', text='ctrl+a'), c(action='type', text=f'{i} {SYM}'))[-1], [('first', f'{i} {SYM}')]),
                    'urdu': (lambda: (c(action='left_click', coordinate=d.pt['second']), c(action='key', text='ctrl+a'), c(action='type', text=f'{i} {URDU}'))[-1], [('second', f'{i} {URDU}')]),
                }
                if v == 'new':
                    click = lambda k: dict(action='left_click', coordinate=d.pt[k])
                    tests['burst'] = (lambda: t.call('batch', screenshot=False, steps=[click('button')] * 5 + [
                        click('first'), dict(action='key', text='ctrl+a'), dict(action='type', text=f'b{i} {SYM}'), dict(action='key', text='Tab'),
                        dict(action='key', text='ctrl+a'), dict(action='type', text=f'b{i} {URDU}'), click('button')]),
                        [('click', None)] * 5 + [('first', f'b{i} {SYM}'), ('second', f'b{i} {URDU}'), ('click', None)])
                for name, (do, want) in tests.items():
                    d.quiet(); n = len(d.rows()); t0 = time.monotonic(); r = do(); ms = (time.monotonic() - t0) * 1000
                    colour = pixel(r, *d.box); d.quiet(); rows = d.rows()
                    # GTK reports replacing selected text as emptying it first.
                    got = [(e['e'], e['v']) for e in rows[n:] if e['v'] != '']
                    text = r['content'][0]['text']
                    fresh = None if name == 'burst' else colour == COLOURS[rows[-1].get('n', 0) % 7]
                    # Timers and helpers may finish out of order.
                    landed = sorted(map(str, got)) == sorted(map(str, want))
                    honest = fresh is not False or any(s in text for s in ('still', 'Nothing visible', 'busy', 'so far'))
                    out.write(json.dumps(dict(be=backend, v=v, mode=mode, st=name, ms=round(ms, 1), landed=landed, fresh=fresh, honest=honest, text=text[-120:], got=None if landed else got), ensure_ascii=False) + '\n'); out.flush()
            os.kill(d.pid, 15); time.sleep(.3)
        t.call('desktop', action='stop'); t.close()

if __name__ == '__main__': main()
