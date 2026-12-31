# blooddesk

A private desktop for AI agents on Omarchy and Hyprland, written in
[Blood](https://blood-lang.org). The agent gets its own screen, cursor, keyboard and clipboard. Your
mouse and windows are never touched, unless you choose to let it work on
[your real screen](#on-your-real-screen).

blooddesk is a rewrite of [agentdesk](https://github.com/enricofranke/omarchy-computer-use) (MIT, by
Enrico Franke). It keeps the design, tool names, roles and most settings, and replaces the parts
that took the time.

## Install

This is an early release, tested on one Omarchy laptop (Hyprland 0.57.2). Blood itself is pre-alpha. The
package on the [releases page](https://github.com/mohsingdp-ai/blooddesk/releases) holds a ready program
for 64-bit Intel and AMD processors with AVX2:

```sh
sha256sum -c blooddesk-0.0.4-linux-x86_64.tar.gz.sha256
tar xzf blooddesk-0.0.4-linux-x86_64.tar.gz
install -Dm755 blooddesk-0.0.4/bin/blooddesk ~/.local/bin/blooddesk
blooddesk doctor
```

### If you ran 0.0.1

Version 0.0.1 changes the cursor theme and size in your GNOME settings, which GTK applications use. Later
versions do not, but they cannot know what you had before. Install the latest, then go back to the defaults, or set your
own values with `gsettings set`:

```sh
gsettings reset org.gnome.desktop.interface cursor-theme
gsettings reset org.gnome.desktop.interface cursor-size
```

### If you ran 0.0.2

Version 0.0.2 could replace the socket of your session's accessibility service while its desktop started.
Screen readers and tools then cannot read applications you open. After installing the latest,
log out and in, or restart the service:

```sh
systemctl --user restart at-spi-dbus-bus.service
```

### If you ran 0.0.3 or older

`blooddesk mcp` used 30 to 70% of a processor core once it had waited 30 seconds for a call.
Every open agent session runs its own, so they add up. A session keeps the version it started with: after
installing the latest, restart your agent sessions.

## Build

You need Hyprland 0.56 or newer, Blood 0.0.28 in `~/.blood`, and Clang 21. Blood changes between
releases, so stay on 0.0.28. `tools/clang` points Blood at Clang 21, because the system's Clang
23.1.5 miscompiles some loops. Set `BLOODDESK_CLANG_ROOT` when yours is somewhere else.

```sh
tools/build              # writes bin/blooddesk
tools/build --install    # also copies it to ~/.local/bin/blooddesk
blooddesk doctor         # checks what it needs
```

The result is one file. It needs no Python, `grim`, `wtype` or `wl-clipboard`.

## Use it

Over MCP, for example in Claude Code:

```sh
claude mcp add blooddesk -- ~/.local/bin/blooddesk mcp
```

The tools are `computer`, `open`, `windows` and `desktop`, as in agentdesk, plus `batch`, which runs
several actions in one call.

An agent spends most of its time between calls, so version 2 is about needing fewer of them:

- `read` lists the controls of a window as text, with number, role, name, content and position.
- `target` names a control instead of a position: `"target": "Save"`, or `"#12"` from `read`.
- `fill` replaces the text of a field.
- `wait_for` returns when a text shows, for results that come later.
- `reply` chooses what comes back: `picture` (default), `changes` for only the part that changed,
  `text` for the controls that changed, or `none`.

`read` works where applications describe their controls to screen readers: GTK 3, GTK 4 and Chromium
are tested. Terminals, games and drawings need pictures and positions.

From a terminal: `blooddesk start`, `blooddesk toggle`, `blooddesk takeover`, `blooddesk release`,
`blooddesk watch`, `blooddesk stop`. `blooddesk --help` lists the rest.

`skills/computer-use` teaches an agent the workflow. `manifest.json` and `omarchy/` hold a bar button.

## On your real screen

```sh
claude mcp add blooddesk-real -- ~/.local/bin/blooddesk mcp --real
```

With `--real`, or the setting `screen` at `real`, the agent uses your screen as you do: the apps and
windows you have open, your logged-in accounts, your cursor. Nothing has to start first.

- **You come first.** While you type or move the mouse the agent waits until you pause for 0.6 s. When you
  touch anything in the middle of a batch, the remaining steps are not done.
- **Escape stops it**, while it works and up to 10 seconds after. It stays stopped until you tell the agent
  to go on, or run `blooddesk release`.
- Your clipboard is put back half a second after the agent pasted something, as plain text or as an image. Short
  English text is typed as keys and does not touch it.
- It does nothing while your screen is locked or off.

To notice your hands, blooddesk reads `/dev/input`, which needs your user in the group `input`. It looks only
at when a key, button or finger moved, and whether the key was Escape. Without that group it cannot
give way and Escape does not stop it; `blooddesk doctor` tells.

Everything the agent can do there, it does as you. Give it a role with fewer permissions when that is too
much. Rotated screens are not supported, and restoring the clipboard needs `wl-copy`.

Chromium applications describe their controls only when started with `--force-renderer-accessibility`, or while a
screen reader is on. Without that, `read` and names find little in them; pictures and coordinates work.

## Why it is faster

agentdesk spends most of its time in fixed pauses and in starting helper programs. blooddesk

- stays connected to the desktop and sends input and takes pictures itself;
- draws the desktop at up to 960 Hz while the agent acts, so a picture is ready within milliseconds;
- waits until the screen has changed and come to rest, and the application is idle, not for a fixed time;
- writes PNG files with its own fast encoder.

`bench/compare/bench.py` measures both tools on the same tasks, and `bench/compare/reliable.py`
counts lost input and stale pictures on fast and slow applications.

### Version 0.0.2 against 0.0.1

Medians in ms on one laptop, both versions running at once and taking turns: 8 rounds on Wayland, 6 on
X11. Every input arrived.

| Task | 0.0.1 | 0.0.2 |
|---|---|---|
| Screenshot | 9 | 10 |
| Click | 26 | 28 |
| Click a field, type symbols | 75 | 49 |
| Click a field, type Urdu | 94 | 55 |
| Scroll | 28 | 34 |
| Ctrl+S that shows nothing | 45 | 33 |
| Form, 6 calls | 208 | 160 |
| Form, one `batch` | 127 | 50 |
| Form, 6 calls, no picture | 16 | 25 |
| X11: click | 57 | 58 |
| X11: form, 6 calls | 401 | 405 |
| X11: form, one `batch` | 134 | 134 |

Screenshots, clicks and scrolling did not get faster, and neither did X11 applications or terminals
(foot and Alacritty: 60 files typed per version, none wrong). The form without pictures got slower.

On windows that react late, neither version lost an input: 320 runs of 0.0.1 and 520 of 0.0.2. About a
quarter of the pictures came too early in both, nearly all from the window that sits idle for 250 ms before
it reacts. The text warned each time, and `wait_for` avoids it.

The larger gain is in what a whole task costs the agent. `bench/compare/whole.py`, 10 runs each, no wrong results:

| Task | 0.0.1 | 0.0.2 |
|---|---|---|
| Fill in a window | 2 calls, 135 ms, 2 pictures | 2 calls, 118 ms, no picture, 1,008 letters |
| Fill in a web page that answers after 0.4 s | 3 calls, 513 ms, 3 pictures | 2 calls, 527 ms, no picture, 1,366 letters |

### 0.0.1 against other tools

Medians in ms of 15 rounds on native Wayland. The agentdesk columns come from an earlier run of the same
tasks. Timings shift with the load of the laptop, so compare columns only within one table.

| Task | agentdesk | agentdesk, pauses off | blooddesk 0.0.1 | blooddesk, no picture |
|---|---|---|---|---|
| Screenshot | 78 | 80 | 8 | |
| Click | 800 | 179 | 47 | 11 |
| Click a field, type symbols | 1465 | 421 | 85 | 28 |
| Click a field, type Urdu | 1248 | 419 | 82 | 7 |
| Scroll | 904 | 265 | 44 | 4 |
| Ctrl+S that shows nothing | 529 | 137 | 61 | 3 |
| Form, 6 calls | 4362 | 1198 | 267 | 64 |
| Form, one `batch` | | | 98 to 228 | 53 |

`bench/compare/cua.py` compares with cua-driver 0.89.0 in one desktop. cua's default tools act on
named controls and return a picture; its desktop scope acts at positions and returns none.

| Task | cua default | blooddesk, `batch` where it helps | cua desktop scope | blooddesk, no picture |
|---|---|---|---|---|
| Screenshot | 42 | 8 | 16 | |
| Click | 131 | 47 | 79 | 11 |
| Click a field, type symbols | 109 | 48 to 89 | 275 | 28 |
| Click a field, type Urdu | 103 | 32 to 62 | 212 | 7 |
| Scroll | refused | 44 | 120 | 4 |
| Ctrl+S | refused | 61 | 33 | 3 |
| Form | 315 | 98 to 228 | 454 | 53 |
| Ten clicks | 965 | 114 | 783 | 89 |

Ranges are medians of separate runs: single results of these tasks fall into a fast and a slow group,
for a reason not yet found.

When nothing visible changes, or only the control that was clicked, blooddesk waits `settle_ms` for a
late result: at least 50 ms for X11 applications and 100 ms for browsers. An application that is idle
for longer before it reacts gives an early picture. Raise `settle_ms` to wait longer.

## What the reply tells the agent

| Text | Meaning |
|---|---|
| Screen changed after N ms. | The picture shows the result. |
| … in a small part so far. | Only something small changed. More may follow. |
| Nothing visible changed. | Nothing happened within `settle_ms` (18), or 50 to 100 ms for X11 applications and browsers. |
| The screen is still changing. | An animation or a page load is running. |
| The application is still busy. | Take another picture before relying on this one. |

No tool can know that an idle-looking application will change its screen later, for example when a
timer or the network answers. For that, the `wait_for_change` action waits for the next change.

## Differences from agentdesk

- The cursor does not glide and buttons are not held down. `cursor_glide_ms` and `press_ms` bring both back.
- The cursor is in the agent's pictures unless `screenshot_cursor` is false. The live preview always shows it, and marks clicks with a ring (`click_ring`).
- Settings live in `~/.config/blooddesk/config.json`, or in `BLOODDESK_<KEY>` variables. The two
  tools share nothing and can run side by side.

## Limits

- Text goes in by pasting. An application that refuses to paste gets plain ASCII key by key; other
  characters then fail with a message.
- Some X11 applications look for pasted text only every 50 ms, so typing there takes at least that long.
- In X11 applications, text that does not show, such as a password, takes 80 ms per line.
- Pictures need the wlroots screen copy protocol, so only Hyprland is supported.

## Tests

```sh
BLOOD_CC=$PWD/tools/clang blood test
python3 bench/compare/bench.py bin/blooddesk wayland 15 out.jsonl && python3 bench/compare/sum.py out.jsonl
python3 bench/compare/web.py bin/blooddesk 5             # counts unfinished pictures of Chromium
python3 bench/compare/term.py 10 bin/blooddesk           # types files into foot and Alacritty
python3 bench/compare/whole.py OLD NEW 5                 # calls, pictures and time of whole tasks
python3 bench/compare/real.py bin/blooddesk 10            # real-screen mode, on a hidden stand-in for your desktop
python3 bench/compare/cycles.py bin/blooddesk 10 busy    # counts crashes left by starting and stopping
```
