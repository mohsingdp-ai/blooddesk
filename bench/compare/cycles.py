"""Starts and stops the private desktop again and again and counts the crashes it leaves.

  cycles.py old|BINARY ROUNDS [ui|portal|busy]
  ui      a window is open and a picture was taken just before the stop
  portal  also starts the desktop's own portal, as browsers do
  busy    a second program keeps taking pictures while the desktop stops
"""
import json, os, subprocess, sys, time
import bench

def crashes(since):
    out = subprocess.run(['coredumpctl', 'list', '--json=short', '--no-pager', f'--since=@{since:.0f}'], capture_output=True, text=True).stdout
    return [(os.path.basename(c['exe']), c['pid']) for c in (json.loads(out) if out.strip().startswith('[') else [])]

def leftovers(marks):
    found = []
    for p in filter(str.isdigit, os.listdir('/proc')):
        try: env = open(f'/proc/{p}/environ').read()
        except OSError: continue
        if any(f'HYPRLAND_INSTANCE_SIGNATURE={m}\0' in env for m in marks): found.append((p, open(f'/proc/{p}/comm').read().strip()))
    return found

def main():
    which, rounds, mode = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    P = 'AGENTDESK' if which == 'old' else 'BLOODDESK'
    env = {f'{P}_START_HIDDEN': 'true', f'{P}_PREVIEW': 'false'}
    start, marks, times = time.time() - 1, [], []
    for i in range(rounds):
        t = bench.Tool([sys.executable, '-c', bench.PRIVATE] if which == 'old' else [which, 'mcp'], env)
        log = f'/tmp/cycle-{i}.txt'
        if os.path.exists(log): os.remove(log)
        portal = 'busctl --user --timeout=5 call org.freedesktop.portal.Desktop /org/freedesktop/portal/desktop org.freedesktop.DBus.Peer Ping; sleep .5; ' if mode == 'portal' else ''
        t.call('desktop', action='start')
        t.call('open', command=f"foot -e sh -c '{portal}echo $HYPRLAND_INSTANCE_SIGNATURE $WAYLAND_DISPLAY > {log}; sleep 99'")
        while not os.path.exists(log) or not open(log).read().strip(): time.sleep(.05)
        mark, display = open(log).read().split(); marks.append(mark); assert mark != os.environ['HYPRLAND_INSTANCE_SIGNATURE']
        other = subprocess.Popen(['sh', '-c', f'while WAYLAND_DISPLAY={os.environ["XDG_RUNTIME_DIR"]}/{display} grim -t ppm - >/dev/null 2>&1; do :; done']) if mode == 'busy' else None
        if other: time.sleep(.4)
        t.call('computer', action='left_click', coordinate=[640, 400])
        t0 = time.monotonic(); t.call('desktop', action='stop'); times.append(round((time.monotonic() - t0) * 1000)); t.close()
        if other: other.wait(10)
        os.remove(log)
    time.sleep(4)  # systemd writes its records a little later
    c = crashes(start)
    print(which.split('/')[-1], mode, 'rounds', rounds, 'crashes', len(c), sorted({e for e, _ in c}), 'left running', leftovers(marks), 'stop ms', sorted(times))

if __name__ == '__main__': main()
