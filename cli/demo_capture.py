"""demo capture: the desktop demo a website plays: the shell on
the demo fixture in demo/sandbox.sh's sandbox, each state opened over its IPC and shot, where its controls are asked of
the shell itself (DemoProbe.qml), a move between two states recorded as a clip, and a manifest.json tying them up.
Stills are AVIF and clips WebM, each within the site's budget, and every still and a sample of every clip's frames
pass the leak check before anything is written."""
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

from cli.demo import SYSTEM_APPS, TIME, WALLPAPER, WORK, OcrError, demo_time, image, leaks, library_dir, machine_terms, private_terms, \
    clock_note, faketime, own_app, ready, sandbox, size as demo_size, turn
from cli.checks import ROOT
from cli.dev import Refusal, tilde

MOODS = ("day", "night")  # The site's: the room's monitor by day, the laptop at night, the same layout
NIGHT_TIME = "2026-12-10 21:30"
VENV = Path.home() / ".cache/dots-demo-venv"
DBUS_NEXT = "dbus-next==0.2.3"
RAW = WORK.with_name("dots-demo-capture-raw")  # Each mood's run, kept for a look until the next capture
COVERS = ROOT / "dots/.config/quickshell/ii/assets/demo/covers"
# The site's budget (src/desktop/manifest.ts BUDGET): one state's still, one clip, a state with its clips
STILL_BUDGET, CLIP_BUDGET, CARD_BUDGET, STATE_BUDGET = 350_000, 900_000, 60_000, 2_000_000
ENCODERS = {"avifenc": "libavif", "ffmpeg": "ffmpeg", "wf-recorder": "wf-recorder", "magick": "imagemagick"}
EN_ES = lambda en, es: {"en": en, "es": es}  # noqa: E731

# The bar's pills: the type DemoProbe finds, the state a click on it opens, its key on the real desktop, what it does.
# The library's, the house's and GitHub's open the left sidebar on their tab, the status icons the right sidebar, the rest their card.
PILLS = [("ReadingBar", "read", None, EN_ES("Open books and manga", "Abrir libros y manga")),
         ("WatchingBar", "watch", None, EN_ES("Open films and series", "Abrir películas y series")),
         ("MusicBar", "music", "KeyM", EN_ES("Open the music", "Abrir la música")),
         ("PhotosBar", "photos", None, EN_ES("Open the photos", "Abrir las fotos")),
         ("DocumentsBar", "documents", None, EN_ES("Open the documents", "Abrir los documentos")),
         ("HomeBar", "home", "KeyH", EN_ES("Open the flat's lights and sensors", "Abrir las luces y sensores del piso")),
         ("HomeserverBar", "homeserver", None, EN_ES("See the home server", "Ver el servidor de casa")),
         ("GithubBar", "github", None, EN_ES("See your pull requests", "Ver tus pull requests")),
         ("ClockWidget", "today", None, EN_ES("See the month and the day's plan", "Ver el mes y el plan del día")),
         ("WeatherBar", "weather", None, EN_ES("See the weather", "Ver el tiempo")),
         ("UpdatesBar", "updates", None, EN_ES("See the system's updates", "Ver las actualizaciones del sistema")),
         ("StatusPill", "right", "KeyN", EN_ES("Open quick settings and the calendar",
                                              "Abrir los ajustes rápidos y el calendario"))]
# Keys with no control of their own on the desktop: Super+B opens the left sidebar (on Read) and
# Super+. the emoji picker
KEYS = [("KeyB", "read", EN_ES("Open the left sidebar", "Abrir la barra lateral izquierda")),
        ("Period", "emoji", EN_ES("Pick an emoji", "Elegir un emoji"))]
# Over the whole screen, left with Escape or their key again: the key, and the card a click on stays in
TOGGLED = {"emoji": ("Period", "SearchWidget")}
LEFT = ("read", "watch", "music", "photos", "documents", "home", "server", "github")  # The left sidebar's tabs, each a state
# Pages within a tab: the state, its tab, the segment that opens it from the tab's other pages, and the one of the
# tab's first page
PAGES = {"albums": ("music", "section-albums", "section-playlists"), "sets": ("music", "section-sets", "section-playlists")}
# The right sidebar's pages below its toggles: the state, and the controls that lead from it to the others (what
# DemoProbe finds: the type and its text)
FOLD, UNFOLD = "PopupButton:keyboard_arrow_down", "PopupButton:keyboard_arrow_up"
RIGHT_PAGES = {"right": {"todo": "NavigationRailButton:To Do", "notifications": FOLD},
               "todo": {"right": "NavigationRailButton:Calendar", "notifications": FOLD},
               "notifications": {"right": UNFOLD}}
# A card a pill pins, over the desktop, the day's under the name the site knows it by. Not the island's: a click on it
# steps its pages (the next event, the music)
CARDS = ("homeserver", "today", "weather", "updates")
SESSION = "QuickToggleButton:power_settings_new"  # The right sidebar's power button
# Each state: the IPC calls that open it from the desktop, its label, the window it is (its layer's namespace)
STATES = {
    "desktop": ([], EN_ES("Desktop", "Escritorio"), None),
    "read": (["sidebarTab open read"], EN_ES("Books and manga", "Libros y manga"), "quickshell:sidebarLeft"),
    "watch": (["sidebarTab open watch"], EN_ES("Films and series", "Películas y series"), "quickshell:sidebarLeft"),
    "music": (["sidebarTab open music"], EN_ES("Music", "Música"), "quickshell:sidebarLeft"),
    "albums": (["sidebarTab open music", "demo click section-albums"], EN_ES("Liked albums", "Álbumes favoritos"),
               "quickshell:sidebarLeft"),
    "sets": (["sidebarTab open music", "demo click section-sets"], EN_ES("DJ sets", "Sesiones de DJ"),
             "quickshell:sidebarLeft"),
    "photos": (["sidebarTab open photos"], EN_ES("Photos", "Fotos"), "quickshell:sidebarLeft"),
    "documents": (["sidebarTab open documents"], EN_ES("Documents", "Documentos"), "quickshell:sidebarLeft"),
    "home": (["sidebarTab open home"], EN_ES("The flat's lights and sensors", "Luces y sensores del piso"),
             "quickshell:sidebarLeft"),
    "server": (["sidebarTab open server"], EN_ES("Home server, whole", "Servidor de casa, entero"), "quickshell:sidebarLeft"),
    "github": (["sidebarTab open github"], EN_ES("Pull requests", "Pull requests"), "quickshell:sidebarLeft"),
    "right": (["sidebarRight open"], EN_ES("Quick settings and calendar", "Ajustes rápidos y calendario"),
              "quickshell:sidebarRight"),
    "todo": (["demo bottom todo", "sidebarRight open"], EN_ES("Tasks", "Tareas"), "quickshell:sidebarRight"),
    "notifications": (["demo bottom notifications", "sidebarRight open"], EN_ES("Notifications", "Notificaciones"),
                      "quickshell:sidebarRight"),
    "homeserver": (["demo click HomeserverBar"], EN_ES("Home server", "Servidor de casa"), "quickshell:popupSwitch"),
    "today": (["demo click ClockWidget"], EN_ES("Your day", "Tu día"), "quickshell:popupSwitch"),
    "weather": (["demo click WeatherBar"], EN_ES("Weather", "El tiempo"), "quickshell:popupSwitch"),
    "updates": (["demo click UpdatesBar"], EN_ES("System updates", "Actualizaciones del sistema"),
                "quickshell:popupSwitch"),
    "emoji": (["search emojiToggle"], EN_ES("Emoji", "Emoji"), "quickshell:overview"),
    "session": (["sidebarRight open", "demo click " + SESSION], EN_ES("Lock, sleep or shut down",
                                                                   "Bloquear, suspender o apagar"), "quickshell:session"),
}
TAB_TEXT = {"read": "Read", "watch": "Watch", "music": "Music", "photos": "Photos", "documents": "Docs", "home": "Home",
            "server": "Server", "github": "GitHub"}
CLIPS = [("desktop", "music")]
# What lights on hover, each with its radius: every hoverable thing in the shell draws its state with one of them. A
# control's is its `shape`; the rest of a panel's are its rows (a cover, a list row, a button that opens nothing here)
LIGHTS = ("StateSurface", "ButtonFill", "PillState")
FIELDS = ("ToolbarTextField",)  # A search field: the I-beam, and no light in the shell (a fixed fill and a focus ring)
BAR = "quickshell:bar"
# The dock's apps the site opens, by their desktop entry (demo/config.json pins them): a hit each on the desktop, as
# the site composes the app's window itself
DOCK = {"t3code": ("dock-t3", EN_ES("Open T3 Code", "Abrir T3 Code"))}
TYPES = ",".join([p[0] for p in PILLS] + ["ToolbarTabButton", "QuickToggleButton", "PopupButton",
                                          "NavigationRailButton", "popupBackground", "DockAppButton",
                                          *LIGHTS, *FIELDS]
                + [card for _, card in TOGGLED.values()]
                + [name for page in PAGES.values() for name in page[1:]])
CLOSE = EN_ES("Close the panel", "Cerrar el panel")


def steps():
    """The sandbox's script: the desktop and where its pills are, each clip, then each state the same way."""
    # The state layer's colour, then the desktop: where its pills are, each pill's hover card
    lines = ['qs -c ii ipc call demo layer > "$out/layer.txt"', "hits desktop " + TYPES, "shot desktop",
             f"hovers desktop {BAR} full"]
    for start, end in CLIPS:  # From the desktop only, for now: each clip starts where the run is
        assert start == "desktop"
        # Opened once before: the first time builds the panel's window, slower than the move itself
        calls = [f"call {call}" for call in STATES[end][0]]
        lines += [*calls, "settle", "back", f"record {start}-{end}", *calls, "sleep 2.5", "stop", "back"]
    for state, (calls, _, window) in STATES.items():
        for call in calls:
            lines += [f"call {call}", "settle"]
        if calls:  # Then the pointer on each of its rows, for those whose hover is more than a state layer
            lines += [f"hits {state} {TYPES}", f"shot {state}", f"hovers {state} {window}", "back"]
    return "\n".join(lines) + "\n"


def layer_places(path):
    """Each shown layer's namespace with its place on the output, in the layout's points, from `hyprctl layers -j`."""
    places = {}
    for monitor in json.loads(path.read_text()).values():
        for level in monitor["levels"].values():
            for layer in level:
                places.setdefault(layer["namespace"], tuple(layer[k] for k in ("x", "y", "w", "h")))
    return places


def overlap(a, b):
    """How much of rect a lies inside rect b, 0 to 1."""
    w = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    h = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return max(0, w) * max(0, h) / max(1, a[2] * a[3])


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:32].strip("-")


def state_hits(state, found, places, size):
    """The manifest's hits for a state, in the layout's points (the manifest's `size`), from what DemoProbe found in
    it: its controls (state_controls), each lighting in the shape and radius of what the shell lights, and its rows,
    the rest of what lights in the state's own window (the bar's, on the desktop), after the quiet hit of the card
    they are in. A light inside a control is that control's; one as big as half the screen is no row."""
    hits = state_controls(state, found, places, size)

    def place(hit):
        x, y = places[hit["namespace"]][:2]
        rx, ry, w, h = hit["rect"]
        return [x + rx, y + ry, min(w, size[0] - x - rx), min(h, size[1] - y - ry)]

    lights = []
    cursors = {tuple(place(hit)): hit.get("cursor") for hit in found if hit["namespace"] in places}
    for hit in found:
        if hit["type"] in LIGHTS and hit.get("enabled", True) and hit["namespace"] in places:
            rect = place(hit)
            if rect[2] > 0 and rect[3] > 0 and not any(overlap(rect, seen[0]) > 0.8 and overlap(seen[0], rect) > 0.8
                                                       for seen in lights):
                lights.append((rect, hit))
    for control in hits:
        if control.get("quiet") or "rect" not in control:
            continue
        inside = [(rect, hit) for rect, hit in lights if overlap(rect, control["rect"]) > 0.8]
        if inside:  # The biggest: a pill's own fill, not a badge in it
            rect, hit = max(inside, key=lambda light: light[0][2] * light[0][3])
            if rect != control["rect"]:
                control["shape"] = rect
            if hit.get("radius") is not None:
                control["radius"] = hit["radius"]
    window = STATES[state][2] or BAR
    taken = [h["rect"] for h in hits if "rect" in h and not h.get("quiet")]
    rows, ids = [], set()
    for rect, hit in lights:
        if hit["namespace"] != window or rect[2] * rect[3] > size[0] * size[1] / 2:
            continue
        if any(overlap(rect, control) > 0.5 for control in taken):
            continue
        base = "row-" + (slug(hit.get("text", "")) or hit["type"].lower())
        row_id, n = base, 2
        while row_id in ids:
            row_id, n = f"{base}-{n}", n + 1
        ids.add(row_id)
        row = {"id": row_id, "rect": rect}
        if hit.get("radius") is not None:
            row["radius"] = hit["radius"]
        rows.append(row)
        cursors[tuple(rect)] = hit.get("cursor")
    # The search fields: quiet, as nothing lights on them, with the I-beam; first, so a button in one (its clear) is
    # over it
    fields = [{"id": f"field-{n}", "rect": place(hit), "quiet": True, "cursor": "text"}
              for n, hit in enumerate((h for h in found if h["type"] in FIELDS and h["namespace"] == window
                                       and h["namespace"] in places), 1)]
    for hit in hits + rows:  # The hand is the player's own; another shape, as the shell's item sets it
        cursor = cursors.get(tuple(hit.get("rect", ()))) or cursors.get(tuple(hit.get("shape", ())))
        if not hit.get("quiet") and "rect" in hit and cursor and cursor != "hand":
            hit["cursor"] = cursor
    quiet = [i for i, h in enumerate(hits) if h.get("quiet") and h["id"] in ("card", "sheet")]
    at = quiet[0] + 1 if quiet else len(hits)
    dock = [{"id": DOCK[hit["text"]][0], "rect": place(hit), "label": DOCK[hit["text"]][1]} for hit in found
            if state == "desktop" and hit["type"] == "DockAppButton" and hit["text"] in DOCK and hit["namespace"] in places]
    return hits[:at] + fields + rows + hits[at:] + dock


def state_controls(state, found, places, size):
    """A state's controls: the pills, the sidebar's tabs, keys, and a quiet click beside the panel or card that
    closes it."""
    def place(hit):
        x, y = places[hit["namespace"]][:2]
        rx, ry, w, h = hit["rect"]
        return [x + rx, y + ry, min(w, size[0] - x - rx), min(h, size[1] - y - ry)]

    def find(type_name, text=None):
        return next((h for h in found if h["type"] == type_name and (text is None or h["text"] == text)), None)

    hits = []
    if state in TOGGLED:  # Over the whole screen; a click outside it closes it, as its key again does
        key, card = TOGGLED[state]
        sheet = find(card)
        if sheet is None:
            raise Refusal(f"the {state} state shows no {card}", f"DemoProbe found {sorted({h['type'] for h in found})}")
        return [{"id": "beside", "rect": [0, 0, *size], "to": "desktop", "quiet": True},
                {"id": "sheet", "rect": place(sheet), "quiet": True},
                {"id": "key-desktop", "key": {"code": key, "super": True}, "to": "desktop", "label": CLOSE}]
    if state == "session":  # "Esc or click anywhere to cancel"
        return [{"id": "cancel", "rect": [0, 0, *size], "to": "desktop", "quiet": True}]
    # The left sidebar's tab the state is on, or the right sidebar for a page of it
    tab = PAGES[state][0] if state in PAGES else "right" if state in RIGHT_PAGES else state
    for type_name, opens, key, label in PILLS:
        hit = find(type_name)
        if hit is None:
            raise Refusal(f"the {state} state shows no {type_name}", "the bar's pills changed: see demo_capture.PILLS")
        if tab == "right" and opens != "right":
            continue  # Over the right sidebar, only its own pill closes it
        if tab in LEFT and opens not in LEFT:
            continue  # One panel at a time: a card or the right one over a left one is no state of the demo
        to = "desktop" if opens == tab else opens
        entry = {"id": opens, "rect": place(hit), "to": to, "label": CLOSE if to == "desktop" else label}
        if key:
            entry["key"] = {"code": key, "super": True}
        hits.append(entry)
    if state == "desktop":
        hits += [{"id": f"key-{to}", "key": {"code": code, "super": True}, "to": to, "label": label}
                 for code, to, label in KEYS]
    if tab in LEFT:
        for other in LEFT:
            hit = find("ToolbarTabButton", TAB_TEXT[other])
            if hit is None:
                raise Refusal(f"the {state} state shows no {TAB_TEXT[other]} tab", "see demo_capture.TAB_TEXT")
            if other != tab:
                hits.append({"id": f"tab-{other}", "rect": place(hit), "to": other,
                             "label": EN_ES(f"Go to {TAB_TEXT[other]}", f"Ir a {STATES[other][1]['es']}")})
        firsts = {on: back for on, _, back in PAGES.values()}
        # Each page's segment, and the first page's, but the one the state is on
        segments = [(back, on) for on, back in firsts.items() if on == tab] + [
            (there, page) for page, (on, there, _) in PAGES.items() if on == tab]
        for name, to in segments:
            if to != state:
                hit = find(name)
                if hit is None:
                    raise Refusal(f"the {state} state shows no {name}", "see demo_capture.PAGES")
                hits.append({"id": name, "rect": place(hit), "to": to, "label": EN_ES(f"Go to {STATES[to][1]['en']}",
                                                                                     f"Ir a {STATES[to][1]['es']}")})
    if tab == "right":
        for to, control in RIGHT_PAGES[state].items():
            hit = find(*control.split(":"))
            if hit is None:
                raise Refusal(f"the {state} state shows no {control}", "see demo_capture.RIGHT_PAGES")
            hits.append({"id": f"page-{to}", "rect": place(hit), "to": to,
                         "label": EN_ES(f"Go to {STATES[to][1]['en']}", f"Ir a {STATES[to][1]['es']}")})
        power = find(*SESSION.split(":"))
        if power is None:
            raise Refusal(f"the {state} state shows no power button", "see demo_capture.SESSION")
        hits.append({"id": "session", "rect": place(power), "to": "session",
                     "label": EN_ES("Lock, sleep or shut down", "Bloquear, suspender o apagar")})
    window = STATES[state][2]
    if state in CARDS:  # Anywhere but the pills closes it, and the card swallows a click on it (the later hit wins
        # where they overlap, in the player: the screen first, the pills over it, the card last)
        card = find("popupBackground")
        if card is None:
            raise Refusal(f"the {state} state shows no card", f"DemoProbe found {sorted({h['type'] for h in found})}")
        hits = [{"id": "beside", "rect": [0, 0, *size], "to": "desktop", "quiet": True}, *hits,
                {"id": "card", "rect": place(card), "quiet": True}]
    elif window:
        x, y, w, h = places[window]  # Below the bar, as the panel is
        beside = [x + w, y, size[0] - x - w, h] if x == 0 else [0, y, x, h]
        hits.append({"id": "beside", "rect": beside, "to": "desktop", "quiet": True})
    return hits


def magick(*args):
    return subprocess.run(["magick", *map(str, args)], check=True, capture_output=True, text=True).stdout.strip()


def changes(a, b, fuzz=6):
    """Where two frames of one size differ by more than fuzz percent: the box in px, and the share of px."""
    out = magick(a, b, "-compose", "difference", "-composite", "-colorspace", "gray", "-threshold", f"{fuzz}%",
                 "-format", "%@ %[fx:mean]", "info:")
    box, share = out.split()
    w, h, x, y = map(int, re.match(r"(\d+)x(\d+)\+(\d+)\+(\d+)", box).groups())
    return (None if w == 0 or h == 0 else (x, y, w, h)), float(share)


def hover_card(still, shot, region, rect, radius, layer, scale, work, layout):
    """The px box of what changed when the pointer rested on a row, from its shot (the region round it), or None
    when its hover is only the state layer the player draws (Tokens.state.hover of `layer` on its shape), nothing
    at all; False when it's more than the shot holds (it reaches an edge of the region that isn't the screen's: a crop of it
    would be a piece of a plate, worse than the player's own layer)."""
    px = [round(n * scale) for n in region]
    before = work / "before.png"
    magick(still, "-crop", f"{px[2]}x{px[3]}+{px[0]}+{px[1]}", "+repage", before)
    box, _ = changes(before, shot)
    if box is None:
        return None
    if (box[0] == 0 < region[0] or box[1] == 0 < region[1]
            or box[0] + box[2] == px[2] and region[0] + region[2] < layout[0]
            or box[1] + box[3] == px[3] and region[1] + region[3] < layout[1]):
        return False
    x0, y0 = round((rect[0] - region[0]) * scale), round((rect[1] - region[1]) * scale)
    x1, y1 = x0 + round(rect[2] * scale) - 1, y0 + round(rect[3] * scale) - 1
    r = round((radius or 0) * scale)
    expected = work / "expected.png"
    rgb = tuple(int(layer[i:i + 2], 16) for i in (1, 3, 5))
    magick(before, "-fill", f"rgba({rgb[0]},{rgb[1]},{rgb[2]},0.08)", "-draw",
           f"roundrectangle {x0},{y0} {x1},{y1} {r},{r}", expected)
    _, share = changes(expected, shot, fuzz=3)
    if share < 0.01:  # Edges a pixel off, nothing more
        return None
    return (box[0] + px[0], box[1] + px[1], box[2], box[3])


def pill_card(still, shot, shape, scale):
    """The px box of a pill's hover card: what changed below the bar's row once the pointer rested on the pill,
    with the pill itself. None when nothing opened."""
    top = round((shape[1] + shape[3] + 2) * scale)
    below = magick(shot, "-format", "%h", "info:")
    work = Path(str(shot) + ".below.png"), Path(str(still) + ".below.png")
    for src, dst in ((shot, work[0]), (still, work[1])):
        magick(src, "-crop", f"x{int(below) - top}+0+{top}", "+repage", dst)
    box, _ = changes(work[1], work[0])
    for path in work:
        path.unlink()
    if box is None:
        return None
    px = [round(n * scale) for n in shape]
    x, y = min(box[0], px[0]), min(box[1] + top, px[1])
    return (x, y, max(box[0] + box[2], px[0] + px[2]) - x, max(box[1] + top + box[3], px[1] + px[3]) - y)


# States the shell animates in and out, and the edge each slides from (none: a card, which grows out of its pill). The
# session screen and the emoji picker come and go at once, so they have no panel
SLIDES = {**{state: "left" for state in (*LEFT, *PAGES)}, **{state: "right" for state in RIGHT_PAGES}, **{state: None for state in CARDS}}


def changed_box(raw, moods, a, b, place, scale, fuzz=2):
    """The rect in the layout's points of what differs between two states' stills inside place, in either mood
    (fuzz down to a shadow's faint edge), or None."""
    px = [round(n * scale) for n in place]
    boxes = []
    for mood in moods:
        crops = []
        for state in (a, b):
            crop = raw / "work" / f"panel-{len(crops)}.png"
            crop.parent.mkdir(exist_ok=True)
            magick(raw / mood / f"{state}.png", "-crop", f"{px[2]}x{px[3]}+{px[0]}+{px[1]}", "+repage", crop)
            crops.append(crop)
        box, _ = changes(*crops, fuzz=fuzz)
        if box:
            boxes.append((box[0] + px[0], box[1] + px[1], box[2], box[3]))
    if not boxes:
        return None
    points = lambda n, out: math.floor(n / scale + 1e-6) if not out else math.ceil(n / scale - 1e-6)  # noqa: E731
    x0, y0 = points(min(b[0] for b in boxes), False), points(min(b[1] for b in boxes), False)
    x1, y1 = points(max(b[0] + b[2] for b in boxes), True), points(max(b[1] + b[3] for b in boxes), True)
    return [x0, y0, x1 - x0, y1 - y0]


def state_panel(state, place, desktop_hits, raw, moods, layout, scale):
    """The state's `panel`, in the layout's points: what changed from the desktop's still inside its window (the
    panel and its shadow, not the window's empty margin), and the edge it slides from or the point it grows from (the
    middle of the pill that opens it, on the panel's top edge). None when nothing changed."""
    rect = changed_box(raw, moods, "desktop", state, place, scale)
    if rect is None:
        return None
    rect = [rect[0], rect[1], min(rect[2], layout[0] - rect[0]), min(rect[3], layout[1] - rect[1])]
    if SLIDES[state]:
        return {"rect": rect, "slide": SLIDES[state]}
    pill = next((h for h in desktop_hits if h.get("to") == state and "rect" in h), None)
    if pill is None:  # The player's default: the middle of its top edge
        return {"rect": rect}
    shape = pill.get("shape", pill["rect"])
    middle = shape[0] + shape[2] / 2
    return {"rect": rect, "origin": [round(min(max(middle, rect[0]), rect[0] + rect[2])), rect[1]]}


def sidebar_pages(states, raw, moods, scale):
    """The left sidebar's tabs as one panel: the same rect (all of theirs), and the same `page` (below the tabs'
    row), so the player slides one page to the next as the shell does; a page within a tab (DJ sets in Music) gets
    the smaller page that changes from its tab's, so it fades instead."""
    tabs = [state for state in (*LEFT, *PAGES) if "panel" in states.get(state, {})]
    if not tabs:
        return
    rects = [states[state]["panel"]["rect"] for state in tabs]
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    rect = [x0, y0, max(r[0] + r[2] for r in rects) - x0, max(r[1] + r[3] for r in rects) - y0]
    row = max((h["rect"][1] + h["rect"][3] for h in states[tabs[0]]["hits"] if h["id"].startswith("tab-")), default=None)
    for state in tabs:
        states[state]["panel"] = {**states[state]["panel"], "rect": rect}
    if row is None:  # No tabs' row to page below: the sidebar slides whole
        return
    page = [rect[0], row, rect[2], rect[1] + rect[3] - row]
    for state in tabs:
        states[state]["panel"]["page"] = page
    for state, (on, _, _) in PAGES.items():
        if state in tabs and on in tabs:
            inner = changed_box(raw, moods, on, state, page, scale, fuzz=6)
            if inner:
                states[state]["panel"]["page"] = inner


def right_pages(states, raw, moods, scale):
    """The right sidebar's pages as one panel: the same rect, and each its own `page`, what changes from the calendar's,
    so the player fades one into the next in place, as the shell does."""
    pages = [state for state in RIGHT_PAGES if "panel" in states.get(state, {})]
    if "right" not in pages or len(pages) < 2:
        return
    rects = [states[state]["panel"]["rect"] for state in pages]
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    rect = [x0, y0, max(r[0] + r[2] for r in rects) - x0, max(r[1] + r[3] for r in rects) - y0]
    for state in pages:
        inner = rect if state == "right" else changed_box(raw, moods, "right", state, rect, scale, fuzz=6)
        states[state]["panel"] = {**states[state]["panel"], "rect": rect, "page": inner or rect}


def encode_card(png, box, dest):
    """A card's crop, as AVIF within its budget; False if it can't be."""
    x, y, w, h = box
    crop = dest.with_suffix(".png")
    magick(png, "-crop", f"{w}x{h}+{x}+{y}", "+repage", crop)
    try:
        for quality in (60, 50, 40, 30):
            subprocess.run(["avifenc", "--speed", "6", "--jobs", "2", "-q", str(quality), str(crop), str(dest)],
                           check=True, capture_output=True)
            if dest.stat().st_size <= CARD_BUDGET:
                return True
        dest.unlink()
        return False
    finally:
        crop.unlink()


def hover_cards(state, hits, raw, moods, layout, build):
    """Each hit whose hover is more than a state layer gets its `card`: a crop of the frame with the pointer resting
    on it (the sandbox's `hovers`), the same box in every mood. A pill's card is what opened below it."""
    regions = {}
    for mood in moods:
        for line in (raw / mood / f"{state}.hovers").read_text().splitlines():
            name, _, _, region = line.split(" ", 3)
            regions.setdefault(name, region)
    work = raw / "work"
    work.mkdir(exist_ok=True)
    scale = None
    for hit in hits:
        if hit.get("quiet") or "rect" not in hit:
            continue
        target = hit.get("shape", hit["rect"])
        name = f"{target[0]}-{target[1]}"
        if name not in regions:
            continue
        boxes = {}
        for mood in moods:
            still, shot = raw / mood / f"{state}.png", raw / mood / f"{state}.hover-{name}.png"
            if not shot.is_file():
                break
            if scale is None:
                scale = int(magick(still, "-format", "%w", "info:")) / layout[0]
            if regions[name] == "full":
                boxes[mood] = pill_card(still, shot, target, scale)
            else:
                gx, gy, gw, gh = map(int, re.match(r"(\d+),(\d+) (\d+)x(\d+)", regions[name]).groups())
                boxes[mood] = hover_card(still, shot, (gx, gy, gw, gh), target, hit.get("radius"),
                                         (raw / mood / "layer.txt").read_text().strip().strip('"'), scale, work,
                                         layout)
        found = [b for b in boxes.values() if b]
        if len(boxes) < len(moods) or not found or False in boxes.values():
            continue
        x0, y0 = min(b[0] for b in found) - 2, min(b[1] for b in found) - 2  # The union, and a px of air round it
        x1, y1 = max(b[0] + b[2] for b in found) + 2, max(b[1] + b[3] for b in found) + 2
        rect = [int(x0 // scale), int(y0 // scale), -int(-x1 // scale) - int(x0 // scale),
                -int(-y1 // scale) - int(y0 // scale)]
        bound = (0, 0, *layout) if regions[name] == "full" else tuple(
            map(int, re.match(r"(\d+),(\d+) (\d+)x(\d+)", regions[name]).groups()))
        # Within what was shot: a box at its edge, with its air, would go past it
        x0, y0 = max(rect[0], bound[0]), max(rect[1], bound[1])
        rect = [x0, y0, min(rect[0] + rect[2], bound[0] + bound[2]) - x0, min(rect[1] + rect[3], bound[1] + bound[3]) - y0]
        px = [round(n * scale) for n in rect]
        written = {}
        for mood in moods:
            shot = raw / mood / f"{state}.hover-{name}.png"
            if regions[name] != "full":  # The shot is of its region only: the box from there
                gx, gy = map(int, regions[name].split()[0].split(","))
                box = (px[0] - round(gx * scale), px[1] - round(gy * scale), px[2], px[3])
            else:
                box = tuple(px)
            dest = build / "cards" / f"{state}-{hit['id']}.{mood}.avif"
            if box[0] < 0 or box[1] < 0 or not encode_card(shot, box, dest):
                break
            written[mood] = f"cards/{dest.name}"
        if len(written) == len(moods):
            hit["card"] = {"still": written if len(moods) > 1 else written[moods[0]], "rect": rect}
        else:
            for path in written.values():
                (build / path).unlink()
    return hits


def encode_still(png, dest):
    for quality in (60, 50, 40, 30, 25, 20):
        subprocess.run(["avifenc", "--speed", "6", "--jobs", "2", "-q", str(quality), str(png), str(dest)],
                       check=True, capture_output=True)
        if dest.stat().st_size <= STILL_BUDGET:
            return
    raise Refusal(f"{dest.name} is {dest.stat().st_size} bytes at the lowest quality, over {STILL_BUDGET}")


def motion(raw, margin=0.1):
    """Where a recording moves: from a little before its first changing frame to a little after its last, in
    seconds. Compared small and grey, so the encoder's noise isn't motion."""
    width, height = 160, 90
    result = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(raw), "-vf", f"scale={width}:{height},format=gray",
                             "-f", "rawvideo", "-"], check=True, capture_output=True)
    times = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(raw)],
                           check=True, capture_output=True, text=True).stdout.split()
    size = width * height
    frames = [result.stdout[i:i + size] for i in range(0, len(result.stdout), size)]
    moving = [i for i in range(1, min(len(frames), len(times)))
              if sum(abs(a - b) for a, b in zip(frames[i], frames[i - 1])) > size]  # A grey level a pixel on average
    if not moving:
        raise Refusal(f"{raw.name} doesn't move", "the move it records didn't happen: see the run's sandbox.log")
    return max(0.0, float(times[moving[0] - 1]) - margin), float(times[moving[-1]]) + margin


def encode_clip(raw, dest):
    start, end = motion(raw)
    for crf in (36, 42, 48, 54):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(raw),
                        "-an", "-c:v", "libvpx-vp9", "-b:v", "0",
                        "-crf", str(crf), "-row-mt", "1", "-threads", "2", "-deadline", "good", "-cpu-used", "4",
                        "-pix_fmt", "yuv420p", str(dest)], check=True, capture_output=True)
        if dest.stat().st_size <= CLIP_BUDGET:
            return
    raise Refusal(f"{dest.name} is {dest.stat().st_size} bytes at the lowest quality, over {CLIP_BUDGET}")


def clip_frames(raw, folder):
    """Four frames a second of a clip, for the leak check, each named for its clip and its place in it."""
    folder.mkdir()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(raw), "-vf", "fps=4", str(folder / f"{raw.stem}-%03d.png")],
                   check=True, capture_output=True)
    return sorted(folder.glob("*.png"))


def venv():
    """The fakes' Python (demo/fakes.py needs dbus-next): a venv of its own in ~/.cache, made on first use, on the
    system's Python, as the sandbox sees only that one."""
    python = VENV / "bin/python"
    if python.is_file() and subprocess.run([str(python), "-c", "import dbus_next"], capture_output=True).returncode == 0:
        return VENV
    if not shutil.which("uv"):
        raise Refusal("the capture's fakes need uv to make their venv", "sudo pacman -S --needed uv")
    shutil.rmtree(VENV, ignore_errors=True)
    for command in (["uv", "venv", "--python", "/usr/bin/python3", "--link-mode", "copy", "-q", str(VENV)],
                    ["uv", "pip", "install", "--python", str(python), "--link-mode", "copy", "-q", DBUS_NEXT]):
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode:
            raise Refusal(f"couldn't make the fakes' venv: {(result.stderr.strip().splitlines() or ['no output'])[-1]}",
                          f"try again, or remove {tilde(VENV)}")
    return VENV


def take(mood, now, wait, venv_path, raw, wallpaper, size, scale, library=None):
    """One mood's run: every state shot and where its controls are, every clip recorded; kept in raw/MOOD. The night
    is the day's wallpaper darker and bluer, its colours made from that."""
    made, calls = sandbox(*size, scale, wait, steps(), now, timeout=480, venv=venv_path, wallpaper=wallpaper,
                          night=mood == "night", library=library)
    for state in STATES:
        try:
            (made / f"{state}.png").stat()
            json.loads((made / f"{state}.hits.json").read_text())
            json.loads((made / f"{state}.layers.json").read_text())
        except (OSError, ValueError):
            raise Refusal(f"the {mood} capture didn't get the {state} state or where its controls are",
                          f"its logs are in {tilde(made)}")
    for state, (_, _, window) in STATES.items():
        if window and window not in layer_places(made / f"{state}.layers.json"):
            raise Refusal(f"the {mood} capture's {state} state didn't open (no {window} window)",
                          f"its logs are in {tilde(made)}")
    for start, end in CLIPS:
        if not (made / f"{start}-{end}.mkv").is_file():
            raise Refusal(f"the {mood} capture didn't record {start}-{end}", f"its logs are in {tilde(made)}")
    shutil.copytree(made, raw / mood)  # The next run empties WORK
    return calls


def cmd_capture(args, out):
    target = Path(args.folder).expanduser()
    for work in (WORK, RAW):  # Each run empties them
        if target.resolve().is_relative_to(work.resolve()):
            raise Refusal(f"{tilde(target)}: the next run empties {tilde(work)}, so give a folder outside it", code=2)
    times = {"day": demo_time(args.time), "night": demo_time(args.night_time, "--night-time")}
    size = demo_size(args.size)
    if size[0] * 9 != size[1] * 16:
        raise Refusal(f"--size {args.size}: the site takes 16:9", code=2)
    if not 1 <= args.scale <= 2:
        raise Refusal(f"--scale {args.scale}: give 1 to 2", code=2)
    if any(abs(n / args.scale - round(n / args.scale)) > 0.01 for n in size):
        # Hyprland takes no other: it picks a near scale of its own, and the controls would be found off their place
        raise Refusal(f"--scale {args.scale:g}: {size[0]}x{size[1]} isn't a whole number of points at it",
                      "2 for 3840x2160 (a 1920x1080 layout), 1.5 for its 2560x1440 layout, 4/3 for 2560x1440, 1 for 1920x1080", code=2)
    wallpaper = image(args.wallpaper) or WALLPAPER  # Named, so the day has its colours made from it, as the night does
    library = library_dir(args.library)
    clock = not args.real_clock and faketime()
    layout = [round(size[0] / args.scale), round(size[1] / args.scale)]  # The manifest's size, its hits' points
    moods = MOODS if args.mood == "both" else (args.mood,)
    plan = {"folder": str(target), "size": list(size), "scale": args.scale, "layout": layout,
            "states": list(STATES), "clips": [f"{a}-{b}" for a, b in CLIPS],
            "moods": list(moods), "time": {"day": args.time, "night": args.night_time} if clock
            else "this machine's"}
    if args.dry_run:
        if not args.json:
            out.gap()
            out.row("info", "primary", f"Would capture {len(STATES)} states and {len(CLIPS)} clip {' and '.join('by ' + m for m in moods)} "
                    f"in {tilde(target)}", f"{size[0]}x{size[1]} at {args.scale:g}x, the shell on the demo fixture, headless, in a "
                    "sandbox with no network", under=False)
            out.gap()
        return 0, {"ok": True, "dry_run": True, **plan}
    if not clock and not args.real_clock:
        raise Refusal("a capture needs the demo's clock, so it is the same every time",
                      f"{clock_note()}; --real-clock makes a preview with it")
    missing = [f"{name} ({package})" for name, package in ENCODERS.items() if not shutil.which(name)]
    if missing:
        raise Refusal(f"the capture needs {', '.join(missing)}",
                      "sudo pacman -S --needed " + " ".join(sorted({ENCODERS[m.split()[0]] for m in missing})))
    pinned = [entry for entry in DOCK if not ((SYSTEM_APPS / f"{entry}.desktop").is_file() or own_app(entry))]
    if pinned:  # Its pin would show the missing-image icon, and the site's hit would open the app from it
        raise Refusal(f"the demo's dock pins {', '.join(pinned)}, which this machine doesn't have installed",
                      "install it, so its desktop entry and icon are in /usr/share or ~/.local/share", code=2)
    held = ready(), turn()  # noqa: F841 # To the end
    venv_path = venv()
    raw = RAW
    shutil.rmtree(raw, ignore_errors=True)
    raw.mkdir()
    calls = []
    for mood in moods:
        if not args.json:
            out.gap()
            out.row("info", "primary", f"Capturing the {mood} at {size[0]}x{size[1]}, headless", "about a minute",
                    under=False)
        calls += take(mood, times[mood] if clock else None, args.wait, venv_path, raw, wallpaper, size, args.scale,
                      library)

    frames = [raw / mood / f"{state}.png" for mood in moods for state in STATES]
    frames += sorted(path for mood in moods for path in (raw / mood).glob("*.hover-*.png"))
    crops = {raw / mood / f"{listed.stem}.hover-{line.split()[0]}.png"  # A region's shot may hold no text; a pill's,
             for mood in moods for listed in (raw / mood).glob("*.hovers")  # the whole screen, must
             for line in listed.read_text().splitlines() if line.split()[3:] != ["full"]}
    for mood in moods:
        for start, end in CLIPS:
            frames += clip_frames(raw / mood / f"{start}-{end}.mkv", raw / mood / f"{start}-{end}.frames")
    try:
        found = leaks(frames, {**machine_terms(), **private_terms()}, blank=crops)
    except OcrError as e:
        raise Refusal(f"the leak check couldn't read the capture: {e}", f"it is in {tilde(raw)}, unchecked")
    if calls or found:
        if not args.json:
            for leak in found:
                out.row("fail", "destructive", f"{leak['shot']} shows {leak['term']}", "find it and give the demo "
                        "its own", under=False)
            if calls:
                out.row("fail", "destructive", f"{len(calls)} calls reached a stand-in for a personal source",
                        f"each run's calls.log in {tilde(raw)} lists them", under=False)
            out.row("info", "primary", f"Nothing written in {tilde(target)}", f"the capture is in {tilde(raw)}",
                    under=False)
            out.gap()
        return 1, {"ok": False, **plan, "calls": calls, "leaks": found}

    # Built beside the raw runs, copied into the target beside what it holds, then renamed in place, the manifest last
    build = raw / "build"
    (build / "stills").mkdir(parents=True)
    (build / "clips").mkdir()
    (build / "cards").mkdir()
    states = {}
    asset = lambda path: {mood: path.format(mood=mood) for mood in moods} if len(moods) > 1 \
        else path.format(mood=moods[0])  # noqa: E731
    for state, (_, label, window) in STATES.items():
        found = {}
        windows = []  # The state's window in each mood: a card may be taller by day than by night
        for mood in moods:
            places = layer_places(raw / mood / f"{state}.layers.json")
            if window in places:
                windows.append(places[window])
            try:
                found[mood] = state_hits(state, json.loads((raw / mood / f"{state}.hits.json").read_text()), places,
                                         layout)
            except KeyError as e:
                raise Refusal(f"the {mood} capture's {state} state shows no {e.args[0]} layer",
                              f"its logs are in {tilde(raw / mood)}")
        # One set of controls serves both moods' stills. A card may be shorter at one time of day (Today has fewer
        # events left at night): its swallowing rect is the larger, so a click by it is swallowed rather than closing.
        # Its rows too may differ: those in every mood stay.
        is_row = lambda h: not h.get("quiet") and "to" not in h and "key" not in h  # noqa: E731
        cards = [next(h for h in hits if h["id"] == "card") for hits in found.values() if state in CARDS]
        rest = [[h for h in hits if h["id"] != "card" and not is_row(h)] for hits in found.values()]
        if any(r != rest[0] for r in rest):
            raise Refusal(f"the {state} state's controls moved between the day and the night",
                          f"compare {state}.hits.json in {tilde(raw)}'s day and night")
        hits = [h for h in found[moods[0]]
                if not is_row(h) or all(any(o.get("rect") == h["rect"] for o in other) for other in found.values())]
        if cards:
            x, y = cards[0]["rect"][:2]
            at = next(i for i, h in enumerate(hits) if h["id"] == "card")
            hits[at] = {**cards[0], "rect": [x, y, max(c["rect"][2] for c in cards), max(c["rect"][3] for c in cards)]}
        hits = hover_cards(state, hits, raw, moods, layout, build)
        for mood in moods:
            encode_still(raw / mood / f"{state}.png", build / "stills" / f"{state}.{mood}.avif")
        # A card's window spans the bar (PopupFrame), so a card state's focus is its card's, not its window's
        card = next((h for h in hits if h.get("id") == "card"), None)
        focus = (0.5 if window is None else round((places[window][0] + places[window][2] / 2) / layout[0], 2)) if card is None \
            else round((card["rect"][0] + card["rect"][2] / 2) / layout[0], 2)
        states[state] = {"still": asset(f"stills/{state}.{{mood}}.avif"), "label": label,
                         "focus": focus, "escape": None if window is None else "desktop", "hits": hits}
        if state in SLIDES:
            x0, y0 = min(w[0] for w in windows), min(w[1] for w in windows)
            place = (x0, y0, max(w[0] + w[2] for w in windows) - x0, max(w[1] + w[3] for w in windows) - y0)
            panel = state_panel(state, place, states["desktop"]["hits"], raw, moods, layout,
                                int(magick(raw / moods[0] / "desktop.png", "-format", "%w", "info:")) / layout[0])
            if panel:
                states[state]["panel"] = panel
    sidebar_pages(states, raw, moods, int(magick(raw / moods[0] / "desktop.png", "-format", "%w", "info:")) / layout[0])
    right_pages(states, raw, moods, int(magick(raw / moods[0] / "desktop.png", "-format", "%w", "info:")) / layout[0])
    manifest_clips = []
    for start, end in CLIPS:
        for mood in moods:
            encode_clip(raw / mood / f"{start}-{end}.mkv", build / "clips" / f"{start}-{end}.{mood}.webm")
        manifest_clips.append({"from": start, "to": end,
                               "src": asset(f"clips/{start}-{end}.{{mood}}.webm")})
    layers = {}  # The state layer's colour (Tokens.color.onBackground), as #rrggbb
    for mood in moods:
        colour = (raw / mood / "layer.txt").read_text().strip().strip('"').lower()
        if not re.fullmatch(r"#[0-9a-f]{6}", colour):
            raise Refusal(f"the {mood} capture's state layer colour is {colour!r}", f"see {tilde(raw / mood)}")
        layers[mood] = colour
    for state, entry in states.items():  # Within the site's budget: a state's still, the clips leaving it, its cards
        for mood in moods:
            clips = sum((build / "clips" / f"{a}-{b}.{mood}.webm").stat().st_size for a, b in CLIPS if a == state)
            total = (build / "stills" / f"{state}.{mood}.avif").stat().st_size + clips
            for hit in entry["hits"]:
                if "card" in hit:
                    card = hit["card"]["still"]
                    path = build / (card[mood] if isinstance(card, dict) else card)
                    if total + path.stat().st_size > STATE_BUDGET:
                        for asset_path in (card.values() if isinstance(card, dict) else [card]):
                            (build / asset_path).unlink()
                        del hit["card"]
                    else:
                        total += path.stat().st_size
    manifest = {"version": 1, "size": layout, "start": {"day": "desktop", "night": "desktop"},
                "layer": layers if len(moods) > 1 else layers[moods[0]], "states": states,
                "clips": manifest_clips}
    (build / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    # Where the covers and posters it shows come from, with it: the films' posters are CC BY
    own = library / "CREDITS.md" if library else None  # An own library's covers are its own to credit
    shutil.copy(own if own and own.is_file() else COVERS / "CREDITS.md", build / "CREDITS.md")
    if target.exists() and not target.is_dir():
        raise Refusal(f"{tilde(target)} is a file", f"the capture is in {tilde(build)}")
    target.mkdir(parents=True, exist_ok=True)
    staged, gone = target / ".capture-new", target / ".capture-old"
    for folder in (staged, gone):
        shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(build, staged)  # The slow part, on the target's own disk, so what follows is renames
    gone.mkdir()
    for part in ("stills", "clips", "cards", "CREDITS.md"):  # Only what a capture writes
        if (target / part).exists():
            os.rename(target / part, gone / part)
        os.rename(staged / part, target / part)
    os.replace(staged / "manifest.json", target / "manifest.json")
    for folder in (staged, gone):
        shutil.rmtree(folder)
    warnings = [] if clock else [clock_note()]
    if not args.json:
        out.row("pass", "success", f"Captured {len(states)} states and {len(manifest_clips)} clip, {' and '.join('by ' + m for m in moods)}, "
                f"in {tilde(target)}", "manifest.json, stills/ and clips/", under=False)
        for warning in warnings:
            out.row("info", "primary", warning, under=False)
        out.row("pass", "success", "Nothing personal in the capture", "no stand-in called, and OCR finds none of the "
                "private terms or of this machine's names in the stills or the clips' frames", under=False)
        out.gap()
    return 0, {"ok": True, **plan, "calls": [], "leaks": [], "warnings": warnings}


def register(demo_parser, common):
    sub = demo_parser.add_subparsers(dest="demo", metavar="capture")
    s = sub.add_parser("capture", help="the desktop demo a website plays: a still and where the controls are for each "
                       "state, a clip for a move, and the manifest tying them",
                       parents=[common], allow_abbrev=False)
    s.add_argument("folder", help="where the capture goes: its manifest.json, stills/ and clips/ (each replaced)")
    s.add_argument("--time", default=TIME, help=f"the demo's clock, YYYY-MM-DD HH:MM ({TIME}); needs libfaketime")
    s.add_argument("--size", default="3840x2160", help="the stills' pixels: WIDTHxHEIGHT, 16:9 (3840x2160), or "
                   "desktop (2560x1440) or laptop (1920x1080)")
    s.add_argument("--scale", type=float, default=2, help="the shell's scale: 2 by default, the 1920x1080 layout of "
                   "a laptop (the manifest's size, its controls' points) drawn at 3840x2160, the size whose text "
                   "stays readable on the site's screen; 1.5 gives a 2560x1440 desk monitor's layout, everything "
                   "a quarter smaller")
    s.add_argument("--mood", choices=("both", "day", "night"), default="both", help="both moods (the default), or "
                   "one, for a quicker look")
    s.add_argument("--wallpaper", help="an image as the wallpaper, the colours made from it (the shell's own by "
                   "default); the capture shows it, so it must be yours to publish")
    s.add_argument("--library", help="a folder of your own titles, covers, music and Home readings in place of the "
                   "free set (scripts/demo/library.py builds it); the capture shows them, so they must be yours to publish")
    s.add_argument("--night-time", default=NIGHT_TIME, help=f"the night's clock ({NIGHT_TIME})")
    s.add_argument("--real-clock", action="store_true", help="without libfaketime, this machine's clock: a preview")
    s.add_argument("--wait", type=int, default=4, help="seconds to let the shell settle before the first shot")
    s.set_defaults(fn=cmd_capture)
