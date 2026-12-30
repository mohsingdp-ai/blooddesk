# blooddesk

A private desktop for AI agents on Omarchy and Hyprland, written in
[Blood](https://blood-lang.org). The agent gets its own screen, cursor, keyboard and clipboard. Your
mouse and windows are never touched.

blooddesk is a rewrite of [agentdesk](https://github.com/enricofranke/omarchy-computer-use) (MIT, by
Enrico Franke). It keeps the design, tool names, roles and most settings, and replaces the parts
that took the time.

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
several actions in one call. Every action returns a picture unless the agent passes
`screenshot: false`.

From a terminal: `blooddesk start`, `blooddesk toggle`, `blooddesk takeover`, `blooddesk release`,
`blooddesk watch`, `blooddesk stop`. `blooddesk --help` lists the rest.

`skills/computer-use` teaches an agent the workflow. `manifest.json` and `omarchy/` hold a bar button.

## Why it is faster

agentdesk spends most of its time in fixed pauses and in starting helper programs. blooddesk

- stays connected to the desktop and sends input and takes pictures itself;
- draws the desktop at up to 960 Hz while the agent acts, so a picture is ready within milliseconds;
- waits until the screen has changed and come to rest, and the application is idle, not for a fixed time;
- writes PNG files with its own fast encoder.

`bench/compare/bench.py` measures both tools on the same tasks, and `bench/compare/reliable.py`
counts lost input and stale pictures on fast and slow applications.

Medians in ms of 15 rounds on native Wayland, on one laptop. All 1080 results, X11 included, were correct.

| Task | agentdesk | agentdesk, pauses off | blooddesk | blooddesk, no picture |
|---|---|---|---|---|
| Screenshot | 78 | 80 | 9 | |
| Click | 800 | 179 | 88 | 10 |
| Click a field, type symbols | 1465 | 421 | 129 | 30 |
| Click a field, type Urdu | 1248 | 419 | 472 | 8 |
| Scroll | 904 | 265 | 70 | 5 |
| Ctrl+S that shows nothing | 529 | 137 | 536 | 3 |
| Form, 6 calls | 4362 | 1198 | 1243 | 44 |
| Form, one `batch` | | | 495 | 47 |

When nothing visible changes, or only the control that was clicked, blooddesk waits `settle_ms` for a
late result. That is why some rows with a picture gain nothing over agentdesk with its pauses off,
which returned an outdated picture in every test with a slow application.

## What the reply tells the agent

| Text | Meaning |
|---|---|
| Screen changed after N ms. | The picture shows the result. |
| … in one place so far. | One area changed. More may follow. |
| Nothing visible changed. | Nothing happened within `settle_ms` (400). |
| The screen is still changing. | An animation or a page load is running. |
| The application is still busy. | Take another picture before relying on this one. |

No tool can know that an idle-looking application will change its screen later, for example when a
timer or the network answers. For that, the `wait_for_change` action waits for the next change.

## Differences from agentdesk

- The cursor does not glide and buttons are not held down. `cursor_glide_ms` and `press_ms` bring both back.
- The cursor is always in the picture; there is no `screenshot_cursor` setting.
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
python3 bench/compare/cycles.py bin/blooddesk 10 busy    # counts crashes left by starting and stopping
```
