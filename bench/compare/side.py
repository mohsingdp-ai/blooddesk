"""Runs agentdesk and blooddesk next to each other on the same task, to watch.

  side.py [--hidden] [--video OUT.mp4]

Round 1: both as they come, a picture after every action. Round 2: each at its fastest, agentdesk
with its pauses off, blooddesk without pictures. agentdesk runs in a private folder of its own.
"""
import http.server, json, os, queue, shutil, signal, subprocess, sys, tempfile, threading, time
import bench

HIDDEN, VIDEO = '--hidden' in sys.argv, sys.argv[sys.argv.index('--video') + 1] if '--video' in sys.argv else None
BINARY = str(bench.HERE.parents[1] / 'bin/blooddesk')
RUN = os.environ['XDG_RUNTIME_DIR']
W, H, BOXES, NAME, URDU = 750, 700, 24, 'Mohsin & {100%}', 'السلام علیکم، یہ ٹیسٹ ہے'
PAGE = '''<!doctype html><meta charset=utf-8><title>TOOL</title><style>*{box-sizing:border-box}body{margin:0;padding:16px 26px;font:18px sans-serif;background:#fff;color:#1e1f29}
h1{margin:0;font-size:30px}#r{color:#667;margin:4px 0 12px}input[type=text]{display:block;width:100%;height:42px;font-size:19px;margin:0 0 10px;padding:0 12px;border:2px solid #99a;border-radius:8px}
button{height:42px;padding:0 26px;font-size:18px;border:0;border-radius:8px;background:#1e1f29;color:#fff}#g{display:grid;grid-template-columns:repeat(8,1fr);gap:8px;margin-top:14px}
.t{height:48px;border-radius:8px;background:#dde;display:grid;place-items:center}.on{background:#ff7a1a;color:#fff}#time{font-size:54px;font-weight:bold;margin-top:12px;height:66px}.done{color:#0a7a3c}</style>
<h1>TOOL</h1><div id=r>&nbsp;</div><input type=text id=name placeholder=Name><input type=text id=urdu placeholder=Urdu><label><input type=checkbox id=ok style="width:22px;height:22px;vertical-align:middle"> I agree</label> &nbsp; <button id=send>Send</button> <span id=out></span><div id=g></div><div id=time></div>
<script>const $=i=>document.getElementById(i),post=d=>fetch('/log/TOOL',{method:'POST',body:JSON.stringify(d)});let n=0,t0=0,sent;
const show=()=>$('time').textContent=((performance.now()-t0)/1000).toFixed(2)+' s';
addEventListener('mousedown',()=>{if(!t0)t0=performance.now()},true);
for(let i=0;i<COUNT;i++){const d=document.createElement('div');d.className='t';d.id='t'+i;d.textContent=i+1;d.onclick=()=>{if(d.className!='t')return;d.className='t on';n++;show();if(n==COUNT){$('time').className='done';post({done:(performance.now()-t0)/1000,sent})}};$('g').append(d)}
$('send').onclick=()=>{sent=[$('name').value,$('urdu').value,$('ok').checked];$('out').textContent='sent';show()};
new EventSource('/events/TOOL').onmessage=e=>{n=0;t0=0;sent=null;$('r').textContent=e.data;for(const i of['name','urdu'])$(i).value='';$('ok').checked=false;$('out').textContent=$('time').textContent='';$('time').className='';document.querySelectorAll('.t').forEach(d=>d.className='t');document.activeElement.blur()};
onload=()=>setTimeout(()=>{const g={};for(const e of document.querySelectorAll('[id]')){const r=e.getBoundingClientRect();g[e.id]=[r.x+r.width/2,r.y+r.height/2]}post({geo:g,top:outerHeight-innerHeight,left:(outerWidth-innerWidth)/2})},700)</script>'''.replace('COUNT', str(BOXES))

class Side:
    def __init__(s, name): s.name, s.log, s.events, s.results = name, queue.Queue(), queue.Queue(), []
sides = {n: Side(n) for n in ('agentdesk', 'blooddesk')}

class Web(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'
    def do_GET(s):
        kind, _, name = s.path.strip('/').partition('/')
        s.send_response(200 if (kind in sides or kind == 'events') else 404)
        s.send_header('Content-Type', 'text/event-stream' if kind == 'events' else 'text/html; charset=utf-8'); s.end_headers()
        if kind in sides: s.wfile.write(PAGE.replace('TOOL', kind).encode())
        while kind == 'events':
            s.wfile.write(f'data: {sides[name].events.get()}\n\n'.encode()); s.wfile.flush()
    def do_POST(s):
        sides[s.path.split('/')[-1]].log.put(json.loads(s.rfile.read(int(s.headers['Content-Length'])))); s.send_response(204); s.end_headers()
    def log_message(s, *a): pass

def ok(r):
    if r.get('isError'): raise SystemExit('failed: ' + r['content'][0]['text'])
    return r

def host(lua): subprocess.run(['hyprctl', 'dispatch', lua], capture_output=True)

def connect(s, fast):
    old = s.name == 'agentdesk'; P = 'AGENTDESK' if old else 'BLOODDESK'
    env = {f'{P}_{k}': v for k, v in dict(START_HIDDEN='true', PREVIEW='false', STOP_ON_EXIT='false', IDLE_STOP_MINUTES='0', WIDTH=str(W), HEIGHT=str(H), LABEL=s.name).items()}
    if old: env['AGENTDESK_WORKSPACE'] = 'benchold'
    if old and fast: env |= dict(AGENTDESK_SETTLE_MS='0', AGENTDESK_CURSOR_GLIDE_MS='0')
    s.opt = dict(screenshot=False) if fast and not old else {}
    s.tool = bench.Tool([sys.executable, '-c', bench.PRIVATE] if old else [BINARY, 'mcp'], env)

def prepare(s, x):
    connect(s, False); ok(s.tool.call('desktop', action='start'))
    s.state = json.load(open(f"{RUN}/{'agentdesk-bench' if s.name == 'agentdesk' else 'blooddesk'}/state.json"))
    ok(s.tool.call('open', command=f'chromium --no-first-run --password-store=basic --user-data-dir={TMP}/{s.name} --window-size={W - 40},{H - 40} --app=http://127.0.0.1:{PORT}/{s.name}'))
    g = s.log.get(timeout=20)
    w = [w for w in json.loads(s.tool.call('windows', action='list')['content'][0]['text'])['windows'] if s.name in w['title']][0]
    s.at = {k: [round(w['x'] + g['left'] + v[0]), round(w['y'] + g['top'] + v[1])] for k, v in g['geo'].items()}
    if not HIDDEN:
        ok(s.tool.call('desktop', action='show'))
        pid = s.state['pid']
        c = [c for c in json.loads(subprocess.run(['hyprctl', 'clients', '-j'], capture_output=True, text=True).stdout) if c['pid'] == pid][0]
        host(f'hl.dsp.window.move({{ window = "address:{c["address"]}", x = {x}, y = {(SCREEN[1] - H) // 2 + 12} }})')

def task(s, start):
    do = lambda **a: ok(s.tool.call('computer', **a, **s.opt))
    click = lambda k: do(action='left_click', coordinate=s.at[k])
    start.wait()
    click('name'); do(action='type', text=NAME); click('urdu'); do(action='type', text=URDU); click('ok'); click('send')
    for i in range(BOXES): click(f't{i}')
    try: r = s.log.get(timeout=5)
    except queue.Empty: r = dict(done=None, sent=None)
    s.results.append((r['done'], r['sent'] == [NAME, URDU, True]))

def round_(titles):
    for s in sides.values(): s.events.put(titles[s.name])
    time.sleep(2.5)
    for s in sides.values(): ok(s.tool.call('computer', action='screenshot'))
    start = threading.Barrier(2); ts = [threading.Thread(target=task, args=(s, start)) for s in sides.values()]
    [t.start() for t in ts]; [t.join() for t in ts]
    time.sleep(3)

def record(s):
    sock = s.state['socket'] if 'socket' in s.state else s.state['display']
    out = ['-o', 'AGENT'] if s.name == 'blooddesk' else []
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'fatal', '-use_wallclock_as_timestamps', '1', '-f', 'image2pipe', '-c:v', 'ppm', '-i', '-', '-r', '20', '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', f'{TMP}/{s.name}.mp4'], stdin=-1)
    while recording:
        d = subprocess.run(['grim', *out, '-t', 'ppm', '-'], capture_output=True, env={**os.environ, 'WAYLAND_DISPLAY': sock}).stdout
        if d: ff.stdin.write(d)
    ff.stdin.close(); ff.wait()

def close(s):
    if s.name == 'agentdesk':
        # Its portal crashes when the desktop goes first, and the user gets a crash notification.
        inst = s.state['instance']
        for p in filter(str.isdigit, os.listdir('/proc')):
            try: cmd, env = open(f'/proc/{p}/cmdline').read(), open(f'/proc/{p}/environ').read()
            except OSError: continue
            if 'xdg-desktop-portal' in cmd and f'HYPRLAND_INSTANCE_SIGNATURE={inst}\0' in env: os.kill(int(p), signal.SIGTERM)
        time.sleep(1)
    s.tool.call('desktop', action='stop'); s.tool.close()

TMP = tempfile.mkdtemp(prefix='side-')
m = [m for m in json.loads(subprocess.run(['hyprctl', 'monitors', '-j'], capture_output=True, text=True).stdout) if m['focused']][0]
SCREEN = (round(m['width'] / m['scale']), round(m['height'] / m['scale']))
web = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Web); web.daemon_threads = True; PORT = web.server_port
threading.Thread(target=web.serve_forever, daemon=True).start()
gap = max(4, (SCREEN[0] - 2 * W) // 3)
started = []
try:
    for s, x in zip(sides.values(), (gap, 2 * gap + W)): started.append(s); prepare(s, x)
    recording = True; recs = [threading.Thread(target=record, args=(s,)) for s in sides.values()] if VIDEO else []
    [t.start() for t in recs]
    try:
        round_(dict(agentdesk='Round 1: normal settings, picture after every action', blooddesk='Round 1: normal settings, picture after every action'))
        for s in sides.values(): s.tool.close(); connect(s, True)
        round_(dict(agentdesk='Round 2: fastest setting (pauses off)', blooddesk='Round 2: fastest setting (no pictures)'))
    finally: recording = False; [t.join() for t in recs]
    for s in sides.values(): print(s.name, [f'{t:.2f} s, text {"right" if good else "WRONG"}' if t else 'NOT FINISHED' for t, good in s.results])
    if VIDEO: subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'{TMP}/agentdesk.mp4', '-i', f'{TMP}/blooddesk.mp4', '-filter_complex', '[0]pad=iw+10:ih:0:0:white[a];[a][1]hstack', '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', VIDEO])
    if not HIDDEN: time.sleep(10)
finally:
    for s in started: close(s)
    shutil.rmtree(TMP, ignore_errors=True)
