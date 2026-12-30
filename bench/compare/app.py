#!/usr/bin/env python3
"""Throwaway GTK3 test window. Logs what really reached the app. argv: title, logfile"""
import sys, json, time, os
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, Gdk, GLib
title, log = sys.argv[1], sys.argv[2]
f = open(log,'a',buffering=1)
def ev(kind, **k): f.write(json.dumps(dict(t=time.monotonic(), e=kind, **k), ensure_ascii=False)+'\n')
w = Gtk.Window(title=title); w.set_default_size(700,560)
g = Gtk.Box(orientation=1, spacing=8, margin=12); w.add(g)
def named(x,n): x.get_accessible().set_name(n); return x
name = named(Gtk.Entry(placeholder_text='Name'),'Name field'); g.pack_start(name,0,0,0)
name.connect('changed', lambda e: ev('name', v=e.get_text()))
mail = named(Gtk.Entry(placeholder_text='Email'),'Email field'); g.pack_start(mail,0,0,0)
mail.connect('changed', lambda e: ev('mail', v=e.get_text()))
row = Gtk.Box(spacing=8); g.pack_start(row,0,0,0)
n=[0]; lab=Gtk.Label(label='Count: 0')
add=Gtk.Button(label='Add one'); row.pack_start(add,0,0,0); row.pack_start(lab,0,0,0)
def clicked(b): n[0]+=1; lab.set_text(f'Count: {n[0]}'); ev('click', n=n[0])
add.connect('clicked',clicked)
agree=Gtk.CheckButton(label='I agree'); row.pack_start(agree,0,0,0)
agree.connect('toggled', lambda b: ev('agree', v=b.get_active()))
sub=Gtk.Button(label='Submit form'); row.pack_start(sub,0,0,0)
res=Gtk.Label(label='Not sent'); row.pack_start(res,0,0,0)
def submit(b):
    r=f'Thanks {name.get_text()} | {mail.get_text()} | {agree.get_active()}'; res.set_text(r); ev('submit', v=r)
sub.connect('clicked',submit)
sw=Gtk.ScrolledWindow(); g.pack_start(sw,1,1,0)
lb=Gtk.ListBox(); sw.add(lb)
for i in range(120): lb.add(Gtk.Label(label=f'Row {i}', xalign=0, margin=4))
sw.get_vadjustment().connect('value-changed', lambda a: ev('scroll', v=a.get_value()))
def key(wd,e):
    c=bool(e.state & Gdk.ModifierType.CONTROL_MASK)
    if c and Gdk.keyval_name(e.keyval) in ('s','S'): ev('save'); return True
    if Gdk.keyval_name(e.keyval)=='F6':  # reset between rounds
        reset(); return True
def reset():
    name.set_text(''); mail.set_text(''); agree.set_active(False); res.set_text('Not sent'); sw.get_vadjustment().set_value(0); ev('reset')
    return False
w.connect('key-press-event',key)
w.connect('notify::is-active', lambda *a: ev('active', v=w.is_active()))
w.connect('destroy', Gtk.main_quit)
import signal
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: (reset(), True)[1])
w.show_all()
def geo():
    d={}
    for k,x in dict(name=name,mail=mail,add=add,agree=agree,sub=sub,list=sw).items():
        a=x.get_allocation(); p=x.translate_coordinates(w,0,0); d[k]=[p[0]+a.width//2,p[1]+a.height//2,a.width,a.height]
    ev('geo', pid=os.getpid(), backend=type(Gdk.Display.get_default()).__name__, d=d); return False
GLib.timeout_add(700,geo)
Gtk.main()
