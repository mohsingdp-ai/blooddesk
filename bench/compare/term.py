"""Types a file into terminals and compares it byte for byte, once in separate calls and once as a batch.

  python3 term.py ROUNDS PATH/TO/blooddesk [ANOTHER/blooddesk ...]

`late` counts last pictures that differ from one taken 0.8 s later.
"""
import statistics, sys, tempfile, time
from pathlib import Path
from bench import SYM, URDU, Tool
from web import Image, differs

X11 = 'env -u WAYLAND_DISPLAY WINIT_UNIX_BACKEND=x11 alacritty -e bash --norc'
TERMINALS = {'foot': 'foot -e bash --norc', 'alacritty': 'alacritty -e bash --norc', 'alacritty x11': X11}

def main():
    out = Path(tempfile.mkdtemp(prefix='blooddesk-term-'))
    env = dict(BLOODDESK_START_HIDDEN='true', BLOODDESK_IDLE_STOP_MINUTES='0', BLOODDESK_PREVIEW='false', BLOODDESK_STOP_ON_EXIT='false')
    for binary in sys.argv[2:]:
        t = Tool([binary, 'mcp'], env)
        try:
            for name, command in TERMINALS.items():
                t.call('desktop', action='start'); t.call('open', command=command); time.sleep(1.5)
                times, wrong, late = dict(calls=[], batch=[]), 0, 0
                for i in range(int(sys.argv[1])):
                    body = f'{i} {SYM}\n{URDU}\n{"x" * 300}\nlast {i}\n'
                    for how in times:
                        f = out / f'{i}-{how}'; f.unlink(missing_ok=True)
                        steps = [dict(action='type', text=f"clear; cat > {f} <<'EOF'"), dict(action='key', text='Return'),
                                 dict(action='type', text=body + 'EOF'), dict(action='key', text='Return')]
                        t0 = time.monotonic()
                        if how == 'batch': r = t.call('batch', steps=steps)
                        else: r = [t.call('computer', **s) for s in steps][-1]
                        times[how].append((time.monotonic() - t0) * 1000)
                        time.sleep(.8)
                        late += bool(differs(Image(r), Image(t.call('computer', action='screenshot'))))
                        if not f.exists() or f.read_text() != body:
                            wrong += 1; print('  wrong', name, how, i, repr(f.read_text()[:200]) if f.exists() else 'no file')
                print(f"{Path(binary)} {name:14} wrong {wrong} late {late} of {2 * len(times['batch'])}  " + '  '.join(
                    f'{k} {statistics.median(v):.0f} ms [{min(v):.0f}-{max(v):.0f}]' for k, v in times.items()), flush=True)
                t.call('desktop', action='stop')
        finally:
            t.call('desktop', action='stop'); t.close()

if __name__ == '__main__': main()
