"""Arrow-key table of AI news for the terminal (stdlib only).

Reads a JSON list of items with date (YYYY-MM-DD), vendor, headline, summary,
link and kind (feature, performance, pricing or other). One row per item,
newest first; features are magenta, performance items cyan and pricing
green. Opening a row shows its summary and its link.
Up/down (or k/j) move, right or Enter opens and closes, left closes, o
opens the link in the browser, q or Esc quits. An item is added to
seen.json, next to the input file, when it is opened, and items already in
seen.json are shown struck through, so they can still be read again.

Usage: viewer.py FILE       shows the table in this terminal.
       viewer.py --close FILE shows it and, in an Orca terminal, closes that
                              tab when the viewer quits.
       viewer.py --open FILE  shows it in a new Orca terminal, iTerm tab or
                              Terminal window (the first one available),
                              since the keys need a real tty.
"""

import datetime
import json
import os
import select
import shlex
import shutil
import subprocess
import sys
import termios
import textwrap
import tty
from typing import TypedDict


class Seen(TypedDict):
    date: str
    vendor: str
    headline: str
    link: str


class Item(Seen):
    summary: str
    kind: str


Key = tuple[str, str, str]  # date, vendor, headline
Line = tuple[str, int, str]  # kind, item number, text

NEAR_WHITE = "\x1b[38;5;252m"
WHITE = "\x1b[38;5;255m"
GRAY = "\x1b[38;5;245m"
COLORS = {
    # kind: (normal, selected)
    "feature": ("\x1b[38;5;170m", "\x1b[38;5;213m"),
    "performance": ("\x1b[38;5;44m", "\x1b[38;5;51m"),
    "pricing": ("\x1b[38;5;71m", "\x1b[38;5;83m"),
}
BOLD = "\x1b[1m"
STRIKE = "\x1b[9m"
RESET = "\x1b[0m"
ALT_ON, ALT_OFF = "\x1b[?1049h", "\x1b[?1049l"
HIDE, SHOW = "\x1b[?25l", "\x1b[?25h"
FOOTER = "↑↓ move · →/Enter open · ← close · o link · q quit"
LEGEND = (
    (" · ", None),
    ("feature", "feature"),
    (" · ", None),
    ("performance", "performance"),
    (" · ", None),
    ("pricing", "pricing"),
)
HEADS = ("Date", "Vendor", "Headline")
DAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
ARROWS = {b"[A": "up", b"[B": "down", b"[C": "right", b"[D": "left"}


def read_key(fd: int) -> str:
    b = os.read(fd, 1)
    if b == b"\x1b":
        if not select.select([fd], [], [], 0.05)[0]:
            return "quit"
        return ARROWS.get(os.read(fd, 2), "")
    if b in (b"\r", b"\n", b" "):
        return "toggle"
    if b in (b"q", b"Q"):
        return "quit"
    return {b"k": "up", b"j": "down", b"o": "open"}.get(b, "")


def day(text: str) -> str:
    """'2026-11-23' as 'Lun 23/11'."""
    try:
        when = datetime.datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return text
    return "%s %s" % (DAYS[when.weekday()], when.strftime("%d/%m"))


def hyperlink(link: str) -> str:
    """Clickable text (OSC 8) that opens the link in the browser."""
    return "\x1b]8;;%s\x1b\\%s\x1b]8;;\x1b\\" % (link, link) if link else ""


def clip(text: str, width: int) -> str:
    return text if len(text) <= width else text[: max(width - 1, 0)] + "…"


def build(
    items: list[Item], opened: set[int], width: int
) -> tuple[list[str], list[Line], list[tuple[int, int]]]:
    """Return the table header, the body lines and each item's line span."""
    date_w = max(len(HEADS[0]), len("Lun 01/01"))
    vendor_w = max([len(HEADS[1])] + [len(i["vendor"]) for i in items])
    cell = max(width - 2 - date_w - 3 - vendor_w - 3, 20)
    head = [
        "  %s │ %s │ %s" % (HEADS[0].ljust(date_w), HEADS[1].ljust(vendor_w), HEADS[2]),
        "  "
        + "─" * (date_w + 1)
        + "┼"
        + "─" * (vendor_w + 2)
        + "┼"
        + "─" * max(width - date_w - vendor_w - 9, 1),
    ]
    lines: list[Line] = []
    spans: list[tuple[int, int]] = []
    for n, item in enumerate(items):
        start = len(lines)
        parts = textwrap.wrap(item["headline"], cell) or [""]
        for i, part in enumerate(parts):
            left = (
                (day(item["date"]).ljust(date_w), item["vendor"].ljust(vendor_w))
                if i == 0
                else (" " * date_w, " " * vendor_w)
            )
            kind = "row" if i == 0 else "cont"
            lines.append((kind, n, "%s │ %s │ %s" % (left + (part,))))
        if n in opened:
            lines.append(("body", n, ""))
            for para in item["summary"].split("\n"):
                for part in textwrap.wrap(para, max(width - 8, 20)) or [""]:
                    lines.append(("text", n, "    " + part))
            lines.append(("body", n, ""))
            lines.append(("meta", n, "    " + hyperlink(item["link"])))
            lines.append(("body", n, ""))
        spans.append((start, len(lines)))
    return head, lines, spans


def style(line: Line, selected: int, items: list[Item], seen: set[Key]) -> str:
    kind, n, text = line
    if kind in ("row", "cont"):
        mark = "> " if kind == "row" and n == selected else "  "
        normal, bright = COLORS.get(items[n].get("kind"), (NEAR_WHITE, WHITE))
        base = BOLD + bright if n == selected else normal
        if item_key(items[n]) in seen:
            base = BOLD + bright if n == selected else GRAY
            return base + mark + STRIKE + text + RESET
        return base + mark + text + RESET
    if kind == "meta":
        return GRAY + text + RESET
    return NEAR_WHITE + text + RESET


def footer(width: int) -> str:
    """The key help in gray, then the color legend if it fits."""
    text = GRAY + clip(FOOTER, width)
    used = len(FOOTER)
    for part, kind in LEGEND:
        if used + len(part) > width:
            break
        color = COLORS[kind][1] if kind else GRAY
        text += color + part
        used += len(part)
    return text + RESET


def run(items: list[Item], seen_path: str, seen: set[Key]) -> None:
    if not items:
        print("No new AI news in the period.")
        return
    fd = os.open("/dev/tty", os.O_RDWR)
    saved = termios.tcgetattr(fd)
    opened: set[int] = set()
    sel, off = 0, 0
    try:
        tty.setcbreak(fd)
        os.write(fd, (ALT_ON + HIDE).encode())
        while True:
            width, height = os.get_terminal_size(fd)
            head, lines, spans = build(items, opened, width)
            room = max(height - len(head) - 1, 1)
            start, end = spans[sel]
            if start < off:
                off = start
            if end > off + room:
                off = max(start, end - room)
            top = [GRAY + clip(h, width) + RESET for h in head]
            shown = [style(x, sel, items, seen) for x in lines[off : off + room]]
            frame = "\x1b[H\x1b[2J" + "\r\n".join(top + shown)
            frame += "\x1b[%d;1H%s" % (height, footer(width))
            os.write(fd, frame.encode())
            key = read_key(fd)
            if key == "quit":
                break
            if key == "up":
                sel = max(sel - 1, 0)
            elif key == "down":
                sel = min(sel + 1, len(items) - 1)
            elif key == "open" and items[sel].get("link"):
                subprocess.run(
                    ["open", items[sel]["link"]],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            elif key == "toggle":
                opened ^= {sel}
            elif key == "right":
                opened.add(sel)
            elif key == "left":
                opened.discard(sel)
            if key in ("toggle", "right") and sel in opened:
                remember(items[sel], seen_path)
                seen.add(item_key(items[sel]))
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        os.write(fd, (SHOW + ALT_OFF).encode())
        os.close(fd)


def close_orca_tab() -> None:
    """Close the Orca tab this viewer runs in, if it runs in one."""
    handle = os.environ.get("ORCA_TERMINAL_HANDLE")
    orca = shutil.which("orca")
    if handle and orca:
        subprocess.Popen(
            [orca, "terminal", "close", "--terminal", handle, "--tab"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


def open_orca(cmd: str) -> bool:
    """Run the command in a new terminal of the active Orca workspace.
    Returns False when Orca is not there, so another terminal is tried."""
    orca = shutil.which("orca")
    if not orca:
        return False
    done = subprocess.run(
        [
            orca,
            "terminal",
            "create",
            "--worktree",
            "active",
            "--title",
            "AI changelogs",
            "--command",
            cmd,
            "--focus",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return done.returncode == 0


def open_window(path: str) -> None:
    """Run this viewer in a new terminal tab (the keys need a real tty)."""
    me, file = os.path.abspath(__file__), os.path.abspath(path)
    close = [sys.executable, me, "--close", file]
    if open_orca(" ".join(shlex.quote(x) for x in close)):
        return
    cmd = " ".join(shlex.quote(x) for x in [sys.executable, me, file])
    cmd = cmd.replace("\\", "\\\\").replace('"', '\\"')
    iterm = os.path.isdir("/Applications/iTerm.app")
    script = (
        'tell application "iTerm"\nactivate\n'
        "if (count of windows) = 0 then\n"
        'create window with default profile command "%s"\n'
        "else\n"
        "tell current window to create tab with default profile"
        ' command "%s"\n'
        "end if\nend tell"
        if iterm
        else 'tell application "Terminal"\nactivate\ndo script "%s"\nend tell'
    )
    script = script % ((cmd,) * script.count("%s"))
    subprocess.run(["osascript", "-e", script], check=True)


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["--open"] and len(args) == 2:
        open_window(args[1])
        return
    close = args[:1] == ["--close"]
    if close:
        args = args[1:]
    if len(args) != 1:
        sys.exit(__doc__)
    with open(args[0]) as f:
        items: list[Item] = json.load(f)
    seen_path = os.path.join(os.path.dirname(args[0]), "seen.json")
    seen = {item_key(s) for s in load_seen(seen_path)}
    items.sort(key=lambda i: i["date"], reverse=True)
    run(items, seen_path, seen)
    if close:
        close_orca_tab()


def item_key(item: Seen) -> Key:
    return (item["date"], item["vendor"], item["headline"])


def load_seen(path: str) -> list[Seen]:
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def remember(item: Item, path: str) -> None:
    """Add an opened item to the seen list, once."""
    seen = load_seen(path)
    if item_key(item) in {item_key(s) for s in seen}:
        return
    seen.append(
        {
            "date": item["date"],
            "vendor": item["vendor"],
            "headline": item["headline"],
            "link": item["link"],
        }
    )
    with open(path, "w") as f:
        json.dump(seen, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
