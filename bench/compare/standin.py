"""A hidden desktop that stands in for the user's real one, to test real-screen mode safely.

It has a scaled 144 Hz screen with animations, an X11 server and a clipboard of its own. `user()` sends the
key and mouse events a person would cause, through a pipe that blooddesk reads instead of /dev/input.
"""
import json, os, struct, subprocess, sys, time
from pathlib import Path
from bench import Tool

HERE = Path(__file__).resolve().parent
RUN = Path(f'/run/user/{os.getuid()}/bdr')

class StandIn:
    def __init__(s, binary, scale=1.25, width=1920, height=1080, hz=144):
        s.bin = binary; host = os.environ['XDG_RUNTIME_DIR']; wl = os.environ['WAYLAND_DISPLAY']
        RUN.mkdir(mode=0o700, exist_ok=True)
        if not (RUN / 'hypr').is_symlink(): (RUN / 'hypr').symlink_to(f'{host}/hypr')
        s.outer = {**os.environ, 'XDG_RUNTIME_DIR': str(RUN), 'WAYLAND_DISPLAY': wl if wl[0] == '/' else f'{host}/{wl}',
                   'BLOODDESK_PREVIEW': 'false', 'BLOODDESK_WIDTH': str(width), 'BLOODDESK_HEIGHT': str(height), 'BLOODDESK_IDLE_STOP_MINUTES': '0'}
        subprocess.run([binary, 'start', '--hidden'], env=s.outer, check=True)
        st = json.load(open(RUN / 'blooddesk/state.json')); s.pid, s.instance = st['pid'], st['instance']
        assert s.instance != os.environ['HYPRLAND_INSTANCE_SIGNATURE']
        inner = dict(x.split('=', 1) for x in open(f'/proc/{s.pid}/environ').read().split('\0') if '=' in x)
        s.input = RUN / 'input'; s.input.mkdir(exist_ok=True); fifo = s.input / 'event0'
        if not fifo.exists(): os.mkfifo(fifo)
        s.pipe = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
        s.env = {**inner, 'HYPRLAND_INSTANCE_SIGNATURE': s.instance, 'WAYLAND_DISPLAY': st['socket'], 'BLOODDESK_INPUT_DIR': str(s.input), 'BLOODDESK_SCREEN': 'real'}
        s.screen = f'hl.monitor({{ output = "AGENT", mode = "{width}x{height}@{hz}", position = "0x0", scale = {scale} }}) hl.config({{ animations = {{ enabled = true }} }})'
        s.like_real()
    def like_real(s):
        s.eval(s.screen); time.sleep(.5)
    def ctl(s, *a): return subprocess.run(['hyprctl', '-i', s.instance, *a], capture_output=True, text=True, env=s.outer).stdout
    def eval(s, code):
        out = s.ctl('eval', code); assert out.strip() == 'ok', out
    def run(s, command, wait=None):
        s.ctl('dispatch', f'hl.dsp.exec_cmd({json.dumps(command)})')
        end = time.time() + 20
        while wait and time.time() < end:
            for c in s.clients():
                if wait in c['title'] or wait in c['class']: time.sleep(.5); return c
            time.sleep(.05)
        assert not wait, f'{wait} did not open'
    def clients(s): return json.loads(s.ctl('-j', 'clients'))
    def tool(s, **env): return Tool([s.bin, 'mcp'], s.env | env)
    def user(s, kind=2, code=0, value=1):
        t = time.time(); os.write(s.pipe, struct.pack('qqHHi', int(t), int(t % 1 * 1e6), kind, code, value))
    def paste(s): return subprocess.run(['wl-paste', '-n'], capture_output=True, text=True, env=s.env).stdout
    def copy(s, text): subprocess.run(['wl-copy'], input=text, text=True, env=s.env, check=True)
    def close(s):
        os.close(s.pipe)
        # `stop` removes only blooddesk's own screen; Hyprland 0.57 crashes on exit when another was captured.
        for m in json.loads(s.ctl('-j', 'monitors', 'all')):
            if m['name'] != 'AGENT': s.ctl('output', 'remove', m['name'])
        subprocess.run([s.bin, 'stop'], env=s.outer)
        for f in ('real-stopped', 'clipboard'): (RUN / 'blooddesk' / f).unlink(missing_ok=True)
        (RUN / 'hypr').unlink(missing_ok=True); subprocess.run(['rm', '-rf', str(RUN)])
