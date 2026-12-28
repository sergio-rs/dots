#!/usr/bin/env python3
"""Try to break the bar's cards: the shell on FixtureBreak's cases (modules/common/FixtureBreak.qml), drawn in the
demo's sandbox (demo/sandbox.sh: a nested Hyprland of its own, headless, with no network and none of this machine's
files), and driven there by the sandbox's own pointer and keys (demo/pointer.py). Not a test: it makes pictures and
clips for a person to read.

    python3 tests/break_cards.py session [--size laptop]   # a sandbox that stays up, taking lines from `do`
    python3 tests/break_cards.py do 'sample long' 'call demo card github' 'shot github-long'
    python3 tests/break_cards.py pinned                    # a pinned card's rows open their cards (needs a session)
    python3 tests/break_cards.py double                    # a double click opens a card as one click does (the same)
    python3 tests/break_cards.py do quit

A line is bash in the sandbox's shell, with demo/sandbox.sh's `shot`, `call`, `back`, `hits`, `record` and `stop`, and:
    ptr STEPS        the pointer's and keys' steps (demo/pointer.py), waited for
    sample NAME      the fixture's sample, on every service
What it writes is in ~/.cache/dots-break/run/out. It has a folder and a lock of its own, so `bin/dots demo` can run
beside it, and DOTS_BREAK_WORK names another folder (its lock beside it) for a second session beside the first.
"""
import argparse
import fcntl
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from cli import demo, demo_capture  # noqa: E402

WORK = Path(os.environ.get("DOTS_BREAK_WORK") or "~/.cache/dots-break").expanduser()
OUT = WORK / "run/out"
FIFO = WORK / "run/session.in"

SESSION = r'''
ptr() {
    local before
    before=$(wc -l < "$out/pointer.log")
    echo "$*" > "$pointer_in"
    for _ in $(seq 1000); do
        [ "$(wc -l < "$out/pointer.log")" -gt "$before" ] && return 0
        sleep 0.01
    done
    log "the pointer didn't answer: $*"
}
sample() { call demo sample "$1"; }
mkfifo "$XDG_RUNTIME_DIR/session.in"
: > "$out/session.done"
log "session ready"
while :; do
    read -r line < "$XDG_RUNTIME_DIR/session.in" || continue
    [ "$line" = quit ] && break
    eval "$line" >> "$out/session.log" 2>&1 || log "failed: $line"
    echo "$line" >> "$out/session.done"
done
'''


def session(args):
    demo.WORK = WORK
    prepare = demo.prepare

    def with_pointer(*given):  # The pointer drawn, so a clip shows where a click landed
        made = prepare(*given)
        lua = WORK / "home/.config/hypr/demo.lua"
        lua.write_text(lua.read_text().replace("cursor = { invisible = true }", "cursor = { invisible = false }"))
        return made
    demo.prepare = with_pointer
    WORK.parent.mkdir(parents=True, exist_ok=True)
    lock = open(WORK.with_name(WORK.name + ".lock"), "w")  # Its own, not the demo's: one session at a time
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    try:
        turn = demo.turn()  # The session's alone: what drives it (do, render, pinned, double) would wait for it
    except demo.Refusal as why:
        raise SystemExit(str(why))
    width, height = demo.size(args.size)
    now = demo.demo_time(demo.TIME) if demo.faketime() else None
    demo.sandbox(width, height, 1.0, 4, SESSION, now, timeout=args.minutes * 60, venv=demo_capture.venv())
    turn.close()
    lock.close()


def do(args):
    for line in args.lines:
        before = len(OUT.joinpath("session.done").read_text().splitlines()) if line != "quit" else 0
        with open(FIFO, "w") as fifo:
            fifo.write(line.replace("\n", " ") + "\n")
        while line != "quit" and len(OUT.joinpath("session.done").read_text().splitlines()) <= before:
            time.sleep(0.02)


CARDS = ("music", "watching", "reading", "photos", "home", "homeserver", "updates", "github", "resources",
         "capture", "bitwarden", "today", "weather", "tasks", "clock", "battery", "actions")
RENDERS = Path.home() / "Pictures/agent-renders/break-the-bar-cards"


def send(*lines):
    do(argparse.Namespace(lines=list(lines)))


def render(args):
    """Each card on each sample, pinned as a click on its pill pins it: the card's picture, and what it says and
    where (DemoProbe's texts), in RENDERS/SIZE/raw."""
    raw = RENDERS / args.tag / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for sample in args.samples.split(","):
        send("back", f"sample {sample}", "sleep 1")
        for card in args.cards.split(","):
            name = f"{card}-{sample}"
            send(f'qs -c ii ipc call demo card {card} > "$out/{name}.card"', "sleep 1.2", f"shot {name}",
                 f"hits {name} popupBackground", f'qs -c ii ipc call demo texts quickshell:popupSwitch > "$out/{name}.texts.json"',
                 "qs -c ii ipc call demo closeAll", "sleep 0.4")
            opened = (OUT / f"{name}.card").read_text().strip()
            if not opened.startswith("opened"):
                print(f"{name}: {opened}")
                continue
            hits = json.loads((OUT / f"{name}.hits.json").read_text())
            place = demo_capture.layer_places(OUT / f"{name}.layers.json").get("quickshell:popupSwitch")
            if not hits or not place:
                print(f"{name}: no card on screen")
                continue
            x, y, w, h = hits[0]["rect"]
            x, y = x + place[0], y + place[1]
            margin = 16
            subprocess.run(["magick", str(OUT / f"{name}.png"), "-crop",
                            f"{w + 2 * margin}x{h + 2 * margin}+{max(0, x - margin)}+{max(0, y - margin)}", "+repage",
                            str(raw / f"{name}.png")], check=True)
            texts = json.loads((OUT / f"{name}.texts.json").read_text())
            (raw / f"{name}.json").write_text(json.dumps({"card": [x, y, w, h], "window": place, "texts": texts}))
            (OUT / f"{name}.png").unlink()
            print(f"{name}: {w}x{h} at {x},{y}", flush=True)


ODD = ("undefined", "null", "NaN", "Invalid Date", "Infinity", "[object")


def visible(box, clip):
    """The part of a box its clip lets through, or the box."""
    if not clip:
        return box
    x, y = max(box[0], clip[0]), max(box[1], clip[1])
    return [x, y, min(box[0] + box[2], clip[0] + clip[2]) - x, min(box[1] + box[3], clip[1] + clip[3]) - y]


def flags(render):
    """What a render's texts say is wrong with it: a text drawn past its card or past its own box (over its
    neighbour), two texts on each other, a word no person should read, markup from the data drawn as markup."""
    cx, cy, cw, ch = render["card"]
    wx, wy = render["window"][:2]
    found, drawn = [], []
    for text in render["texts"]:
        x, y, w, h = text["rect"]
        said = text["text"].replace("\n", "⏎")[:50]
        pw, ph = text["painted"]
        box = visible([x + wx, y + wy, max(w, pw), max(h, ph)], [text["clip"][0] + wx, text["clip"][1] + wy, *text["clip"][2:]] if text["clip"] else None)
        if box[2] <= 0 or box[3] <= 0:
            continue
        if box[0] < cx - 1 or box[1] < cy - 1 or box[0] + box[2] > cx + cw + 1 or box[1] + box[3] > cy + ch + 1:
            found.append(f"leaves the card: {said!r}")
        elif pw > w + 4 or ph > h + 4:
            found.append(f"drawn {pw}x{ph} in a box of {w}x{h}: {said!r}")
        if any(word in text["text"] for word in ODD):
            found.append(f"says {said!r}")
        if not text["plain"] and "<" in text["text"] and ">" in text["text"]:
            found.append(f"markup drawn as markup: {said!r}")
        for other, other_said in drawn:
            w2 = min(box[0] + box[2], other[0] + other[2]) - max(box[0], other[0])
            h2 = min(box[1] + box[3], other[1] + other[3]) - max(box[1], other[1])
            if w2 > 4 and h2 > 4:
                found.append(f"on each other: {said!r} and {other_said!r}")
        drawn.append((box, said))
    return found


def check(args):
    """Each render's flags, and its card's size against the demo's."""
    raw = RENDERS / args.tag / "raw"
    screen = demo.SIZES[args.tag]
    for path in sorted(raw.glob("*.json")):
        card, _, sample = path.stem.partition("-")
        if args.samples and sample not in args.samples.split(","):
            continue
        render = json.loads(path.read_text())
        found = flags(render)
        x, y, w, h = render["card"]
        if x < 0 or y < 0 or x + w > screen[0] or y + h > screen[1]:
            found.append(f"the card leaves the screen: {w}x{h} at {x},{y}")
        normal = raw / f"{card}-demo.json"
        size = f"{w}x{h}"
        if normal.is_file() and sample != "demo":
            nw, nh = json.loads(normal.read_text())["card"][2:]
            if (nw, nh) != (w, h):
                size += f" (demo {nw}x{nh})"
        print(f"{path.stem}: {size}" + "".join(f"\n    {flag}" for flag in dict.fromkeys(found)))


def sheet(args):
    """A card on every sample side by side, each under its sample's name, in RENDERS/SIZE/CARD-NAME.png."""
    raw = RENDERS / args.tag / "raw"
    for card in args.cards.split(","):
        shots = [raw / f"{card}-{sample}.png" for sample in args.samples.split(",") if (raw / f"{card}-{sample}.png").is_file()]
        if not shots:
            continue
        command = ["magick", "montage"]
        for shot in shots:
            command += ["-label", shot.stem.partition("-")[2], str(shot)]
        subprocess.run([*command, "-tile", f"{len(shots)}x1", "-geometry", "+6+6", "-background", "#101010", "-fill", "#e0e0e0",
                        "-font", "/usr/share/fonts/TTF/DejaVuSans.ttf", "-pointsize", "20", "-gravity", "north", str(RENDERS / args.tag / f"{card}-{args.name}.png")], check=True)


# A pill, the button that pins its card, a row of that card that opens another in its place, and that one's title
PINNED = (("TodayBar", "left", "Feels like", "Weather"), ("TodayBar", "left", "See all tasks", "Tasks"),
          ("LiveIsland", "right", "Feels like", "Weather"), ("LiveIsland", "right", "See all tasks", "Tasks"))


def card_texts():
    """What the card that is up says, each text with its middle on the screen; nothing with no card up."""
    send('qs -c ii ipc call demo texts quickshell:popupSwitch > "$out/pinned.texts.json"',
         'hyprctl layers -j > "$out/pinned.layers.json"')
    place = demo_capture.layer_places(OUT / "pinned.layers.json").get("quickshell:popupSwitch")
    if not place:
        return []
    return [(text["text"], round(place[0] + text["rect"][0] + text["rect"][2] / 2), round(place[1] + text["rect"][1] + text["rect"][3] / 2))
            for text in json.loads((OUT / "pinned.texts.json").read_text())]


def press(x, y, button="left"):
    """A person's click: the pointer rests there, presses, and lets go 70 ms later."""
    send(f'ptr "{x} {y}; wait 300; down {button}; wait 70; up {button}"', "sleep 1.2")


def pinned(args):
    """A card pinned by a click on its pill, then a click on a row that opens another card in its place: that card
    is up, Escape goes back to the pinned one, and a click outside closes it. Needs a session; exits 1 if one broke.
    Only a compositor shows this (the card's focus grab is Hyprland's), so no test in tests/run.py can hold it."""
    send("back", "sample demo", "sleep 1", "hits pinned TodayBar,LiveIsland")
    bar = demo_capture.layer_places(OUT / "pinned.layers.json")["quickshell:bar"]
    pills = {hit["type"]: (round(bar[0] + hit["rect"][0] + hit["rect"][2] / 2), round(bar[1] + hit["rect"][1] + hit["rect"][3] / 2))
             for hit in json.loads((OUT / "pinned.hits.json").read_text())}
    broke = 0
    for pill, button, row, title in PINNED:
        name = f"{pill}, {row}"
        if pill not in pills:
            print(f"{name}: no such pill on the bar")
            broke += 1
            continue
        send("qs -c ii ipc call demo closeAll", 'ptr "1 540"', "sleep 0.6")
        card = []
        for _ in range(6 if pill == "LiveIsland" else 1):  # The island's page whose card has the row: a click turns it
            press(*pills[pill], button)
            card = card_texts()
            if any(row in text for text, _, _ in card):
                break
            send("qs -c ii ipc call demo closeAll", "sleep 0.6")
            press(*pills[pill])
        at = next(((x, y) for text, x, y in card if row in text), None)
        if not at:
            print(f"{name}: no such row in the pinned card")
            broke += 1
            continue
        press(*at)
        opened = card_texts()
        said = [text for text, _, _ in opened]
        if title not in said or said == [text for text, _, _ in card]:
            print(f"{name}: broke, its card didn't open")
            broke += 1
            continue
        send('ptr "key Escape"', "sleep 1.2")
        back = [text for text, _, _ in card_texts()] == [text for text, _, _ in card]
        press(400, 800)
        closed = not card_texts()
        print(f"{name}: held" + ("" if back else ", but Escape didn't go back to the pinned card")
              + ("" if closed else ", but a click outside left a card up"))
        broke += not (back and closed)
    raise SystemExit(1 if broke else 0)


# A pill, the rows that lead to the card to try (each clicked once), and what is then double clicked: a row's text,
# or None for the way back
DOUBLE = (("TodayBar", ("Feels like",), None), ("TodayBar", (), "Feels like"))


def clickable():
    """Where the card that is up takes a click, each a rect on the screen, its way back first."""
    send("hits double PopupButton,RippleButton")
    place = demo_capture.layer_places(OUT / "double.layers.json").get("quickshell:popupSwitch")
    return [(place[0] + hit["rect"][0], place[1] + hit["rect"][1], *hit["rect"][2:])
            for hit in json.loads((OUT / "double.hits.json").read_text()) if place and hit["namespace"] == "quickshell:popupSwitch"]


def double(args):
    """A double click on what opens a card in another's place does what one click does: the card that opened is up,
    and nothing in it was clicked . Each case at each time between the two presses in --gaps, the pointer
    where the card that opens takes a click too: under --interval, the system's double click time, the second click
    does nothing, and from it on it does what a click there does. A link opened is the sandbox's xdg-open called
    (calls.log). With --clips, a clip of each. Needs a session; exits 1 if one broke."""
    send("back", "sample demo", "sleep 1", "hits pinned TodayBar")
    bar = demo_capture.layer_places(OUT / "pinned.layers.json")["quickshell:bar"]
    pills = {hit["type"]: (round(bar[0] + hit["rect"][0] + hit["rect"][2] / 2), round(bar[1] + hit["rect"][1] + hit["rect"][3] / 2))
             for hit in json.loads((OUT / "pinned.hits.json").read_text())}
    broke = 0

    def reach(pill, rows, target):
        """The card to try, up, and the rect of what is double clicked in it."""
        send("qs -c ii ipc call demo closeAll", 'ptr "1 540"', "sleep 0.6")
        press(*pills[pill])
        for row in rows:
            press(*next((x, y) for text, x, y in card_texts() if row in text))
        calls = OUT / "calls.log"
        before[0] = len(calls.read_text().splitlines()) if calls.is_file() else 0
        if target is None:
            return clickable()[0]
        x, y = next((x, y) for text, x, y in card_texts() if target in text)
        return next(rect for rect in clickable() if rect[0] <= x < rect[0] + rect[2] and rect[1] <= y < rect[1] + rect[3])

    def did():
        """What the clicks since the last reach() left: the card up, by its first text, and the links opened. No text
        is no card, or one that came back as the card that took its place went (the probe keeps the last one made)."""
        calls = OUT / "calls.log"
        said = [text for text, _, _ in card_texts()]
        return (said[0] if said else "no card to read", len(calls.read_text().splitlines()) - before[0] if calls.is_file() else 0)

    before = [0]
    for pill, rows, target in DOUBLE:
        name = f"{pill}, {target or 'Back'}"
        x, y, w, h = reach(pill, rows, target)
        at = (round(x + w / 2), round(y + h / 2))
        press(*at)
        once = did()
        # Where both take a click: the row's own rect, and something of the card that opens
        under = [rect for rect in clickable() if rect[0] < x + w and x < rect[0] + rect[2] and rect[1] < y + h and y < rect[1] + rect[3]]
        if under:
            ux, uy, uw, uh = under[0]
            at = (round((max(x, ux) + min(x + w, ux + uw)) / 2), round((max(y, uy) + min(y + h, uy + uh)) / 2))
        for gap in args.gaps.split(","):
            reach(pill, rows, target)
            clip = f"{name.replace(', ', '-').replace(' ', '-').lower()}-{gap}ms"
            if args.clips:
                send(f"record {clip}")
            send(f'ptr "{at[0]} {at[1]}; wait 300; down; wait 70; up; wait {int(gap) - 70}; down; wait 70; up"', "sleep 1.5")
            if args.clips:
                send("stop")
            twice = did()
            same, wanted = twice == once, int(gap) < args.interval
            print(f"{name}, {gap} ms between the presses: the second click "
                  + (f"did nothing ({once})" if same else f"was taken ({twice} for {once})")
                  + ("" if same == wanted else ", broke: " + ("it is the rest of a double click" if wanted else "it was a click of its own")), flush=True)
            broke += same != wanted
    raise SystemExit(1 if broke else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("session")
    s.add_argument("--size", default="laptop")
    s.add_argument("--minutes", type=int, default=60)
    s.set_defaults(fn=session)
    d = sub.add_parser("do")
    d.add_argument("lines", nargs="+")
    d.set_defaults(fn=do)
    r = sub.add_parser("render")
    r.add_argument("tag", help="the session's size, the folder's name: laptop or desktop")
    r.add_argument("--samples", default="demo")
    r.add_argument("--cards", default=",".join(CARDS))
    r.set_defaults(fn=render)
    sub.add_parser("pinned").set_defaults(fn=pinned)
    d = sub.add_parser("double")
    d.add_argument("--gaps", default="120,200,300,350,450,600", help="ms from the first press to the second, each tried")
    d.add_argument("--interval", type=int, default=400, help="the double click time, in ms (Qt's is 400 unless the desktop sets one)")
    d.add_argument("--clips", action="store_true", help="a clip of each, in the session's out folder")
    d.set_defaults(fn=double)
    for name, fn in (("check", check), ("sheet", sheet)):
        c = sub.add_parser(name)
        c.add_argument("tag")
        c.add_argument("--samples", default="" if name == "check" else "demo,long,short,scripts,many,numbers,down,expired,slow,halfway")
        c.add_argument("--cards", default=",".join(CARDS))
        c.add_argument("--name", default="all", help="the sheet's name, after its card's")
        c.set_defaults(fn=fn)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
