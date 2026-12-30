"""Throwaway GTK3 window that reacts late. Its box shows how many events were handled, as a colour.

  slow.py MODE LOG
  fast   reacts at once
  block  works 300 ms in the main loop before it reacts
  timer  is idle for 250 ms, then reacts, like an app that waits for a server
  child  a helper process works 250 ms, then the window reacts
"""
import json, os, subprocess, sys, threading, time
import gi
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

mode, log = sys.argv[1], open(sys.argv[2], 'a', buffering=1)
COLOURS = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (0, 1, 1), (1, 0, 1), (0, 0, 0)]
shown = [0]

def note(**k): log.write(json.dumps(k, ensure_ascii=False) + '\n')

def react(kind, value):
    def finish():
        shown[0] += 1
        box.queue_draw()
        note(e=kind, v=value, n=shown[0])
        return False
    if mode == 'fast': finish()
    elif mode == 'block': time.sleep(.3); finish()
    elif mode == 'timer': GLib.timeout_add(250, finish)
    else:
        def work():
            subprocess.run([sys.executable, '-c', 'import time\ne=time.time()+.25\nwhile time.time()<e: pass'])
            GLib.idle_add(finish)
        threading.Thread(target=work, daemon=True).start()

def draw(w, c):
    c.set_source_rgb(*COLOURS[shown[0] % 7]); c.paint()

win = Gtk.Window(title='SlowBench'); win.set_default_size(600, 400)
col = Gtk.Box(orientation=1, spacing=10, margin=12); win.add(col)
first, second = Gtk.Entry(), Gtk.Entry(); col.pack_start(first, 0, 0, 0); col.pack_start(second, 0, 0, 0)
first.connect('changed', lambda e: react('first', e.get_text()))
second.connect('changed', lambda e: react('second', e.get_text()))
button = Gtk.Button(label='Press'); col.pack_start(button, 0, 0, 0)
button.connect('clicked', lambda b: react('click', None))
box = Gtk.DrawingArea(); col.pack_start(box, 1, 1, 0); box.connect('draw', draw)
def key(w, e):
    if Gdk.keyval_name(e.keyval) == 'F5': react('key', None); return True
win.connect('key-press-event', key)
win.connect('destroy', Gtk.main_quit)
win.show_all()

def geometry():
    d = {}
    for n, w in dict(first=first, second=second, button=button, box=box).items():
        a = w.get_allocation(); x, y = w.translate_coordinates(win, 0, 0)
        d[n] = [x + a.width // 2, y + a.height // 2]
    note(e='geo', pid=os.getpid(), d=d)
    return False
GLib.timeout_add(700, geometry)
Gtk.main()
