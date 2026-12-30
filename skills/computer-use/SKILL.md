---
name: computer-use
description: Operate graphical apps and websites on this Linux (Hyprland/Omarchy) machine through your own private desktop with the blooddesk MCP tools (computer, batch, open, windows, desktop). Use when a task needs a GUI or a real browser and no API or CLI does the job.
---

# Computer use with blooddesk

You have a desktop of your own, with its own cursor, keyboard and clipboard. The user keeps working on theirs.

## Loop

1. `computer` with `screenshot`. Coordinates are pixels in the latest picture.
2. Act. When you already know the next steps (click a field, type, Tab, type, Return), send them in one `batch`.
3. Read the text that comes back, then the picture:
   - "Screen changed": the picture shows the reaction.
   - "in a small part so far": something small reacted; more may follow. Look again if you expect more.
   - "Nothing visible changed": find out why; do not repeat the same click.
   - "still changing" or "still busy": look again before you rely on it.
4. When the result you expect comes later, such as a page that loads or a search that runs, use `wait_for_change`. It returns as soon as the screen differs from your last picture.

Set `screenshot` to false for steps you do not need to see. Click into a field before `type`; `ctrl+a` first replaces its text. Use `zoom` for small text.

## Boundaries

- Never enter passwords, payment details or other secrets, and never solve CAPTCHAs. Call `desktop` with `handover` and a short message, and `reclaim` only after the user says they are done.
- Your role decides what is offered. If a task needs more, tell the user; never work around a refusal.
- Confirm with the user before anything irreversible: sending, buying, deleting, publishing.
- The desktop separates input and display, not files: its apps run as the user.
