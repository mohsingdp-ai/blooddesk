"""Checks real-screen mode on a stand-in desktop: giving way to the user, Escape, the clipboard, other
workspaces and screens, X11, and a screen where something moves all the time.

  python3 real.py PATH/TO/blooddesk [ROUNDS] [ime]

ime runs an input method (fcitx5) on the stand-in, which all keys then pass through.
"""
import json, statistics, subprocess, sys, threading, time
from pathlib import Path
from bench import SYM, URDU
from standin import HERE, RUN, StandIn

PAGE = '''<!doctype html><meta charset=utf-8><title>RealPage</title><style>input,button{display:block;margin:14px;width:300px;padding:8px}</style>
<label>Name <input id=n></label><label>City <input id=c></label><button onclick="o.textContent='Thanks '+n.value+', '+c.value">Place order</button><p id=o>Nothing</p>'''
bad = 0
def check(name, ok, note=''):
    global bad; bad += not ok
    print('ok  ' if ok else 'FAIL', name, note, flush=True)

def text(r): return r['content'][0]['text']
def timed(f):
    t = time.monotonic(); r = f(); return r, (time.monotonic() - t) * 1000

class App:
    def __init__(s, st, backend, title):
        s.log = Path(f'/tmp/real-{title}.log'); s.log.unlink(missing_ok=True); s.title = title
        s.win = st.run(f'env GDK_BACKEND={backend} python3 {HERE}/app.py {title} {s.log}', title)
        while not s.last('geo'): time.sleep(.05)
    def rows(s): return [json.loads(l) for l in s.log.read_text().splitlines()]
    def last(s, e): return ([r.get('v', r.get('n', r.get('d'))) for r in s.rows() if r['e'] == e] or [None])[-1]

def main():
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    st = StandIn(sys.argv[1])
    try:
        if 'ime' in sys.argv:
            st.run(f'env XDG_CONFIG_HOME={RUN}/fc XDG_DATA_HOME={RUN}/fd fcitx5 --disable notificationitem,clipboard'); time.sleep(2)
            st.run('foot -T Ime', 'Ime'); time.sleep(.5); check('input method takes the keys', 'fcitx' in st.ctl('-j', 'devices'))
            st.eval('hl.dispatch(hl.dsp.window.close())'); time.sleep(.5)
        a = App(st, 'wayland', 'RealOne'); t = st.tool()
        call = lambda **k: t.call('computer', **k)

        # The user is busy: input waits for a pause.
        call(action='screenshot'); n = a.last('click') or 0
        st.user(); r, ms = timed(lambda: call(action='left_click', target='Add one', reply='none'))
        check('input waits until the user pauses', a.last('click') == n + 1 and 500 < ms < 900, f'{ms:.0f} ms')
        r, ms = timed(lambda: call(action='left_click', target='Add one', reply='none'))
        check('and not when the user is idle', a.last('click') == n + 2 and ms < 150, f'{ms:.0f} ms')
        # Looking never waits.
        st.user(); r, ms = timed(lambda: call(action='screenshot')); check('looking never waits', ms < 150, f'{ms:.0f} ms')
        time.sleep(.8)

        # The user moves the mouse in the middle of a batch.
        n = a.last('click'); steps = [dict(action='left_click', target='Add one'), dict(action='wait', duration=.5), dict(action='left_click', target='Add one')]
        threading.Timer(.3, st.user).start(); r = t.call('batch', steps=steps, reply='none')
        check('a touch stops the rest of a batch', r.get('isError') and a.last('click') == n + 1, text(r)[:110])
        time.sleep(.8)
        # ... while a long text is typed.
        threading.Timer(.02, st.user).start(); r = call(action='fill', target='Name field', text='x' * 280, reply='none')
        got = len(a.last('name') or ''); check('a touch stops typing', r.get('isError') and got < 280, f'{got} of 280 letters'); time.sleep(.8)

        # Escape while the agent works, and shortly after.
        n = a.last('click'); threading.Timer(.3, lambda: st.user(1, 1, 1)).start(); r = t.call('batch', steps=steps, reply='none')
        check('Escape stops the agent', r.get('isError') and 'Escape' in text(r) and a.last('click') == n + 1, text(r)[:90])
        time.sleep(1); r = call(action='left_click', target='Add one'); check('and keeps it stopped', r.get('isError') and a.last('click') == n + 1)
        r = t.call('windows', action='close'); check('also for windows', r.get('isError') and len(st.clients()) == 1)
        r = t.call('open', command='foot'); check('also for open', r.get('isError') and len(st.clients()) == 1)
        check('looking still works', not call(action='screenshot').get('isError'))
        subprocess.run([sys.argv[1], 'release'], env=st.env, capture_output=True)
        st.like_real()  # release also reloads the settings of a private desktop, which the stand-in is
        r = call(action='left_click', target='Add one'); check('release lets it go on', not r.get('isError') and a.last('click') == n + 2, text(r)[:90])
        st.user(1, 1, 1); time.sleep(.8); r = call(action='left_click', target='Add one'); check('Escape between two calls stops it too', r.get('isError'))
        t.call('desktop', action='reclaim'); r = call(action='left_click', target='Add one'); check('reclaim lets it go on', not r.get('isError'))

        # A held button is let go.
        call(action='left_mouse_down', coordinate=[a.win['at'][0] + 300, a.win['at'][1] + 500]); st.user(); time.sleep(.01)
        threading.Timer(.05, st.user).start(); t.call('batch', steps=[dict(action='wait', duration=.2), dict(action='mouse_move', coordinate=[500, 500])], reply='none'); time.sleep(.8)
        r = call(action='left_click', target='Add one'); check('clicks work after a stopped drag', not r.get('isError'), text(r)[:80])

        # The clipboard, with a history that reads every copy, as Omarchy has.
        seen = Path('/tmp/real-history.log'); seen.write_text(''); script = RUN / 'history.sh'; script.write_text(f'echo "$CLIPBOARD_STATE $(cat)" >> {seen}')
        st.run(f'wl-paste --type text --watch sh {script}'); time.sleep(.3)
        st.copy('the user copied this'); time.sleep(.2)
        call(action='fill', target='Name field', text='plain text', reply='none'); check('short text leaves the clipboard alone', a.last('name') == 'plain text' and st.paste() == 'the user copied this')
        wrong = kept = 0
        for i in range(rounds):
            st.copy(f'copy {i} ہے'); time.sleep(.05)
            r = call(action='fill', target='Email field', text=f'{URDU} {i}', reply='none'); wrong += a.last('mail') != f'{URDU} {i}'
            time.sleep(.75); kept += st.paste() == f'copy {i} ہے'
        check('Urdu arrives and the clipboard comes back', wrong == 0 and kept == rounds, f'{rounds - wrong} and {kept} of {rounds}')
        for i in range(rounds): r = t.call('batch', steps=[dict(action='fill', target=f, text=f'{URDU}{i}{k}') for k, f in enumerate(['Name field', 'Email field'] * 2)], reply='none')
        time.sleep(.75); check('also when pasting many times in a row', a.last('mail') == f'{URDU}{rounds - 1}3' and st.paste() == f'copy {rounds - 1} ہے', repr(st.paste()))

        call(action='fill', target='Email field', text=URDU, reply='none'); st.copy('copied right after'); time.sleep(.75)
        check('what the user copies right after stays', st.paste() == 'copied right after', repr(st.paste()))
        t.call('batch', steps=[dict(action='fill', target='Email field', text=URDU), dict(action='left_click', target='Name field'), dict(action='key', text='ctrl+a'), dict(action='key', text='ctrl+v')], reply='none'); time.sleep(.2)
        check("ctrl+v pastes the user's clipboard", (a.last('mail'), a.last('name')) == (URDU, 'copied right after'), repr(a.last('name')))
        lines = [l for l in seen.read_text().splitlines() if URDU in l]; check('the history is told not to keep ours', lines and all(l.startswith('sensitive') for l in lines), f'{len(lines)} reads')
        r = t.call('batch', steps=[dict(action='left_click', target='I agree'), dict(action='type', text=URDU)], reply='none'); check('says so when nothing took the text', r.get('isError'), text(r)[:120])
        st.copy(f'copy {rounds - 1} ہے'); time.sleep(.2)

        # Symbols, key by key.
        wrong = 0
        for i in range(rounds):
            v = f'{i} aZ09 !@#$%^&*()_+-=[]{{}}|;:\'",.<>/?`~\\ ' + 'Hello hello  00 ' * 5
            call(action='fill', target='Name field', text=v, reply='none'); wrong += a.last('name') != v
        check('letters and symbols typed as keys', wrong == 0, f'{wrong} wrong of {rounds}')

        # X11 under the same scale.
        x = App(st, 'x11', 'RealXeleven'); r = t.call('windows', action='focus', window='RealXeleven'); wrong = 0
        w = [c for c in st.clients() if c['title'] == 'RealXeleven'][0]; d = [r for r in x.rows() if r['e'] == 'geo'][-1]['d']
        # Hyprland gives X11 windows real pixels or logical ones, depending on xwayland.force_zero_scaling.
        k = [w['size'][0] / 700, w['size'][1] / 560]
        pt = lambda n: [round(w['at'][i] + d[n][i] * k[i]) for i in (0, 1)]
        for i in range(rounds):
            v = f'x{i} ' + 'aBc 1!' * 8; n = x.last('click') or 0
            r = t.call('batch', steps=[dict(action='left_click', coordinate=pt('add')), dict(action='fill', coordinate=pt('name'), text=v), dict(action='fill', coordinate=pt('mail'), text=f'{URDU}{i}')], reply='none'); time.sleep(.15)
            got = (x.last('name'), x.last('mail'), x.last('click')); wrong += got != (v, f'{URDU}{i}', n + 1)
            if got != (v, f'{URDU}{i}', n + 1) and wrong < 3: print('    ', got, v, n, text(r))
        check('X11 application', wrong == 0, f'{wrong} wrong of {rounds}')

        # By name: Chromium, and X11 applications that Omarchy leaves unscaled, give positions in real pixels.
        def by_name(app, title):
            t.call('windows', action='focus', window=title); wrong = 0
            for i in range(rounds):
                n = app.last('click') or 0; v = f'n{i} aBc'
                t.call('batch', steps=[dict(action='fill', target='Name field', text=v), dict(action='left_click', target='Add one')], reply='none'); time.sleep(.15)
                wrong += (app.last('name'), app.last('click')) != (v, n + 1)
            return wrong
        wrong = by_name(x, 'RealXeleven'); check('X11 application by name', wrong == 0, f'{wrong} wrong of {rounds}')
        st.eval('hl.config({ xwayland = { force_zero_scaling = true } })'); z = App(st, 'x11', 'RealUnscaled'); wrong = by_name(z, 'RealUnscaled')
        check('unscaled X11 application by name', wrong == 0, f"{wrong} wrong of {rounds}, window {[c for c in st.clients() if c['title'] == 'RealUnscaled'][0]['size']}")
        st.eval('hl.dispatch(hl.dsp.window.close())'); time.sleep(.3); st.eval('hl.config({ xwayland = { force_zero_scaling = false } })')
        page = Path('/tmp/real-page.html'); page.write_text(PAGE)
        for kind, size in (('tiled', None), ('floating', (740, 620))):
            st.run(f'chromium --user-data-dir={RUN}/chromium --no-first-run --ozone-platform=wayland --password-store=basic --force-renderer-accessibility --new-window {page.as_uri()}', 'RealPage'); time.sleep(1)
            if size: st.eval('hl.dispatch(hl.dsp.window.float({ action = "on" }))'); st.eval(f'hl.dispatch(hl.dsp.window.resize({{ x = {size[0]}, y = {size[1]} }}))'); st.eval('hl.dispatch(hl.dsp.window.move({ x = 333, y = 111 }))'); time.sleep(.5)
            wrong = 0
            for i in range(rounds):
                r = t.call('batch', steps=[dict(action='fill', target='Name', text=f'n{i}'), dict(action='fill', target='City', text=f'{URDU}{i}'), dict(action='left_click', target='Place order'), dict(action='wait_for', text=f'Thanks n{i}, {URDU}{i}', duration=2)], reply='text')
                wrong += bool(r.get('isError')) or f'Thanks n{i}, {URDU}{i}' not in text(r)
                if wrong == 1: print('    ', text(r)[:300].replace('\n', ' | '))
            box = [c for c in st.clients() if 'RealPage' in c['title']][0]
            check(f'Chromium by name, {kind}', wrong == 0, f"{wrong} wrong of {rounds}, at {box['at']} size {box['size']}")
            st.eval('hl.dispatch(hl.dsp.window.close())'); time.sleep(1)

        # Both windows are at the same place; focus must bring the right one to the front.
        n, m = a.last('click'), x.last('click')
        for i in range(rounds):
            for w in (a, x): t.call('batch', steps=[dict(action='left_click', target='Add one')], reply='none') if not t.call('windows', action='focus', window=w.title).get('isError') else 0
        check('focus brings covered windows to the front', (a.last('click'), x.last('click')) == (n + rounds, m + rounds))

        # Another workspace: listed as hidden, reached by focus.
        st.eval(f'hl.dispatch(hl.dsp.window.move({{ window = "address:{x.win["address"]}", workspace = "3", follow = false }}))'); time.sleep(.3)
        l = json.loads(text(t.call('windows', action='list')))['windows']; hid = [w for w in l if w['title'] == 'RealXeleven'][0]
        t.call('windows', action='focus', window='RealXeleven'); time.sleep(.3); l = json.loads(text(t.call('windows', action='list')))['windows']
        now = [w for w in l if w['title'] == 'RealXeleven'][0]; check('a window on another workspace', not hid['visible'] and now['visible'] and now['focused'])
        t.call('windows', action='focus', window='RealOne')

        # Something moves all the time.
        st.run("foot -T Moving -W 60x10 sh -c 'while :; do date +%N; sleep 0.01; done'", 'Moving'); t.call('windows', action='focus', window='RealOne'); time.sleep(.3)
        ms = []; n = a.last('click')
        for _ in range(rounds): r, m = timed(lambda: call(action='left_click', target='Add one')); ms.append(m)
        check('clicks beside something that moves', a.last('click') == n + rounds and statistics.median(ms) < 400, f'{statistics.median(ms):.0f} ms with a picture [{min(ms):.0f}-{max(ms):.0f}]')
        r, m = timed(lambda: t.call('batch', steps=[dict(action='left_click', target='Add one')] * 5, reply='none')); check('and five in a batch', a.last('click') == n + rounds + 5, f'{m:.0f} ms')

        # A second screen, right of the first, with another scale.
        st.ctl('output', 'create', 'headless', 'SECOND'); time.sleep(.3)
        st.eval('hl.monitor({ output = "SECOND", mode = "2560x1440@60", position = "1536x0", scale = 1 })'); time.sleep(.4)
        st.eval('hl.dispatch(hl.dsp.focus({ monitor = "SECOND" }))'); time.sleep(.2); b = App(st, 'wayland', 'RealSecond'); time.sleep(.3)
        r = call(action='screenshot'); size = text(r)[:20]
        r = t.call('batch', steps=[dict(action='left_click', target='Add one'), dict(action='fill', target='Name field', text='second')])
        check('a second screen', b.last('click') == 1 and b.last('name') == 'second', size + ' ' + text(r)[:80])
        w = [w for w in json.loads(text(t.call('windows', action='list')))['windows'] if w['title'] == 'RealSecond'][0]
        r = call(action='left_click', coordinate=[round(w['x'] + (58 + 0) * 1568 / 2560), round(w['y'] + 113 * 1568 / 2560)]); check('by position too', b.last('click') == 2, text(r)[:60])
        st.ctl('dispatch', 'hl.dsp.dpms({ action = "off" })'); time.sleep(.3)
        r, ms = timed(lambda: call(action='left_click', target='Add one')); check('says at once that the screen is off', 'switched off' in text(r) and ms < 100, f'{ms:.0f} ms')
        t.close()
        check('the clipboard outlives the agent', st.paste().startswith('copy'), repr(st.paste()))
        check('the desktop outlives the agent', len(st.clients()) == 4)
    finally: st.close()
    print('failures', bad)

if __name__ == '__main__': main()
