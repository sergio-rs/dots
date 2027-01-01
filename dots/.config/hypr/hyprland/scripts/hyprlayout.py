#!/usr/bin/env python3
"""Open a layout of windows on a Hyprland (dwindle) workspace: a ready-made one (READY: work, film,
halves, monitor) or one saved from a workspace, in ~/.config/hyprlayout/. Super+O's chooser, the
shell's LayoutChooser.qml, runs it; without the shell, Super+O is its menu.

Opening one arranges the windows that are open already, wherever they are, and starts only what is
missing. What else is tiled on the workspace goes together, as it is, to the next free one. No
window is ever closed. Opened again, it finds its windows in place and starts what has gone.

Videos play in "tiles", mpv windows of our own (see hyprlayout-tile.lua), and a slot with nothing in
it is a tile too: click it to choose what goes there, or drop a file onto any tile to play it. Only
those need mpv.

  hyprlayout.py                     menu (the shell's search, else fuzzel): load a saved layout
                                    or save this workspace (a saved one's row has
                                    buttons to rename or delete it);
                                    on a tile, choose what goes in it
  hyprlayout.py layouts [ID]        every layout (or one) as JSON: its slots, where each goes and
                                    what opening it would do (see told()). Changes nothing
  hyprlayout.py open ID [-w WS]     open ready:NAME or saved:NAME, without questions
  hyprlayout.py keep ID NAME        save it as the user's own NAME, and say so as JSON (see cmd_keep())
        --replace                   in place of the one of that name, which it otherwise leaves and refuses
        --fill JSON                 of these three: other contents for some slots, by number,
                                    {"2": {"kind": "app", "app": "org.kde.kate"}} (see KINDS)
  hyprlayout.py videos              look for the videos on this PC and answer each line of words with those called so, as
                                    JSON, and again as each folder is done (see cmd_videos())
  hyprlayout.py save NAME [-w WS]   save the tiled windows of WS (default: active workspace), and say so as JSON
        --replace                   in place of the one of that name, which it otherwise leaves and refuses
  hyprlayout.py rename NAME NEW     give it another name, and say so as JSON
  hyprlayout.py load NAME [-w WS]   open the saved NAME, asking what fills it: what was saved, files
                                    (one per slot, in order; extras queue in the last), a folder's
                                    videos, or nothing
                                    WS is Hyprland's id: 11 is the second screen's 1
        --saved                     fill every slot with what was there when saved, no questions
        --empty                     only build the empty slots
  hyprlayout.py fill [--pid PID]    choose what goes in a tile (default: the focused window)
  hyprlayout.py resume              go through the empty slots of the active workspace again
  hyprlayout.py list | show NAME | delete NAME
"""
import argparse
import collections
import contextlib
import fcntl
import functools
import itertools
import json
import os
import queue
import random
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from pathlib import Path

LAYOUT_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hyprlayout"
STATE_FILE = LAYOUT_DIR / ".state.json"
LOCK_FILE = LAYOUT_DIR / ".lock"
SOCK_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "hyprlayout"
TILE_SCRIPT = Path(os.path.abspath(__file__)).with_name("hyprlayout-tile.lua")
VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg",
             ".ts", ".m2ts", ".ogv", ".3gp", ".gif"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}  # mpv shows these too
FILM_EXT = VIDEO_EXT - {".gif", ".ts"}  # in a search by name: a drive with code on it has thousands of .ts
SLOT_CLASS = "hyprlayout-slot"
SLOT_TITLE = re.compile(r"Slot (\d+)/(\d+)(?: · (.*))?$")
SLOT_BG = "#1e1e2e"
STAGE = "special:hyprlayout"  # where windows wait, unseen, within one arrange()
WINDOW_TIMEOUT = 20.0
TOL = 3  # px slack when looking for a straight cut between windows
QS = ["qs", "-c", os.environ.get("qsConfig", "ii")]
JELLYFIN = "jellyfin-mpv-shim"  # its player: the program, and the end of its window's class
FILM_TIMEOUT = 60.0  # longer than jellyfin_player.py tries for, so it has said why by then
LOOK_LEVELS, LOOK_ENTRIES, LOOK_SECONDS = 6, 50_000, 10.0  # how far a search for videos goes in each folder
LOOK_SHOWN = 8  # the videos of a folder a search gives: as many as Jellyfin's gives
DISK_TIMEOUT = 5.0  # for a program that asks the disks, which can wait for a broken one for good
ANSWER_TIMEOUT = 4.0  # for Hyprland. Under hyprctl's own 5, which ends in an error for no person
DEFAULT_APP_TIMEOUT = 8.0  # for what says a default app: a slow system takes over 4
SHELL_TIMEOUT = 15.0  # for the shell to say anything at all


# ---------------------------------------------------------------- hyprland

class Unanswered(RuntimeError):
    pass


def hyprctl(*args, **more):
    try:
        return subprocess.run(["hyprctl", *args], capture_output=True, text=True, timeout=ANSWER_TIMEOUT, **more).stdout
    except subprocess.TimeoutExpired:
        raise Unanswered("Hyprland didn't answer, so this stopped where it was. Try again: a layout opened again "
                         "keeps the windows already in place") from None


def hypr_json(*args):
    return json.loads(hyprctl("-j", *args, check=True))


def lua(code):
    out = hyprctl("eval", code).strip()
    if out != "ok":
        raise RuntimeError(f"hyprctl eval failed: {out}\n  code: {code}")


def dispatch(expr):
    lua(f"hl.dispatch({expr})")


def focus_window(addr):
    dispatch(f'hl.dsp.focus({{ window = "address:{addr}" }})')
    for _ in range(40):
        if hypr_json("activewindow").get("address") == addr:
            return
        time.sleep(0.025)
    raise RuntimeError(f"could not focus window {addr}")


def focus_workspace(ws):
    dispatch(f'hl.dsp.focus({{ workspace = "{ws}" }})')


def layoutmsg(msg):
    dispatch(f'hl.dsp.layout("{msg}")')


def all_clients():
    return [c for c in hypr_json("clients") if c["mapped"]]


def clients_on(ws_id):
    return [c for c in all_clients() if c["workspace"].get("id") == ws_id]


def units(clients):
    """One window for each group, whose windows share a place and move together, and every other."""
    seen, out = set(), []
    for c in clients:
        if c["address"] not in seen:
            seen.update(c.get("grouped") or [c["address"]])
            out.append(c)
    return out


def wait_new_window(ws_id, known, timeout=WINDOW_TIMEOUT, pid=None, stop=None, fits=lambda c: True):
    """The new window on ws_id, or None after timeout, or as soon as stop() (if given) is true.
    One that doesn't fit isn't it."""
    end = time.time() + timeout
    while time.time() < end:
        for c in clients_on(ws_id):
            if c["address"] not in known and (pid is None or c["pid"] == pid) and fits(c):
                time.sleep(0.05)  # let the layout settle
                return c
        if stop and stop():
            return None
        time.sleep(0.05)
    return None


def left(ws_id):
    """A new window opens on the workspace in view: true once the user went to another."""
    return hypr_json("activeworkspace")["id"] != ws_id


def screen_workspaces():
    """Each screen's first and last workspace (hypr/custom/workspaces.lua)."""
    file = Path(os.environ.get("XDG_RUNTIME_DIR", ""), "hypr", os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", ""),
                "workspace-screens")
    lines = [line.split("\t") for line in file.read_text().splitlines()] if file.is_file() else []
    return [(int(first), int(last)) for kind, first, last, *_ in lines if kind == "on"]


def number(ws_id):
    """What the bar calls this workspace: a second screen's 11 is its 1."""
    return next((ws_id - first + 1 for first, last in screen_workspaces() if first <= ws_id <= last), ws_id)


def free_workspace(ws_id):
    """The next workspace of ws_id's screen that isn't there yet, or one past every screen's."""
    taken = {w["id"] for w in hypr_json("workspaces") if w.get("id")}
    screens = screen_workspaces()
    first, last = next((s for s in screens if s[0] <= ws_id <= s[1]), (1, sys.maxsize))
    return next((n for n in itertools.chain(range(max(ws_id + 1, first), last + 1), range(first, ws_id)) if n not in taken),
                max(taken.union(last for _, last in screens)) + 1)


def notify(msg, urgent=False, title=None):
    print(msg, file=sys.stderr)
    subprocess.run(["notify-send", "-a", "hyprlayout", *(["-u", "critical"] if urgent else []),
                    title if title else "Layout", msg], check=False)


# ---------------------------------------------------------------- save

def proc_info(pid):
    try:
        cmd = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        cmd = [a.decode(errors="replace") for a in cmd if a]
        cwd = os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        return None, None
    return cmd, cwd


def build_tree(rects):
    """Recover the binary split tree from window rectangles (dwindle only
    makes straight cuts through the whole box, so one always exists)."""
    if len(rects) == 1:
        return rects[0]
    x0 = min(r["x"] for r in rects); x1 = max(r["x"] + r["w"] for r in rects)
    y0 = min(r["y"] for r in rects); y1 = max(r["y"] + r["h"] for r in rects)
    axes = ["v", "h"] if (x1 - x0) >= (y1 - y0) else ["h", "v"]
    for axis in axes:
        s, e, lo, hi = (("x", "w", x0, x1) if axis == "v" else ("y", "h", y0, y1))
        best = None
        for cut in sorted({r[s] for r in rects}):
            a = [r for r in rects if r[s] + r[e] <= cut + TOL]
            b = [r for r in rects if r[s] >= cut - TOL]
            if not a or not b or len(a) + len(b) != len(rects):
                continue
            mid = (max(r[s] + r[e] for r in a) + min(r[s] for r in b)) / 2
            # prefer the cut closest to the middle, like dwindle usually makes
            score = abs(mid - (lo + hi) / 2)
            if best is None or score < best[0]:
                best = (score, mid, a, b)
        if best:
            _, mid, a, b = best
            ratio = max(0.1, min(1.9, 2 * (mid - lo) / (hi - lo)))
            return {"split": axis, "ratio": round(ratio, 4),
                    "a": build_tree(a), "b": build_tree(b)}
    raise RuntimeError("windows don't form a tiling layout (overlapping or floating?)")


def leaves(node):
    if "split" in node:
        return leaves(node["a"]) + leaves(node["b"])
    return [node]


def as_saved(c):
    """What a layout's file keeps of a window, to have it again."""
    cls, (cmd, cwd) = c["class"], proc_info(c["pid"])
    if is_jellyfin(c):  # its command says nothing of what it plays
        return {"kind": "film", "class": cls, **jellyfin_plays(c)}
    if cls == SLOT_CLASS:
        # an empty slot saves as empty, a tile as the files it plays
        files = None if parse_slot_title(c["title"]) else tile_files(c["pid"])
        cls, cmd, cwd = ("mpv", mpv_cmd(files), None) if files else (cls, None, cwd)
    leaf = {"class": cls, "title": c["title"], "cmd": cmd, "cwd": cwd}
    monitor = next((m for m, (name, _) in MONITORS.items() if name == cls), None)
    if monitor:  # its terminal may share a process with others, so cmd isn't its own
        leaf.update(kind="monitor", monitor=monitor)
    return with_drives(leaf)


def with_drives(leaf):
    """With the drive each of its files is on, so loading finds it if the drive mounts elsewhere."""
    drives_used = {d[1]: d[0] for d in map(drive_of, leaf_files(leaf)) if d}
    return {**leaf, "drives": drives_used} if drives_used else leaf


def tiled(clients, ws_id):
    """What saving a workspace keeps: its tiled windows, one for each group."""
    return [c for c in units(clients) if c["workspace"].get("id") == ws_id and not c["floating"] and not c.get("fullscreen")]


def tree_of(windows, about):
    """The split tree of some tiled windows, its slots numbered, with about(window) in each."""
    tree = build_tree([{"x": c["at"][0], "y": c["at"][1], "w": c["size"][0], "h": c["size"][1], **about(c)} for c in windows])
    for i, leaf in enumerate(leaves(tree), 1):
        leaf["slot"] = i
    return tree


def save_workspace(name, ws, replace):
    """None once it is saved, or why it isn't (see outcome())."""
    ws_id = ws if ws is not None else hypr_json("activeworkspace")["id"]
    windows = tiled(all_clients(), ws_id)
    if not name or not windows:
        return "no_windows" if name else "no_name"
    mon = next(m for m in hypr_json("monitors") if m["id"] == windows[0]["monitor"])
    tree = tree_of(windows, as_saved)
    for leaf in leaves(tree):
        leaf.update(x=leaf["x"] - mon["x"], y=leaf["y"] - mon["y"])
    return None if write_layout(name, ws_id, mon, tree, replace) else "exists"


def outcome(name, why):
    """Say as JSON whether a layout was kept, for the chooser, and give the exit code: {"kept": true, "id", "name"}, the
    name as its file has it, or {"kept": false, "why", "name"}: `exists` (replace says to have it anyway), `no_name`,
    `no_windows` (to save) or `window_closed` (one chosen for a slot)."""
    print(json.dumps({"kept": False, "why": why, "name": name} if why else {"kept": True, "id": f"saved:{name}", "name": name},
                     ensure_ascii=False))
    return 1 if why else 0


def write_layout(name, ws_id, mon, tree, replace=True):
    """False, and nothing written, if there is one of that name and it isn't to be replaced."""
    return write_file(name, {"name": name, "saved": time.strftime("%Y-%m-%d %H:%M"), "workspace": ws_id,
                             "monitor": {"name": mon["name"], "width": mon["width"], "height": mon["height"]},
                             "slots": len(leaves(tree)), "tree": tree}, replace)


def write_file(name, data, replace):
    LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
    handle, part = tempfile.mkstemp(".part", ".", LAYOUT_DIR)
    with open(handle, "w") as f:
        f.write(json.dumps(data, indent=1))
    try:
        (os.replace if replace else os.link)(part, LAYOUT_DIR / f"{name}.json")  # a link never replaces
        return True
    except FileExistsError:
        return False
    finally:
        Path(part).unlink(missing_ok=True)


def rename_layout(name, new):
    """None once it has the new name, or why it hasn't (see outcome())."""
    file = saved_file(name)
    if not new:
        return "no_name"
    if new != name:
        data = json.loads(file.read_text())
        if not write_file(new, {**data, "name": new}, False):
            return "exists"
        file.unlink()
    return None


# ---------------------------------------------------------------- load

def spawn(cmd, cwd=None, env=None, stdout=subprocess.DEVNULL):
    return subprocess.Popen(cmd, cwd=cwd if cwd and os.path.isdir(cwd) else None, env=env,
                            stdin=subprocess.DEVNULL, stdout=stdout,
                            stderr=subprocess.DEVNULL, start_new_session=True)


def slot_title(n, total, name):
    return f"Slot {n}/{total}" + (f" · {name}" if name else "")


def parse_slot_title(title):
    """(slot, total, layout name or None) from a slot window's title, or None."""
    m = SLOT_TITLE.match(title)
    return (int(m[1]), int(m[2]), m[3] or None) if m else None


def find_slots(clients):
    """The empty slots among clients, found again from their windows:
    slot number -> {"addr", "pid", "total", "name"}."""
    slots = {}
    for c in clients:
        t = parse_slot_title(c["title"]) if c["class"] == SLOT_CLASS else None
        if t:
            slots[t[0]] = {"addr": c["address"], "pid": c["pid"], "total": t[1], "name": t[2]}
    return slots


def slots_on(ws_id):
    return find_slots(clients_on(ws_id))


def close_slot(s):
    """Close a slot's window and wait until it's gone: the next window to open can be given its address."""
    try:
        os.kill(s["pid"], signal.SIGTERM)
    except ProcessLookupError:
        pass
    end = time.time() + 2
    while time.time() < end and any(c["address"] == s["addr"] for c in all_clients()):
        time.sleep(0.02)


def placeholder_src(n):
    return (f"av://lavfi:color=c={SLOT_BG.replace('#', '0x')}:s=640x360:d=0.1,"
            f"drawtext=text='{n}':fontsize=160:fontcolor=0x6c7086:x=(w-tw)/2:y=(h-th)/2")


def tile_cmd(n, total, name, files=None):
    """argv and environment for slot n's mpv: the numbered placeholder, or files
    straight away. hyprlayout-tile.lua reads the environment."""
    SOCK_DIR.mkdir(parents=True, exist_ok=True)
    sock = SOCK_DIR / f"tile-{os.getpid()}-{n}-{time.time_ns()}.sock"
    env = dict(os.environ, HYPRLAYOUT_SLOT_TITLE=slot_title(n, total, name),
               HYPRLAYOUT_PLACEHOLDER=placeholder_src(n), HYPRLAYOUT_SOCK=str(sock),
               HYPRLAYOUT_FILL=json.dumps([sys.executable, os.path.abspath(__file__), "fill"]))
    # opengl: vulkan init costs ~1.5s per window here
    argv = ["mpv", f"--wayland-app-id={SLOT_CLASS}", "--vo=gpu", "--gpu-api=opengl",
            "--load-scripts=no", *tile_scripts(), f"--script={TILE_SCRIPT}", "--script-opts=osc-visibility=never",
            f"--input-ipc-server={sock}", "--force-window=yes", "--idle=yes",
            "--background=color", f"--background-color={SLOT_BG}", "--shuffle",
            "--", *(files or [placeholder_src(n)])]
    return argv, env


def tile_scripts():
    """The user's own mpv scripts (like, cut...) as --script options, for a tile that loads none by
    itself: it leaves out the MPRIS plugin (mpv-mpris, in /etc/mpv/scripts or here), which would put
    every tile on the bar's media pill and the desktop's media keys, by its file name."""
    home = Path(os.environ.get("MPV_HOME") or Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "mpv")
    folder = home / "scripts"
    if not folder.is_dir():
        return []
    return [f"--script={path}" for path in sorted(folder.iterdir())
            if not path.name.startswith(".") and "mpris" not in path.name.lower()]


def tile_env(pid):
    """The HYPRLAYOUT_* variables a tile was started with ({} for any other window)."""
    try:
        raw = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
    except OSError:
        return {}
    pairs = (v.decode(errors="replace").partition("=") for v in raw)
    return {k: v for k, _, v in pairs if k.startswith("HYPRLAYOUT_")}


def mpv_ipc(sock, *command):
    """Run one command on an mpv's IPC socket and return its data."""
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(2)
        conn.connect(sock)
        conn.sendall(json.dumps({"command": list(command), "request_id": 1}).encode() + b"\n")
        buf = b""
        while True:
            chunk = conn.recv(65536)
            if not chunk:
                raise RuntimeError("mpv closed its socket")
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                msg = json.loads(line)  # events come through too
                if msg.get("request_id") == 1:
                    if msg.get("error") != "success":
                        raise RuntimeError(f"mpv: {' '.join(map(str, command))}: {msg.get('error')}")
                    return msg.get("data")


def tile_files(pid):
    """What a tile is playing, or None (an empty slot, or a slot from before tiles)."""
    sock = tile_env(pid).get("HYPRLAYOUT_SOCK")
    try:
        playlist = mpv_ipc(sock, "get_property", "playlist") if sock else []
    except (OSError, RuntimeError, ValueError):
        return None
    files = [e["filename"] for e in playlist if not e["filename"].startswith("av://lavfi:")]
    return files or None


def play_in(ws_id, slot, s, paths):
    """Open paths in the tile's own player. A slot from before tiles has no
    socket, so a new mpv takes its place instead."""
    sock = tile_env(s["pid"]).get("HYPRLAYOUT_SOCK")
    if not sock:
        return fill_slot(ws_id, slot, s, mpv_cmd(paths))
    paths = random.sample(paths, len(paths))  # --shuffle covers only the files a tile starts with
    mpv_ipc(sock, "loadfile", paths[0], "replace")
    for p in paths[1:]:
        mpv_ipc(sock, "loadfile", p, "append")
    return True


def empty_tile(s):
    sock = tile_env(s["pid"]).get("HYPRLAYOUT_SOCK")
    if sock:
        mpv_ipc(sock, "script-message", "hyprlayout-empty")


def tile_slot(c):
    """(slot, total, layout name) of a tile window, empty or playing, or None."""
    if not c or c.get("class") != SLOT_CLASS:
        return None
    return (parse_slot_title(c["title"])
            or parse_slot_title(tile_env(c["pid"]).get("HYPRLAYOUT_SLOT_TITLE", "")))


def spread(paths, n):
    """One path per slot in order; extras queue in the last slot."""
    plan = {i + 1: [p] for i, p in enumerate(paths[:n])}
    if len(paths) > n:
        plan[n] += paths[n:]
    return plan


def natural_key(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def folder_videos(folder):
    """The videos directly in folder, newest first (as the file picker sorts), by name (2 before
    10) between ones changed at the same time."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    paths = [os.path.join(folder, f) for f in sorted(names, key=natural_key)
             if os.path.splitext(f)[1].lower() in VIDEO_EXT
             and os.path.isfile(os.path.join(folder, f))]
    return sorted(paths, key=lambda p: -os.path.getmtime(p))


ASKING = "Already asking about a layout's slots. Answer or Esc that first."


def take_lock(wait):
    """Only one run asks about slots at a time. Returns the held lock file, or
    None if another run still holds it after `wait` seconds."""
    LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
    f = open(LOCK_FILE, "a+")  # not "w": that would wipe what the holder says it's doing
    end = time.time() + wait
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            set_busy(f, ASKING)
            return f
        except BlockingIOError:
            if time.time() >= end:
                f.close()
                return None
            time.sleep(0.05)


def set_busy(lock, doing):
    """Say in the lock file what its holder is doing, for a run it turns away."""
    lock.seek(0)
    lock.truncate()
    lock.write(doing)
    lock.flush()


def busy_message():
    """What the run holding the lock is doing."""
    try:
        return LOCK_FILE.read_text().strip() or ASKING
    except OSError:
        return ASKING


# ---------------------------------------------------------------- apps

ROLES = {"editor": "codeEditor", "browser": "browser", "terminal": "terminal"}  # each one's variable in hypr/hyprland/variables.lua
SHARED = {"", "env", "sh", "bash", "flatpak", "python", "java", "electron", "gio"}  # programs that don't tell an app from another
# How each terminal is told its window's class, and what comes before the command it runs
TERMINALS = {"kitty": (["--class", "{}"], []), "foot": (["--app-id", "{}"], []), "alacritty": (["--class", "{}"], ["-e"]),
             "wezterm": (["start", "--class", "{}"], ["--"]), "xterm": (["-class", "{}"], ["-e"]),
             "uxterm": (["-class", "{}"], ["-e"]), "kgx": ([], ["--"])}
MONITORS = {"pc": ("btop", "btop"), "server": ("hyprlayout-server", None), "sound": ("cava", "cava")}  # window class, program
# What the server's command said stays to read once it ends, in a shell
STAY_OPEN = 'eval "$1"; printf "\\n"; exec "${SHELL:-sh}"'


@dataclass(frozen=True)
class App:
    """An app a slot can hold: its name and icon, the classes its windows can have (lower case) and how it starts.
    `proof` is how a window that opens is known to be the one started (see Start.is_it):
      class    it has a class that only it has
      either   it is of the app, or of what was started
      process  the app has other windows that aren't what was asked for, so only what was started counts"""
    name: str
    icon: str
    classes: frozenset
    start: list
    argv: list = field(default_factory=list)  # the program itself, where `start` goes through a shell
    proof: str = "either"
    film: dict = None  # what it is started to play, where `start` is jellyfin_player.py, which says how it went


@functools.lru_cache(maxsize=None)
def desktop_entries():
    """Every installed app's .desktop file by its id, the user's own over the system's."""
    found = {}
    data = [os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share",
            *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]
    for base in (Path(d, "applications") for d in data):
        for path in sorted(base.rglob("*.desktop")) if base.is_dir() else []:
            name = "-".join(path.relative_to(base).with_suffix("").parts)
            try:
                text = path.read_text(errors="replace")
            except OSError:
                continue
            section = re.search(r"^\[Desktop Entry\]\s*$(.*?)(?=^\[|\Z)", text, re.M | re.S)
            if name not in found and section:
                found[name] = {**dict(re.findall(r"^([\w-]+)[ \t]*=[ \t]*(.*?)[ \t]*$", section[1], re.M)), "file": str(path)}
    return found


def words(command):
    try:
        return shlex.split(command)
    except ValueError:  # an unclosed quote
        return []


def program(argv):
    """The program a command runs, past env and its variables."""
    return next((os.path.basename(w) for w in argv if "=" not in w and os.path.basename(w) != "env"), "")


def tells(name):
    """Whether a program's name says which app it is (python3 doesn't)."""
    return name.rstrip("0123456789.") not in SHARED


def entry_argv(entry):
    return [w for w in words(entry.get("Exec", "")) if not re.fullmatch(r"%[a-zA-Z]", w)]


def entry_classes(name, entry):
    """What the app's windows can have as class, the surest first."""
    return [c.lower() for c in (entry.get("StartupWMClass", ""), name, program(entry_argv(entry))) if tells(c)]


@functools.lru_cache(maxsize=None)
def entry_of_class(cls):
    """The id of the app whose windows have this class, or None."""
    fits = [(entry.get("NoDisplay") == "true", entry_classes(name, entry).index(cls.lower()), name)
            for name, entry in desktop_entries().items() if cls.lower() in entry_classes(name, entry)]
    return min(fits)[2] if fits else None


def entry_of_command(argv):
    """The id of the app a command starts, or None."""
    runs = program(argv)
    fits = [(name != runs, len(name), name) for name, entry in desktop_entries().items() if entry.get("NoDisplay") != "true"
            and (name in argv or tells(runs) and program(entry_argv(entry)) == runs)]
    return min(fits)[2] if fits else None


def installed_app(name):
    """The app with this .desktop id, or None if it isn't installed."""
    entry = desktop_entries().get(name)
    argv = entry_argv(entry) if entry else []
    if not argv or not shutil.which(argv[0]):
        return None
    if entry.get("Terminal") == "true":
        return in_terminal(entry.get("Name", name), argv, program(argv), entry.get("Icon", ""))
    return App(entry.get("Name", name), entry.get("Icon", ""), frozenset(entry_classes(name, entry)),
               ["gio", "launch", entry["file"]])


def in_terminal(name, argv, cls, icon=""):
    """A program in the default terminal, its window known again by a class of its own where the terminal can give it
    one; None without a terminal."""
    terminal = default_app("terminal")
    if not terminal:
        return None
    named, runs = TERMINALS.get(program(terminal.argv), ([], ["-e"]))
    return App(name, icon, frozenset([cls.lower()]) if named else terminal.classes,
               [*terminal.argv, *(w.format(cls) for w in named), *runs, *argv], proof="class" if named else "process")


@functools.lru_cache(maxsize=None)
def app_variables():
    """What Hyprland's config has as each default app, the user's own choice included."""
    SOCK_DIR.mkdir(parents=True, exist_ok=True)
    path = SOCK_DIR / f"apps-{os.getpid()}"
    lua(f'local f = io.open("{path}", "w") '
        + " ".join(f'f:write(tostring({variable} or ""), "\\0")' for variable in ROLES.values()) + " f:close()")
    try:
        return dict(zip(ROLES, path.read_text().split("\0")))
    finally:
        path.unlink(missing_ok=True)


def which_app(value):
    """What a default app's variable would start: a .desktop file or a command; None if nothing it names is installed, or
    if that can't be told. `timeout` ends what the scripts started too, which would hold the answer's pipe open."""
    if "launch_first_available.sh" in value or "launch_default.sh" in value:
        said = subprocess.run(["timeout", "-k", "1", str(DEFAULT_APP_TIMEOUT), "sh", "-c", value], env={**os.environ, "LAUNCH_SAY": "1"},
                              capture_output=True, text=True)
        if said.returncode in (124, 137):  # it ran out, and had to be killed
            notify("Couldn't find out a default app, as the system didn't answer. Its slot is left out")
            return None
        return said.stdout.strip() or None
    for command in value.split("||"):
        run = next((w for w in words(command) if "=" not in w), "")
        if run and shutil.which(os.path.expanduser(run)):
            return command.strip()
    return None


@functools.lru_cache(maxsize=None)
def default_app(role):
    """The user's editor, browser or terminal, or None if they have none."""
    value = app_variables()[role]
    said = which_app(value)
    if not said:
        return None
    inside = re.match(r"command -v (\S+) && ", said)
    if inside:  # an editor that runs in a terminal
        return in_terminal(inside[1], [inside[1]], inside[1])
    argv = [os.path.expanduser(w) for w in words(said)]
    if role != "terminal" and program(argv) in TERMINALS:  # `kitty nvim`, which isn't any kitty window
        runs = next((i for i, w in enumerate(argv) if i and not w.startswith("-") and shutil.which(w)), None)
        return in_terminal(program(argv[runs:]), argv[runs:], program(argv[runs:])) if runs else None
    name = (next((n for n, e in desktop_entries().items() if e["file"] == said), None) if said.endswith(".desktop")
            else entry_of_command(argv))
    entry = desktop_entries().get(name, {})
    return App(entry.get("Name") or program(argv), entry.get("Icon") or program(argv),
               frozenset(entry_classes(name, entry) if entry else [program(argv).lower()]), ["sh", "-c", value], argv)


def window_app(c):
    """An open window's app: its .desktop id (None if it has none), name and icon."""
    name = entry_of_class(c["class"]) or entry_of_class(c.get("initialClass") or c["class"])
    entry = desktop_entries().get(name, {})
    return name, entry.get("Name") or c["class"], entry.get("Icon") or c["class"]


def classes_of(c):
    return {c["class"].lower(), c.get("initialClass", "").lower()} - {""}


def is_terminal(c):
    kinds = desktop_entries().get(window_app(c)[0], {}).get("Categories", "").split(";")
    return "TerminalEmulator" in kinds or c["class"].lower() in TERMINALS


def plays_films(c):
    kinds = desktop_entries().get(window_app(c)[0], {}).get("Categories", "").split(";")
    return c["class"] == "mpv" or "Video" in kinds and "Player" in kinds


def shell_setting(*keys):
    """One of the shell's settings (fork.json), or "" while it has never been set."""
    path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "illogical-impulse/fork.json"
    try:
        return str(functools.reduce(lambda settings, key: settings[key], keys, json.loads(path.read_text()))).strip()
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def server_command():
    """The command of the user's own that says how their server is."""
    return shell_setting("layouts", "serverCommand")


def is_jellyfin(c):
    return any(cls.endswith(JELLYFIN) for cls in classes_of(c))


def play_command(film, *more):
    """The shell's own way to play something of Jellyfin's. The address is read each time: a layout's file never has it."""
    script = Path(os.path.abspath(__file__)).parents[3] / "quickshell" / QS[-1] / "scripts/homeserver/jellyfin_player.py"
    return [sys.executable, str(script), shell_setting("bar", "jellyfin", "url"), film["item"], *more]


def kept_of(film):
    """What a layout keeps of a film or series of Jellyfin's. The year is a film's, for its window says it."""
    return {key: film[key] for key in ("item", "title", "series", "year") if film.get(key)}


def titled(c, film):
    """Whether Jellyfin's window says it has this film or series: "Name (1977) - ...", or "Name - ..." if Jellyfin has no year
    for it, or "Name - s1e02 - ..."."""
    episode = re.match(rf"{re.escape(film['title'])} - s\d+e\d+ - ", c["title"])
    if film.get("series") or episode:
        return bool(film.get("series") and episode)
    return c["title"].startswith(f"{film['title']} ({film['year']})" if film.get("year") else f"{film['title']} - ")


def jellyfin_plays(c):
    """What jellyfin_player.py had Jellyfin's window play, for a layout to keep, or {} if it has something else by now."""
    try:
        film = json.loads(Path(os.environ["XDG_RUNTIME_DIR"], JELLYFIN, "playing").read_text())
    except (KeyError, OSError, ValueError):
        return {}
    return kept_of(film) if titled(c, film) else {}


def shows(c, film):
    """Whether Jellyfin's window is known to have this film or series. Two can have one title, so if the shell didn't have it
    play what it has, only a title with the film's year tells."""
    known = jellyfin_plays(c)
    return known["item"] == film["item"] if known else bool(film.get("year")) and titled(c, film)


def unplayed(film, said):
    """Tell the user why jellyfin_player.py didn't play a film, by its answer. False if it did. If they asked for something
    else since, there is nothing to tell. One that is no longer there isn't the last film either, or that would fail each time."""
    try:
        answer = json.loads(said)
    except ValueError:
        answer = {"state": "failed", "error": "jellyfin_player.py gave no answer"}
    if answer["state"] == "ok":
        return False
    state = load_state()
    if answer["state"] == "gone" and state.get("last_film") == film:
        save_state({**state, "last_film": []})
    if answer["state"] != "overtaken":
        notify(answer["error"], urgent=True, title=f"Couldn't play {film['title']}")
    return True


def play_there(film):
    """Jellyfin's window, which is open, plays this film unless it does already."""
    try:
        said = subprocess.run(play_command(film, "--unless-playing"), capture_output=True, text=True, timeout=FILM_TIMEOUT).stdout
    except subprocess.TimeoutExpired:
        said = ""
    unplayed(film, said)


def process(pid):
    """(its parent, its session, when it started) of a running process, or None."""
    try:
        said = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
    except OSError:
        return None
    return None if said[0] == "Z" else (int(said[1]), int(said[3]), int(said[19]))


def programs(pid):
    """What a process is called, by its command and by its file, if that tells an app."""
    try:
        runs = os.path.basename(os.readlink(f"/proc/{pid}/exe"))
    except OSError:
        runs = ""
    return {name.lower() for name in (program(proc_info(pid)[0] or []), runs) if tells(name)}


class Start:
    """An app being started, until its window opens."""

    def __init__(self, app, cwd=None):
        self.app, self.ran = app, set()  # ran: the programs seen in it, for a wrapper that hands over to one
        mark = uuid.uuid4().hex
        self.mark = f"HYPRLAYOUT_STARTED={mark}".encode()  # what it starts inherits it, also out of its session
        self.p = spawn(app.start, cwd, {**os.environ, "HYPRLAYOUT_STARTED": mark}, **({"stdout": subprocess.PIPE} if app.film else {}))
        self.since = (process(self.p.pid) or (0, 0, 0))[2]

    def running(self):
        """The processes that came of it and still run, and their parents: a terminal that runs already is the parent of
        the command handed to it."""
        found = {self.p.pid} if self.p.poll() is None else set()  # asked, as /proc has moments without its session
        for pid in filter(str.isdigit, os.listdir("/proc")):
            parent, session, began = process(pid) or (0, None, -1)
            if began < self.since:
                continue
            try:
                ours = session == self.p.pid or self.mark in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
            except OSError:  # another user's, or it ended
                continue
            if ours:
                found |= {int(pid), parent}
                self.ran |= programs(pid)
        return found

    def is_it(self, c):
        """Whether a new window is the one started. An app that runs already may open it instead of the process started,
        which then ends."""
        if self.app.film:
            return is_jellyfin(c)
        of_app = bool(self.app.classes & classes_of(c))
        if self.app.proof == "class":
            return of_app
        running = self.running()
        if c["pid"] in running or of_app and self.app.proof == "either":
            return True
        return not running and (of_app or self.app.proof == "either" and bool(self.ran & (programs(c["pid"]) | classes_of(c))))

    def failed(self):
        return not self.running() and self.p.returncode != 0

    def window(self, ws_id, known, floats=False):
        """Its window on ws_id, or None: it failed, it took too long or the user left. Any other that opens is left alone,
        and so is one that floats (a splash, a question) unless `floats`."""
        return wait_new_window(ws_id, known, FILM_TIMEOUT if self.app.film else WINDOW_TIMEOUT,
                               fits=lambda c: (floats or not c["floating"]) and self.is_it(c),
                               stop=lambda: self.failed() or left(ws_id))

    def said_why(self):
        """Whether the user has been told why no window came, which only Jellyfin's player says."""
        return self.app.film and self.p.poll() is not None and unplayed(self.app.film, self.p.stdout.read())


# ---------------------------------------------------------------- what goes in each slot

def split(axis, ratio, a, b):
    return {"split": axis, "ratio": ratio, "a": a, "b": b}


# The ready-made layouts. A ratio is dwindle's: 1 cuts in the middle, 1.2 gives the first half 60%
READY = {
    "work": {"name": "Work", "tree": split("v", 1.2, {"slot": 1, "kind": "app", "app": "editor"}, split(
        "h", 1.0, {"slot": 2, "kind": "app", "app": "browser"}, {"slot": 3, "kind": "app", "app": "terminal"}))},
    "film": {"name": "Film", "tree": split("v", 1.5, {"slot": 1, "kind": "film"}, {"slot": 2, "kind": "app", "app": "browser"})},
    "halves": {"name": "Halves", "tree": split("v", 1.0, {"slot": 1, "kind": "recent"}, {"slot": 2, "kind": "recent"})},
    "monitor": {"name": "Monitor", "tree": split("h", 1.2, split(
        "v", 1.0, {"slot": 1, "kind": "monitor", "monitor": "pc"}, {"slot": 2, "kind": "monitor", "monitor": "server"}),
        {"slot": 3, "kind": "monitor", "monitor": "sound"})},
}


READY_NAMES = {"film": "Film", "recent": "Last window"}


@dataclass
class Slot:
    """What a slot gets. `does` is one of
      stays    its window is on the workspace already
      moves    its window is on another one
      starts   nothing open fits, so it starts
      asks     a film has to be chosen first
      missing  nothing to put there: the slot is left out. `why`: not_installed, no_command, no_window, not_found
               (its videos, which can also be the `why` of a tile that starts empty), and Jellyfin's (see in_jellyfin()):
               no_jellyfin, one_player, set_aside
    Jellyfin's window stays or moves with `changes` as its `why` if it has something else to play there."""
    does: str
    why: str = ""
    name: str = ""
    icon: str = ""
    window: dict = None
    app: App = None
    cwd: str = None
    files: list = None
    film: dict = None  # what Jellyfin's player has to play in it: its `item`, `title` and whether it is a `series`
    tile: bool = False  # starts as a tile, with its files or empty


class Desk:
    """The open windows, for a layout's slots to take, each once."""

    def __init__(self, ws_id, clients, name, total):
        self.ws_id, self.name, self.total, self.taken = ws_id, name, total, set()
        self.jellyfin = [c for c in clients if is_jellyfin(c)]  # its player's window, wherever it is
        self.jellyfin_starts = False  # for one of the slots
        self.titles = set()  # (class, title) of the layout's saved windows, each for its own slot
        # Not one in a scratchpad or pinned over every workspace: it was put there to be out of the tiling
        self.windows = sorted((c for c in clients if not c.get("pinned")
                               and not str(c["workspace"].get("name", "")).startswith("special:")),
                              key=lambda c: c.get("focusHistoryID", 0))

    def here(self, c):
        return c["workspace"].get("id") == self.ws_id

    def take(self, fits, rank=None):
        """The best window that fits, as a Slot, or None: a tiled one before a floating one, one on the workspace before
        the rest, then the last used. `rank` comes before all that."""
        free = [c for c in self.windows if c["address"] not in self.taken and fits(c)]
        if not free:
            return None
        best = min(free, key=lambda c: (rank(c) if rank else 0, c["floating"], not self.here(c)))
        return self.have(best)

    def have(self, c):
        self.taken.update(c.get("grouped") or [], [c["address"]])  # a group moves whole
        return Slot("stays" if self.here(c) else "moves", window=c)

    def app(self, app, fits=None, rank=None):
        """The app's window, if one fits (any of its own, unless it has others that aren't what was asked for), or its start."""
        if not app:
            return Slot("missing", "not_installed")
        fits = fits or (lambda c: app.proof != "process" and app.classes & classes_of(c))
        slot = self.take(fits, rank) or Slot("starts")
        slot.name, slot.icon, slot.app = app.name, app.icon, app
        return slot

    def others(self):
        """The windows that leave with the workspace as the layout takes their place: all but the layout's, if any is tiled."""
        rest = [c for c in units(self.windows) if self.here(c) and c["address"] not in self.taken]
        return rest if any(not c["floating"] for c in rest) else []


def a_window(desk, spec):
    return desk.take(lambda c: c["address"] == spec["window"]) or Slot("missing", "no_window")


def a_tile(desk, spec):
    """A video or an empty slot, in the tile it is in already if the layout is open."""
    files = spec.get("files")

    def same(c):
        return tile_slot(c) == (spec["slot"], desk.total, desk.name) and (files or parse_slot_title(c["title"]))
    slot = desk.take(same)
    if not slot and not shutil.which("mpv"):
        return Slot("missing", "not_installed", name="mpv", files=files)
    slot = slot or Slot("starts", tile=True)
    slot.files, slot.why = files, "not_found" if spec.get("lost") else ""
    return slot


def a_lost_video(desk, spec):
    return Slot("missing", "not_found")


def a_saved_window(desk, spec):
    """A window as it was saved, or its command again. An open one is it by its command, or by its title where its command
    can't be told: another of the same app, whatever its title, would leave that command out."""
    name, title, icon = window_app(spec)
    cls = spec["class"].lower()

    def own(cmd):  # a single-instance terminal's command is that of its first window
        return cmd and not {"-1", "--single-instance"} & set(cmd)

    def titled(c):
        return c["title"] == spec.get("title")

    def fits(c):
        if cls not in classes_of(c):
            return False
        cmd = proc_info(c["pid"])[0]
        if own(cmd) and own(spec["cmd"]):
            return cmd == spec["cmd"] and (titled(c) or (c["class"], c["title"]) not in desk.titles)
        return titled(c)
    slot = desk.app(App(title, icon, frozenset([cls]), spec["cmd"], proof="process"), fits, lambda c: not titled(c))
    slot.cwd = spec.get("cwd")
    if slot.does == "starts" and not shutil.which(spec["cmd"][0]):
        return Slot("missing", "not_installed", name=title, icon=icon)
    return slot


def a_monitor(desk, spec):
    cls, runs = MONITORS[spec["monitor"]]
    command = [runs] if runs else server_command()
    if not command:
        return Slot("missing", "no_command")
    if runs and not shutil.which(runs):
        return Slot("missing", "not_installed", name=runs)
    return desk.app(in_terminal(runs or "", command if runs else ["sh", "-c", STAY_OPEN, "sh", command], cls,
                                desktop_entries().get(runs, {}).get("Icon", "")))


def videos_open(pid):
    """The videos a player has open now, whatever it was started with: of a playlist, the one in turn."""
    def leads(fd):
        try:
            return os.readlink(f"/proc/{pid}/fd/{fd}")
        except OSError:  # closed meanwhile
            return ""
    try:
        paths = {leads(fd) for fd in os.listdir(f"/proc/{pid}/fd")}
    except OSError:
        return set()
    return {path for path in paths if os.path.splitext(path)[1].lower() in VIDEO_EXT}


def a_film(desk, spec):
    """The film chosen, a file's or Jellyfin's; without one, a film that is open, or the last one this opened, where it was left."""
    if spec.get("item"):
        return in_jellyfin(desk, spec)
    chosen = spec.get("files")
    slot = None if spec.get("choose") else desk.take(lambda c: plays_films(c) and (not chosen or videos_open(c["pid"]) == {os.path.realpath(chosen[0])}))
    if slot:
        slot.name, slot.icon = window_app(slot.window)[1:]
        return slot
    last = None if chosen or spec.get("choose") else load_state().get("last_film")
    if isinstance(last, dict):
        slot, last = in_jellyfin(desk, last), None
        if slot.does != "missing":
            return slot
    if not shutil.which("mpv"):
        return Slot("missing", "not_installed", name="mpv")
    files = resolve_files({"files": chosen or last or [], "drives": spec.get("drives")})[0]
    return film_slot(files) if files else Slot("asks")


def in_jellyfin(desk, film):
    """A film or series in Jellyfin's player. That has one window for the user, whatever it plays, so one slot can have it:
    it goes there as it is, if it is open, and then plays what the slot has."""
    film = kept_of(film)
    if not shell_setting("bar", "jellyfin", "url"):
        return Slot("missing", "no_jellyfin", film=film)
    if not shutil.which(JELLYFIN):
        return Slot("missing", "not_installed", name=JELLYFIN, film=film)
    if desk.jellyfin_starts or any(c["address"] in desk.taken for c in desk.jellyfin):
        return Slot("missing", "one_player", film=film)
    slot = desk.take(is_jellyfin)
    if not slot and desk.jellyfin:
        return Slot("missing", "set_aside", film=film)
    if slot:
        slot.why = "" if shows(slot.window, film) else "changes"
    else:
        slot = Slot("starts", app=App("Jellyfin", "", frozenset(), play_command(film), film=film))
        desk.jellyfin_starts = True
    slot.name, slot.film = "Jellyfin", film
    return slot


def film_slot(files):
    return Slot("starts", files=files, app=App("mpv", "mpv", frozenset(["mpv"]), [
        "mpv", "--player-operation-mode=pseudo-gui", "--save-position-on-quit", "--", *files], proof="process"))


def choose_film(slot):
    """The slot with the film the user picks, if it asks for one; None if they don't."""
    if slot.does == "asks":
        files = pick(False, None, load_state())
        if not files:
            return None
        slot = film_slot(files)
    if slot.files or slot.film:
        save_state({**load_state(), "last_film": slot.files or slot.film})
    return slot


def an_app(desk, spec):
    return desk.app(default_app(spec["app"]) if spec["app"] in ROLES else installed_app(spec["app"]))


def a_recent_window(desk, spec):
    """The window used last, of those no other slot has."""
    order = {c["address"]: n for n, c in enumerate(desk.windows)}
    return desk.take(lambda c: not parse_slot_title(c["title"]), lambda c: order[c["address"]]) or Slot("missing", "no_window")


# What can go in a slot, by its spec's "kind", and what each needs besides. They take their windows in this order, the
# choosiest first
KINDS = {
    "window": a_window,         # window: its address
    "files": a_tile,            # files: the videos of a wall's tile
    "empty": a_tile,
    "lost": a_lost_video,       # videos that can't be found, where that leaves the whole layout with nothing
    "saved": a_saved_window,    # class, title, cmd, cwd
    "monitor": a_monitor,       # monitor: one of MONITORS
    "film": a_film,             # files: the film's; or item, title and series (true for one): Jellyfin's; none of them for the
                                # last one; choose: true to ask for it each time
    "app": an_app,              # app: one of ROLES, or a .desktop id
    "recent": a_recent_window,
}


def spec_of(leaf):
    """What a layout's file says goes in a slot. Ones saved before there were kinds have a window's command, or none
    for an empty slot."""
    if "kind" in leaf:
        return leaf
    files = leaf_files(leaf)
    if files:
        return {"slot": leaf["slot"], "kind": "files", "files": files}
    return {**leaf, "kind": "saved"} if leaf.get("cmd") else {"slot": leaf["slot"], "kind": "empty"}


def fill_specs(tree, fill):
    """Each slot's spec, with the contents chosen for some of them (--fill) in place of the layout's."""
    specs = {leaf["slot"]: spec_of(leaf) for leaf in leaves(tree)}
    for n, spec in fill.items():
        if int(n) not in specs or spec.get("kind") not in KINDS:
            raise RuntimeError(f"no slot {n}, or nothing of the kind {spec.get('kind')!r} to put there")
        specs[int(n)] = {**spec, "slot": int(n)}
    return specs


def resolve(desk, specs):
    """slot number -> its Slot."""
    kinds = list(KINDS)
    desk.titles = {(spec["class"], spec.get("title")) for spec in specs.values() if spec["kind"] == "saved"}

    def order(numbered):
        n, spec = numbered
        return kinds.index(spec["kind"]), spec["kind"] == "film" and not (spec.get("files") or spec.get("item")), n
    return {n: KINDS[spec["kind"]](desk, spec) for n, spec in sorted(specs.items(), key=order)}


# ---------------------------------------------------------------- putting windows in place

def prune(node, keep):
    """The tree without the slots not in keep, the rest taking their room; None if none is left."""
    if "split" not in node:
        return node if node["slot"] in keep else None
    a, b = prune(node["a"], keep), prune(node["b"], keep)
    return {**node, "a": a, "b": b} if a and b else a or b


def boxes(node, x=0.0, y=0.0, w=1.0, h=1.0):
    """slot number -> its [x, y, w, h], as parts of the screen."""
    if "split" not in node:
        return {node["slot"]: [round(v, 4) for v in (x, y, w, h)]}
    part = node["ratio"] / 2
    if node["split"] == "v":
        return {**boxes(node["a"], x, y, w * part, h), **boxes(node["b"], x + w * part, y, w * (1 - part), h)}
    return {**boxes(node["a"], x, y, w, h * part), **boxes(node["b"], x, y + h * part, w, h * (1 - part))}


def first(node):
    return leaves(node)[0]["slot"]


def splits(node):
    """Every cut, as (the slot that has the room, the one that takes the second half, the cut), in an order where each
    finds the first slot holding exactly the room to cut."""
    if "split" in node:
        yield first(node["a"]), first(node["b"]), node
        yield from splits(node["a"])
        yield from splits(node["b"])


def beside(tree, present, slot):
    """Where slot's window goes among those of the present slots: (the one it splits, the direction, the cut, whether
    that is its exact place), or None if it's the only one. It isn't when the other side of the cut has several windows:
    dwindle can only split one."""
    found = None
    node = tree
    while "split" in node:
        inside, other, way = ((node["b"], node["a"], "rd") if slot in [l["slot"] for l in leaves(node["b"])]
                              else (node["a"], node["b"], "lu"))
        there = [l["slot"] for l in leaves(other) if l["slot"] in present]
        if there:
            found = there[0], way[node["split"] == "h"], node, len(there) == 1
        node = inside
    return found


class Builder:
    def __init__(self, ws_id, tree, slots, name, lock=None):
        self.ws_id, self.slots, self.name, self.lock = ws_id, slots, name, lock
        self.tree = prune(tree, [n for n, slot in slots.items() if slot.does != "missing"])
        self.total = len(leaves(tree))  # as the tiles' titles have it
        self.at = {n: slot.window["address"] for n, slot in slots.items() if slot.window}  # slot number -> its window
        self.default_ratio = hypr_json("getoption", "dwindle:default_split_ratio")["float"]

    def ratio(self, node):
        # 0.56 only takes deltas; a fresh split starts at default_split_ratio
        delta = node["ratio"] - self.default_ratio
        return [f"splitratio {delta:+.4f}"] if abs(delta) > 0.0005 else []

    def arrange(self, leaving=None):
        """Put the windows there are in their slots, in one go that Hyprland draws only once done. With `leaving`, the
        workspace's other windows go to that one, which is this one under another number, so their tiling stays."""
        used = {c["address"]: c for c in all_clients()}
        self.at = {n: address for n, address in self.at.items() if address in used}  # one may have closed meanwhile
        tree = prune(self.tree, self.at)
        steps = [step for address in self.at.values() for step in self.lift(used[address])]
        if leaving:
            steps += [f'hl.dsp.workspace.change_id({{ workspace = "{self.ws_id}", id = {leaving} }})',
                      f'hl.dsp.focus({{ workspace = "{self.ws_id}" }})']
        if tree:
            steps.append(self.put(first(tree)))
            for one, new, node in splits(tree):
                to_one = f'hl.dsp.focus({{ window = "address:{self.at[one]}" }})'
                steps += [to_one, self.message("preselect " + ("r" if node["split"] == "v" else "d")), self.put(new),
                          to_one, *map(self.message, self.ratio(node))]
            # a group shows the window that is meant
            steps += [f'hl.dsp.focus({{ window = "address:{a}" }})' for a in self.at.values() if used[a].get("grouped")]
        if not steps:
            return
        try:
            lua(" ".join(f"hl.dispatch({step})" for step in steps))
        finally:
            unstage(self.ws_id)

    @staticmethod
    def lift(c):
        """Take a window out of where it is."""
        where = f'window = "address:{c["address"]}"'
        if c.get("fullscreen"):
            yield f"hl.dsp.window.fullscreen_state({{ {where}, internal = 0, client = 0 }})"
        if c["floating"]:
            yield f'hl.dsp.window.float({{ {where}, action = "disable" }})'
        yield f'hl.dsp.window.move({{ {where}, workspace = "{STAGE}", follow = false }})'

    def put(self, slot):
        return f'hl.dsp.window.move({{ window = "address:{self.at[slot]}", workspace = "{self.ws_id}", follow = false }})'

    @staticmethod
    def message(said):
        return f'hl.dsp.layout("{said}")'

    def open(self, n):
        """Start what goes in a slot and give its window, or None if none came."""
        slot = self.slots[n]
        known = {c["address"] for c in clients_on(self.ws_id)}
        if slot.tile:
            argv, env = tile_cmd(n, self.total, self.name, slot.files)
            p = spawn(argv, env=env)
            c = wait_new_window(self.ws_id, known, pid=p.pid, stop=lambda: p.poll() is not None or left(self.ws_id))
            if not c:
                p.kill()
        else:
            start = Start(slot.app, slot.cwd)
            c = start.window(self.ws_id, known)
        if not c and left(self.ws_id):
            raise RuntimeError(f"Left workspace {number(self.ws_id)} while layout '{self.name}' was "
                               f"building: stopped at slot {n} of {self.total}")
        if not c and (slot.tile or not start.said_why()):
            notify(f"{slot.name or f'Slot {n}'} opened no window, so its place is left out")
        # another window that opened meanwhile has taken the place this one was to open in
        return c, any(o["address"] not in known and not o["floating"] and o["address"] != (c or {}).get("address")
                      for o in clients_on(self.ws_id))

    def build(self, leaving=None):
        """Arrange what is open, then start the rest one by one, each straight in its place."""
        self.arrange(leaving)
        preselected = False
        try:
            for n in [first(self.tree), *(new for _, new, _ in splits(self.tree))]:
                if n in self.at:
                    continue
                if self.lock:
                    set_busy(self.lock, f"Still building layout '{self.name}' on workspace {number(self.ws_id)} "
                                        f"({len(self.at)} of {self.total} tiles up). Wait for it to finish.")
                place = beside(self.tree, self.at, n)
                if place:
                    one, way, node, exact = place
                    focus_window(self.at[one])
                    preselected = True  # before it: one that got no answer may still be done
                    layoutmsg(f"preselect {way}")
                c, pushed = self.open(n)
                if not c:
                    continue
                self.at[n], preselected = c["address"], False
                if c.get("grouped"):  # beside a group of tabs, Hyprland opens it as one more
                    dispatch(f'hl.dsp.window.move({{ window = "address:{c["address"]}", out_of_group = true }})')
                    exact = False
                if place and exact and not pushed:
                    focus_window(self.at[one])
                    for said in self.ratio(node):
                        layoutmsg(said)
                elif place:
                    self.arrange()
        finally:
            if preselected:  # or the next window the user opens goes there
                with contextlib.suppress(Exception):  # what stopped the build is what to tell
                    self.cancel_preselect()

    def cancel_preselect(self):
        """Hyprland takes it for the workspace in view alone: from another, in one go there and back. The pointer stays, as
        nothing may warp it meanwhile, and the window that had the focus gets it again."""
        none = f'hl.dispatch({self.message("preselect none")})'
        if not left(self.ws_id):
            return lua(none)
        lua(f"""local here, window, still = hl.get_active_workspace(), hl.get_active_window(), hl.get_config("cursor.no_warps")
            hl.config({{ cursor = {{ no_warps = true }} }})
            hl.dispatch(hl.dsp.focus({{ workspace = "{self.ws_id}" }})) {none} hl.dispatch(hl.dsp.focus({{ workspace = here }}))
            if window then hl.dispatch(hl.dsp.focus({{ window = window }})) end
            hl.config({{ cursor = {{ no_warps = still }} }})""")


def unstage(ws_id):
    """Bring back any window an arrange() that failed half way left where nobody sees it."""
    for c in units(all_clients()):
        if c["workspace"].get("name") == STAGE:
            dispatch(f'hl.dsp.window.move({{ window = "address:{c["address"]}", workspace = "{ws_id}", follow = false }})')


def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except (OSError, ValueError):
        return {}


def save_state(state):
    LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state))


def load_layout(name):
    try:
        return json.loads(saved_file(name).read_text()) if name else None
    except (OSError, ValueError, RuntimeError):
        return None


def layout_leaves(data, slots):
    """The saved slots of a layout, or bare ones if its file is gone."""
    return leaves(data["tree"]) if data else [{"slot": n} for n in sorted(slots)]


def fuzzel(entries, prompt, extra=()):
    r = subprocess.run(["fuzzel", "--dmenu", "--prompt", prompt, "--width", "60", *extra],
                       input="\n".join(entries), capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def fuzzel_text_config():
    """A fuzzel config that is the user's own but shows a list with nothing in it, so a prompt
    for typed text opens: the shipped fuzzel.ini has exit-immediately-if-empty=yes (for the
    clipboard menu), and fuzzel has no flag to turn it off."""
    home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    own = home / "fuzzel" / "fuzzel.ini"
    SOCK_DIR.mkdir(parents=True, exist_ok=True)
    path = SOCK_DIR / "fuzzel-text.ini"
    part = SOCK_DIR / f".fuzzel-text.{os.getpid()}"
    part.write_text((f"include={own}\n" if own.exists() else "")
                    + "[dmenu]\nexit-immediately-if-empty=no\n")
    part.replace(path)  # whole, for a fuzzel that is reading it meanwhile
    return path


def shell_unanswered():
    notify("The shell didn't answer. Try again in a moment", urgent=True)
    return True, None  # it may show yet: no fuzzel beside it


def shell_ask(request, target="picker"):
    """Ask in the shell's search (services/ShellPicker.qml) rather than fuzzel. Returns
    (asked, choice): asked is False when the shell isn't there to ask, and choice is None
    when the user dismissed it."""
    rid = f"{os.getpid()}-{time.monotonic_ns()}"
    SOCK_DIR.mkdir(parents=True, exist_ok=True)
    for old in SOCK_DIR.glob("pick-*"):  # replies nobody waited for
        if old.stat().st_mtime < time.time() - 60:
            old.unlink(missing_ok=True)
    reply = SOCK_DIR / f"pick-{rid}.json"
    request = {**request, "id": rid, "reply": str(reply)}
    try:
        r = subprocess.run([*QS, "ipc", "call", target, "open", json.dumps(request)],
                           capture_output=True, text=True, timeout=SHELL_TIMEOUT)
    except OSError:
        return False, None
    except subprocess.TimeoutExpired:
        return shell_unanswered()
    if r.returncode != 0 or r.stdout.strip() != "ok":
        return False, None
    answered = time.monotonic()  # a shell that says it's still open waits for the person as long as they like
    while not reply.exists():
        time.sleep(0.05)
        if time.monotonic() - answered < 2:
            continue
        try:  # a shell that restarted meanwhile has no request, and won't answer
            p = subprocess.run([*QS, "ipc", "call", target, "pending"],
                               capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            if time.monotonic() - answered > SHELL_TIMEOUT:
                return shell_unanswered()
            continue  # busy, not gone
        if p.returncode == 0 and p.stdout.strip() == rid:
            answered = time.monotonic()
            continue
        # gone, or answered a moment ago: its reply is written just after
        deadline = time.monotonic() + 1
        while not reply.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        if not reply.exists():
            return True, None
    try:
        data = json.loads(reply.read_text())
    except (OSError, ValueError):
        data = {}
    reply.unlink(missing_ok=True)
    return True, data.get("choice") if data.get("id") == rid else None


def shell_prompt(prompt):
    return prompt.rstrip(" ›")


def present(entry):
    """A menu entry as the shell's search shows it: a Material symbol for its emoji."""
    if isinstance(entry, dict):
        return entry
    for const, icon in ICONS.items():
        if entry.startswith(const.rstrip()):
            return {"label": entry.split("  ", 1)[-1], "icon": icon}
    return {"label": entry}


def choose_action(entries, prompt, icon="view_quilt", items=None):
    """(entry, action): one of entries, from the shell's search or else fuzzel, and the name of
    the row's button it was chosen with (None for the row itself); (None, None) if dismissed.
    items, one per entry, is how the shell shows each ({label, icon, detail, actions}) where
    present() can't tell; actions is [{name, icon}], the row's buttons."""
    shown = items or [present(e) for e in entries]
    asked, choice = shell_ask({"mode": "list", "prompt": shell_prompt(prompt), "icon": icon,
                               "items": shown})
    if not asked:
        return fuzzel(entries, prompt), None
    index, action = (choice.get("index"), choice.get("action")) if isinstance(choice, dict) else (choice, None)
    if isinstance(index, int) and 0 <= index < len(entries):
        return entries[index], action
    return None, None


def choose(entries, prompt, icon="view_quilt", items=None):
    """One of entries, as choose_action, whichever way it was chosen; None if dismissed."""
    return choose_action(entries, prompt, icon, items)[0]


def ask_text(prompt, verb="Done", icon="edit"):
    """What the user types at a prompt with no list, or None if they dismiss it."""
    asked, text = shell_ask({"mode": "text", "prompt": shell_prompt(prompt), "icon": icon,
                             "verb": verb})
    if asked:
        return text if isinstance(text, str) else None
    return fuzzel([], prompt, ["--config", str(fuzzel_text_config()), "--lines", "0"])


def launch_app(prompt):
    """Let the user start an app, from the shell's app search or else fuzzel. True once one
    starts."""
    asked, choice = shell_ask({"mode": "apps", "prompt": shell_prompt(prompt), "icon": "apps"})
    if asked:
        return choice == "launched"
    return subprocess.run(["fuzzel", "--prompt", prompt]).returncode == 0


def media_places():
    """The drives' mount points outside the system's own, and mounted vaults and remotes
    (Cryptomator, rclone: FUSE), for the file picker's side."""
    places = []
    for label, points in drives().items():
        for m in points:
            if m.startswith(("/srv", "/mnt", "/media", "/run/media")) and os.path.isdir(m):
                places.append({"name": label, "path": m, "icon": "hard_drive"})
    for f in ask_disks("findmnt", "-J", "-l", "-o", "TARGET,SOURCE,FSTYPE").get("filesystems", []):
        target, source = f.get("target") or "", f.get("source") or ""
        if (not (f.get("fstype") or "").startswith("fuse.") or source.endswith(".AppImage")
                or target.startswith(("/tmp", "/run/user", "/proc"))
                or any(p["path"] == target for p in places) or not os.path.isdir(target)):
            continue
        places.append({"name": os.path.basename(target) or target, "path": target,
                       "icon": "lock" if "Cryptomator" in target or source == "fuse-nio-adapter" else "cloud"})
    return places


def file_pick(folder, start):
    """The shell's file picker (modules/ii/filePicker), with thumbnails; else kdialog (a
    dependency already) or zenity, whose titles match the float rules."""
    start = start.rstrip("/") + "/" if start and os.path.isdir(start) else os.path.expanduser("~/")
    asked, paths = shell_ask({
        "mode": "folder" if folder else "files", "start": start.rstrip("/") or "/",
        "prompt": "Pick a folder" if folder else "Pick videos",
        "extensions": [] if folder else sorted(e.lstrip(".") for e in VIDEO_EXT | IMAGE_EXT),
        "multiple": True, "places": media_places()}, target="filePicker")
    if asked and isinstance(paths, dict) and os.path.isdir(paths.get("fallback") or ""):
        start = paths["fallback"].rstrip("/") + "/"  # a folder the shell can't list ("#")
    elif asked:
        return [p for p in paths if isinstance(p, str) and p] if isinstance(paths, list) else []
    if shutil.which("kdialog"):
        args = (["kdialog", "--title", "Open Folder", "--getexistingdirectory", start] if folder else
                ["kdialog", "--title", "Select a File", "--getopenfilename", start,
                 "--multiple", "--separate-output"])
    else:
        args = ["zenity", "--file-selection", f"--filename={start}"]
        args += (["--directory", "--title=Open Folder"] if folder else
                 ["--multiple", "--separator=\n", "--title=Select a File"])
    r = subprocess.run(args, capture_output=True, text=True)
    return [p for p in r.stdout.splitlines() if p] if r.returncode == 0 else []


def mpv_cmd(paths):
    return ["mpv", "--player-operation-mode=pseudo-gui", "--", *paths]


def leaf_files(leaf):
    """The files a saved mpv window was playing (relative ones against its cwd)."""
    if "files" in leaf:
        return leaf["files"]
    if leaf.get("class") != "mpv" or not leaf.get("cmd"):
        return []
    cwd = leaf.get("cwd") or ""
    return [a if "://" in a else os.path.join(cwd, a)
            for a in leaf["cmd"][1:] if not a.startswith("-")]


def ask_disks(*args):
    """What a program says of the disks, in JSON, or {}. `timeout` ends it, also once this script is gone. One that is stuck on
    a disk can't always be ended, so it isn't waited for."""
    try:
        p = subprocess.Popen(["timeout", "-k", "1", str(DISK_TIMEOUT), *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    except OSError:
        return {}
    try:
        return json.loads(p.communicate(timeout=DISK_TIMEOUT)[0])
    except (subprocess.TimeoutExpired, ValueError):
        return {}


@functools.lru_cache(maxsize=None)
def fstab():
    return ask_disks("findmnt", "--fstab", "-J", "-o", "TARGET,SOURCE").get("filesystems", [])


@functools.lru_cache(maxsize=None)
def unplugged():
    """Where fstab mounts the drives that aren't connected. A look inside one that mounts itself waits for its drive,
    a minute and a half by default."""
    out = []
    for f in fstab():
        kind, _, name = (f.get("source") or "").partition("=")
        node = (Path("/dev/disk", f"by-{kind.lower()}", name) if kind in ("UUID", "LABEL", "PARTUUID", "PARTLABEL") and re.fullmatch(r"[\w.-]+", name)
                else Path(kind) if kind.startswith("/dev/") and not name else None)
        if node and not node.exists():
            out.append(f["target"].rstrip("/") + "/")
    return out


def there(path):
    """Whether a file can be opened now."""
    return "://" in path or not path.startswith(tuple(unplugged())) and os.path.exists(path)


@functools.lru_cache(maxsize=None)
def drives():
    """Drive name -> its mount points: where it is mounted now, and where fstab
    mounts it (an automount that nothing has opened yet only shows there)."""
    def walk(devs):
        for d in devs:
            yield d
            yield from walk(d.get("children") or [])
    out = {}
    for d in walk(ask_disks("lsblk", "-J", "-o", "LABEL,UUID,MOUNTPOINTS").get("blockdevices", [])):
        if not d.get("label"):
            continue
        sources = (f"UUID={d.get('uuid')}", f"LABEL={d['label']}")
        points = out.setdefault(d["label"], [])
        for m in [m for m in d.get("mountpoints") or [] if m] + [
                f["target"] for f in fstab() if f.get("source") in sources]:
            if m not in points:
                points.append(m)
    return out


def drive_of(path):
    """(drive name, mount point) of the drive holding path, or None."""
    best = None
    for label, points in drives().items():
        for m in points:
            if m != "/" and path.startswith(m.rstrip("/") + "/") and (not best or len(m) > len(best[1])):
                best = (label, m)
    return best


def find_moved(path, saved_drives):
    """path on the drive it was saved on, wherever that drive is mounted now
    (by the desktop under /run/media, or by fstab), or None."""
    tries = [(label, m) for m, label in saved_drives.items()]
    desktop = re.match(r"(/run/media/[^/]+/([^/]+))/", path)  # how the desktop mounts a drive
    if desktop:
        tries.append((desktop[2], desktop[1]))
    for label, old in tries:
        old = old.rstrip("/") + "/"
        if not path.startswith(old):
            continue
        for new in drives().get(label, []):
            moved = os.path.join(new, path[len(old):])
            if moved != path and there(moved):
                return moved
    return None


@functools.lru_cache(maxsize=None)
def mounts():
    """Mount point -> its kind of file system, as the kernel has them: no disk is asked."""
    lines = (line.split() for line in Path("/proc/self/mountinfo").read_text().splitlines())
    return {re.sub(r"\\(\d{3})", lambda m: chr(int(m[1], 8)), at[4]): at[at.index("-") + 1] for at in lines}


def slow_or_private(folder):
    """Whether a folder is over the network, where a look inside can hang, or in an opened vault, whose names aren't for
    a list on the screen. The home folder can itself be one, and then it's no reason."""
    def mount(path):
        return max((m for m in mounts() if f"{path}/".startswith(m.rstrip("/") + "/")), key=len, default="/")
    at, kind = mount(folder), mounts().get(mount(folder), "")
    if kind == "autofs":  # not opened yet: fstab has what it will be
        source = next((f.get("source") or "" for f in fstab() if f["target"] == at), "")
        return not source.startswith(("UUID=", "LABEL=", "PARTUUID=", "PARTLABEL=", "/dev/"))
    return at != mount(Path.home()) and kind.startswith(("fuse.", "nfs", "cifs", "smb", "9p", "ceph"))


def known_folders():
    """Where a film is looked for at once, with nothing to set up: the user's Videos, and the folder one was last picked in."""
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    dirs = config / "user-dirs.dirs"
    videos = re.search(r'^XDG_VIDEOS_DIR="(.+)"', dirs.read_text() if dirs.is_file() else "", re.M)
    return [folder for folder in (videos[1].replace("$HOME", str(Path.home())) if videos else str(Path.home() / "Videos"), load_state().get("last_dir")) if folder]


def drive_folders():
    """And where as the disks say: the drives the file picker has on its side."""
    return [m for points in drives().values() for m in points if m.startswith(("/srv", "/mnt", "/media", "/run/media"))]


def look_for_videos(folder, found, until):
    """Add to `found` the videos in a folder, the nearest to it first, as far as LOOK_* let it go. Only names are read, and
    another drive inside it is that drive's own. The home folder, or one with it inside, is looked at no further in. What is
    slow or private is left to the file picker, even if a film was picked there, and so is a drive that isn't connected."""
    if f"{folder}/".startswith(tuple(unplugged())) or slow_or_private(os.path.realpath(folder)):
        return
    levels = 0 if f"{Path.home()}/".startswith(folder.rstrip("/") + "/") else LOOK_LEVELS
    todo, seen = collections.deque([(folder, 0)]), 0
    while todo:
        at, level = todo.popleft()
        try:
            with os.scandir(at) as entries:
                for entry in entries:
                    seen += 1
                    if seen > LOOK_ENTRIES or time.monotonic() > until:
                        return
                    if entry.name.startswith((".", "$")):
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if level < levels and entry.path not in mounts():
                            todo.append((entry.path, level + 1))
                    elif os.path.splitext(entry.name)[1].lower() in FILM_EXT:
                        found.append(entry.path)
        except OSError:
            continue


def plain(text):
    """A name as it is typed: "Señal.Lenta_(1977)" is "senal lenta 1977". As the chooser's own (WindowLayouts.plain)."""
    bare = re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", text)).lower()
    return re.sub(r"""[\s.,_()\[\]{}'’"!?¿¡:;&+-]+""", " ", bare).strip()


def called(words, videos):
    """The videos with all the words in their name, those that start so first."""
    wanted = plain(words)
    named = [video for video in videos if all(part in video["plain"] for part in wanted.split())]
    return sorted(named, key=lambda video: not video["plain"].startswith(wanted))[:LOOK_SHOWN]


def cmd_videos():
    """Answer each line of words with {words, folders: [{folder, videos: [{path, name, folder}]}]}, of the folders looked in by
    then, and the last words again as each other is done. Each has a thread of its own, so one on a disk that has to wake, or
    the disks being asked what there is, holds no other. What a disk that took too long had given by then counts too. It
    ends with its input, once all is looked in."""
    until, events, found, done = time.monotonic() + LOOK_SECONDS, queue.Queue(), {}, {}
    words, asking, listening, told = "", True, True, set()

    def look(folder):
        look_for_videos(folder, found[folder], until)
        events.put(("looked", folder))

    def listen():
        for line in sys.stdin:
            events.put(("words", line.strip()))
        events.put(("closed", None))

    def begin(folders):
        for folder in dict.fromkeys(folder.rstrip("/") or "/" for folder in folders):
            if folder not in found:
                found[folder] = []
                threading.Thread(target=look, args=(folder,), daemon=True).start()

    def finish(folder):
        paths = sorted({*found[folder]} - told, key=lambda path: natural_key(os.path.basename(path)))
        told.update(paths)
        names = [os.path.splitext(os.path.basename(path))[0] for path in paths]
        done[folder] = [{"path": path, "name": name, "folder": os.path.basename(os.path.dirname(path)), "plain": plain(name)} for path, name in zip(paths, names)]

    begin(known_folders())
    for target in (listen, lambda: events.put(("drives", drive_folders()))):
        threading.Thread(target=target, daemon=True).start()
    while listening or asking or len(done) < len(found):
        try:
            event, what = events.get(timeout=max(0, until + 0.5 - time.monotonic()) if asking or len(done) < len(found) else None)
        except queue.Empty:
            event, what = "late", None
        if event == "words":
            words = what
        elif event == "closed":
            listening = False
            continue
        elif event == "drives":
            if asking:
                begin(what)
            asking = False
            continue
        else:
            asking = asking and event != "late"
            for folder in [what] if event == "looked" else list(found):
                if folder not in done:
                    finish(folder)
        print(json.dumps({"words": words, "folders": [  # escaped, as a name can be no text at all
            {"folder": folder, "videos": [{key: video[key] for key in ("path", "name", "folder")} for video in called(words, videos)]}
            for folder, videos in done.items()]}), flush=True)
    return 0


def resolve_files(leaf):
    """A saved leaf's files that can be found now, and how many can't."""
    found, missing = [], 0
    for f in leaf_files(leaf):
        moved = None if there(f) else find_moved(f, leaf.get("drives") or {})
        if moved or there(f):
            found.append(moved or f)
        else:
            missing += 1
    return found, missing


def describe(leaf):
    """What was saved in a slot, in words, or None for an empty one."""
    cmd, kind, files = leaf.get("cmd"), leaf.get("kind"), leaf_files(leaf)
    if not files and kind == "app":
        app = default_app(leaf["app"]) if leaf["app"] in ROLES else installed_app(leaf["app"])
        return app.name if app else leaf["app"]
    if kind == "film" and leaf.get("item"):
        return leaf["title"]
    if not files and kind in ("monitor", "film", "recent"):
        return MONITORS[leaf["monitor"]][1] or server_command() or None if kind == "monitor" else READY_NAMES[kind]
    if not cmd and not files:
        return None
    if files:
        first = os.path.basename(files[0].rstrip("/")) or files[0]
        return first + (f"  (+{len(files) - 1})" if len(files) > 1 else "")
    return f"{leaf.get('class')}: {' '.join(cmd)[:70]}"


def saved_dir(leaf):
    cmd = leaf.get("cmd") or []
    for a in cmd[1:]:
        if a.startswith("/") and os.path.exists(a):
            return a if os.path.isdir(a) else os.path.dirname(a)
    return leaf.get("cwd")


def fill_slot(ws_id, slot, s, run, cwd=None, launcher=False):
    """Put a new window where the placeholder is: it splits the placeholder,
    then the placeholder closes and its half goes back to the new window. `run`: a command, or an App."""
    focus_window(s["addr"])
    known = {c["address"] for c in clients_on(ws_id)}
    proc = start = None
    if launcher:
        if not launch_app(f"Slot {slot}/{s['total']} app › "):
            return False
    elif isinstance(run, App):
        start = Start(run, cwd)
        proc = start.p
    else:
        proc = spawn(run, cwd)
    c = start.window(ws_id, known, floats=True) if start else wait_new_window(ws_id, known, stop=lambda: left(ws_id))
    if not c:
        shown = proc and next((c for c in all_clients() if (process(c["pid"]) or (0, 0))[1] == proc.pid), None)
        if shown:  # not where it was waited for, or not known for it: it's open, so it isn't ended
            notify(f"Slot {slot}: {shown['class']} opened elsewhere, leaving the slot as is")
            return False
        if proc:
            # a window that shows up later would split the slot instead of taking it
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if left(ws_id):
            notify(f"Slot {slot}: left workspace {number(ws_id)} before its window opened. "
                   "Click the slot to try again")
        elif start and start.said_why():
            pass
        elif proc:
            notify(f"Slot {slot}: no window after {WINDOW_TIMEOUT:.0f}s, stopped it. "
                   "Click the slot to try again")
        else:
            notify(f"Slot {slot}: no window after {WINDOW_TIMEOUT:.0f}s. If it opens later, "
                   "close the slot's window")
        return False
    if c["floating"] or c["workspace"].get("id") != ws_id:
        notify(f"Slot {slot}: {c['class']} opened floating, leaving the slot as is")
        return False
    close_slot(s)
    return True


SAVED, FILES, FOLDER, APP, COMMAND, EMPTY, REMOVE, REST, STOP, RESUME, CLEAR = (
    "▶  Saved: ", "📄  Choose files…", "📁  Choose folder…", "🚀  Launch app…",
    "⌨  Run command…", "▢  Leave empty", "✕  Remove this slot", "⏩  Fill the rest with saved",
    "⏹  Stop (leave the rest empty)", "⏭  Go through all empty slots", "▢  Empty this tile")


def put_saved(ws_id, slot, s, leaf):
    spec = spec_of(leaf)
    if spec["kind"] == "files":
        files, _ = resolve_files(leaf)
        if not files:
            notify(f"Slot {slot}: the saved video isn't there. Is its drive connected?", urgent=True)
            return False
        return play_in(ws_id, slot, s, files)
    desk = Desk(ws_id, all_clients(), s["name"], s["total"])
    desk.taken = {c["address"] for c in desk.windows if desk.here(c) and not c["floating"]}  # in place already
    got = choose_film(resolve(desk, {slot: spec})[slot])
    if not got:
        return False
    if got.does == "missing" and got.film and got.why != "not_installed":
        notify(f"Slot {slot}: Jellyfin isn't set up, or its player is in another slot or out of the tiling", urgent=True)
        return False
    if got.does == "missing":
        notify(f"Slot {slot}: its app isn't installed or its window isn't open", urgent=True)
        return False
    if not got.window:
        return fill_slot(ws_id, slot, s, got.app, got.cwd)
    lua(" ".join(f"hl.dispatch({step})" for step in (
        *Builder.lift(got.window), f'hl.dsp.focus({{ window = "address:{s["addr"]}" }})',
        f'hl.dsp.window.move({{ window = "address:{got.window["address"]}", workspace = "{ws_id}", follow = false }})')))
    close_slot(s)
    if got.film:
        play_there(got.film)
    return True


def pick(folder, start, state):
    """Files, or a folder, from a dialog; remembers where it was."""
    paths = file_pick(folder, start or state.get("last_dir"))
    if paths:
        state["last_dir"] = paths[0] if folder else os.path.dirname(paths[0])
        save_state(state)
    return paths


def ask_slot(ws_id, slot, s, leaf, state, more_saved=False, single=False, playing=False):
    """Ask what goes in one slot and put it there. Returns STOP, REST, RESUME,
    or None to go on. Esc stops: an empty slot can still be clicked later."""
    desc = describe(leaf)
    focus_window(s["addr"])
    entries = ([SAVED + desc] if desc else []) + [FILES, FOLDER, APP, COMMAND]
    if playing:
        entries += [CLEAR, REMOVE]
    elif single:
        entries += [REMOVE, RESUME]
    else:
        entries += [EMPTY, REMOVE] + ([REST] if more_saved else []) + [STOP]
    choice = choose(entries, f"Slot {slot}/{s['total']} › ", "grid_view")
    if choice is None or choice in (STOP, RESUME):
        return choice or STOP
    if choice.startswith(SAVED) or (choice == REST and desc):
        put_saved(ws_id, slot, s, leaf)
    elif choice in (FILES, FOLDER):
        # changing what a tile plays starts where it plays from
        now = (tile_files(s["pid"]) or []) if playing else []
        start = os.path.dirname(now[0]) if now and "://" not in now[0] else saved_dir(leaf)
        paths = pick(choice == FOLDER, start, state)
        if paths:
            play_in(ws_id, slot, s, paths)
    elif choice == CLEAR:
        empty_tile(s)
    elif choice == APP:
        fill_slot(ws_id, slot, s, None, launcher=True)
    elif choice == COMMAND:
        line = ask_text(f"Slot {slot}/{s['total']} command › ", "Run", "terminal")
        if line:
            fill_slot(ws_id, slot, s, ["sh", "-c", line], os.path.expanduser("~"))
    elif choice == REMOVE:
        close_slot(s)
    return REST if choice == REST else None


def fill_slots(ws_id, data, fill_rest=False):
    """Go through the slots still empty on ws_id, in order."""
    state = load_state()
    todo = layout_leaves(data, slots_on(ws_id))
    for i, leaf in enumerate(todo):
        s = slots_on(ws_id).get(leaf["slot"])
        if not s:
            continue  # filled or closed meanwhile
        if fill_rest:
            if describe(leaf):
                put_saved(ws_id, leaf["slot"], s, leaf)
            continue
        more = any(describe(l) for l in todo[i + 1:])
        r = ask_slot(ws_id, leaf["slot"], s, leaf, state, more_saved=more)
        if r == STOP:
            break
        fill_rest = r == REST
    focus_first(ws_id)


def focus_first(ws_id):
    """Slot 1, the top-left corner."""
    tiled = [c for c in clients_on(ws_id) if not c["floating"]]
    if tiled:
        try:
            focus_window(min(tiled, key=lambda c: (c["at"][1], c["at"][0]))["address"])
        except RuntimeError:
            pass


LOAD_SAVED, LOAD_EACH, LOAD_EMPTY = ("▶  What was saved", "❓  Ask slot by slot",
                                     "▢  Nothing (empty slots)")
# the Material symbol the shell's search shows for each, in place of its emoji
ICONS = {SAVED: "replay", FILES: "video_file", FOLDER: "folder_open", APP: "rocket_launch",
         COMMAND: "terminal", EMPTY: "check_box_outline_blank", REMOVE: "close",
         REST: "fast_forward", STOP: "stop_circle", RESUME: "skip_next", CLEAR: "hide_source",
         LOAD_SAVED: "play_arrow", LOAD_EACH: "quiz", LOAD_EMPTY: "check_box_outline_blank"}


def cmd_load(name, ws, mode, fill=None):
    data = load_layout(name)
    if not data:
        notify(f"No saved layout '{name}'", urgent=True)
        return 1
    ws_id = go_to(ws)
    lock = take_lock(0)
    if not lock:
        notify(busy_message(), urgent=True)
        return 1
    tree, total = data["tree"], data["slots"]
    if mode == "ask":
        has_saved = any(describe(l) for l in leaves(tree))
        choice = choose(([LOAD_SAVED] if has_saved else []) + [FILES, FOLDER, LOAD_EACH, LOAD_EMPTY],
                        f"{name}: fill {total} slots with › ", "dashboard_customize")
        if choice is None:
            return 0
        mode = {LOAD_SAVED: "saved", FILES: "files", FOLDER: "folder", LOAD_EACH: "each",
                LOAD_EMPTY: "empty"}[choice]
    if mode == "saved":
        specs = specs_to_open(tree, fill or {})
    elif mode in ("files", "folder"):
        paths = pick(mode == "folder", None, load_state())
        if mode == "folder" and paths:
            paths = folder_videos(paths[0])
            if not paths:
                notify("No videos in that folder", urgent=True)
        if not paths:
            return 0
        plan = spread(paths, total)
        specs = {n: {"slot": n, "kind": "files", "files": plan[n]} if n in plan else {"slot": n, "kind": "empty"}
                 for n in range(1, total + 1)}
    else:
        specs = {leaf["slot"]: {"slot": leaf["slot"], "kind": "empty"} for leaf in leaves(tree)}
    opened = specs and open_layout(ws_id, name, tree, specs, lock)
    if opened and mode == "each":
        set_busy(lock, ASKING)
        fill_slots(ws_id, data)
    lock.close()
    return 0


def go_to(ws):
    """The workspace to work on: ws, gone to, or the one in view."""
    if ws is not None:
        focus_workspace(ws)
        time.sleep(0.15)
    return hypr_json("activeworkspace")["id"]


def found_specs(tree, fill):
    """Each slot's spec with the videos that can be found now, and how many can't. Where that leaves nothing but empty
    slots they are all `lost`: there is nothing to open. The chooser is told by the same rule."""
    specs, missing = fill_specs(tree, fill), 0
    for leaf in leaves(tree):
        n = leaf["slot"]
        if specs[n].get("files"):
            files, miss = resolve_files({"files": specs[n]["files"], "drives": specs[n].get("drives") or leaf.get("drives")})
            missing += miss
            specs[n] = {**specs[n], "files": files} if files else {"slot": n, "kind": "empty", "lost": True}
    if missing and all(spec["kind"] == "empty" for spec in specs.values()):
        specs = {n: {"slot": n, "kind": "lost"} for n in specs}
    return specs, missing


def specs_to_open(tree, fill):
    """found_specs(), the user told what is missing; None if that leaves nothing to open."""
    specs, missing = found_specs(tree, fill)
    if any(spec["kind"] == "lost" for spec in specs.values()):
        notify("None of the saved videos were found. Is their drive connected?", urgent=True)
        return None
    if missing:
        notify("1 saved video not found: its slot stays empty" if missing == 1
               else f"{missing} saved videos not found: those slots stay empty")
    return specs


def open_layout(ws_id, name, tree, specs, lock):
    """Open a layout on the workspace in view. False if there was nothing to open, or its film wasn't chosen: nothing
    has changed then."""
    unstage(ws_id)
    desk = Desk(ws_id, all_clients(), name, len(leaves(tree)))
    slots = resolve(desk, specs)
    for n, slot in slots.items():
        if specs[n]["kind"] == "film" and (slot.film or not slot.window) and slot.does != "missing":
            slots[n] = choose_film(slot)
            if not slots[n]:
                return False
    if all(slot.does == "missing" for slot in slots.values()):
        if all(slot.name == "mpv" for slot in slots.values()):
            notify("hyprlayout needs mpv for its empty slots: install mpv", urgent=True)
            return False
        notify(f"Nothing to open in {name}: its apps aren't installed or its windows aren't open", urgent=True)
        return False
    Builder(ws_id, tree, slots, name, lock).build(free_workspace(ws_id) if desk.others() else None)
    for n, slot in slots.items():
        if slot.files and slot.window and sorted(tile_files(slot.window["pid"]) or []) != sorted(slot.files):
            play_in(ws_id, n, {"addr": slot.window["address"], "pid": slot.window["pid"], "total": desk.total}, slot.files)
        if slot.film and slot.window:
            play_there(slot.film)
    focus_first(ws_id)
    return True


# ---------------------------------------------------------------- what the chooser reads

def find_layout(ref):
    """(name, tree) of ready:NAME or saved:NAME."""
    where, _, name = ref.partition(":")
    data = READY.get(name) if where == "ready" else load_layout(name) if where == "saved" else None
    if not data:
        raise RuntimeError(f"No layout {ref}")
    return data["name"] if where == "ready" else name, data["tree"]


def told(ref, ws_id, clients, to, fill):
    """A layout as the chooser shows it. `slots` has each one's place in the whole layout (`box`, as parts of the
    screen) and the one it gets with the slots left out gone (`place`), and what opening it does there (see Slot).
    `others`: the windows that leave, and the number of the workspace they go to."""
    name, tree = find_layout(ref)
    specs, _ = found_specs(tree, fill)
    desk = Desk(ws_id, clients, name, len(specs))
    slots = resolve(desk, specs)
    opens = prune(tree, [n for n, slot in slots.items() if slot.does != "missing"])
    whole, places, others = boxes(tree), boxes(opens) if opens else {}, desk.others() if opens else []

    def one(n):
        spec, slot = specs[n], slots[n]
        c, role = slot.window, spec.get("monitor") or spec.get("app")
        files = slot.files or []
        app, icon = (slot.name, slot.icon) if slot.name or not c else window_app(c)[1:]
        return {"slot": n, "kind": spec["kind"], "role": role if role in {**ROLES, **MONITORS} else "", "name": app, "icon": icon,
                "series": bool(slot.film and slot.film.get("series")),
                "title": slot.film["title"] if slot.film else c["title"] if c else os.path.splitext(os.path.basename(files[0]))[0] if files else "",
                "files": len(files), "does": slot.does, "why": slot.why,
                "from": number(c["workspace"]["id"]) if slot.does == "moves" else None, "box": whole[n], "place": places.get(n)}
    return {"id": ref, "name": name, "can_open": bool(opens), "slots": [one(n) for n in sorted(slots)],
            "others": {"windows": len(others), "to": number(to)} if others else None}


def cmd_layouts(ref, fill):
    ws_id = hypr_json("activeworkspace")["id"]
    clients = all_clients()
    mon = next(m for m in hypr_json("monitors") if m["activeWorkspace"]["id"] == ws_id)
    turned = mon["transform"] % 2
    to = free_workspace(ws_id)
    refs = [ref] if ref else [*(f"ready:{n}" for n in READY), *(f"saved:{n}" for n in saved_names())]
    here, windows, place = tiled(clients, ws_id), [], {}
    try:
        tree = tree_of(here, lambda c: {"address": c["address"]}) if here else None
        place = {leaf["address"]: boxes(tree)[leaf["slot"]] for leaf in leaves(tree)} if tree else {}
    except RuntimeError:  # in no tiling, which can't be saved either
        pass
    for c in Desk(ws_id, clients, None, 0).windows:
        app, name, icon = window_app(c)
        windows.append({"window": c["address"], "app": app, "name": name, "icon": icon, "title": c["title"],
                        "workspace": number(c["workspace"]["id"]), "here": c["workspace"]["id"] == ws_id,
                        "box": place.get(c["address"])})  # its part of the screen, if saving the workspace would keep it
    print(json.dumps({"workspace": number(ws_id), "screen": [mon["width"], mon["height"]][::-1 if turned else 1], "tiled": len(place),
                      "empty_slots": len(find_slots(here)), "layouts": [told(r, ws_id, clients, to, fill) for r in refs],
                      "windows": windows}, ensure_ascii=False))
    return 0


def cmd_open(ref, fill, ws):
    where, _, name = ref.partition(":")
    if where == "saved":
        return cmd_load(name, ws, "saved", fill)
    name, tree = find_layout(ref)
    ws_id = go_to(ws)
    lock = take_lock(0)
    if not lock:
        notify(busy_message(), urgent=True)
        return 1
    specs = specs_to_open(tree, fill)
    if specs:
        open_layout(ws_id, name, tree, specs, lock)
    lock.close()
    return 0


def cmd_keep(ref, name, fill, replace=False):
    """Save a layout, with what was chosen for its slots, as one of the user's own, and say so (see outcome())."""
    name = file_name(name)
    if not name:
        return outcome(name, "no_name")
    _, tree = find_layout(ref)
    specs, place = fill_specs(tree, fill), boxes(tree)
    ws_id = hypr_json("activeworkspace")["id"]
    mon = next(m for m in hypr_json("monitors") if m["activeWorkspace"]["id"] == ws_id)
    open_now = {c["address"]: c for c in all_clients()}
    if any(spec["kind"] == "window" and spec["window"] not in open_now for spec in specs.values()):
        return outcome(name, "window_closed")

    def kept(node):
        if "split" in node:
            return {**node, "a": kept(node["a"]), "b": kept(node["b"])}
        n = node["slot"]
        spec = specs[n] if str(n) in fill else node
        if spec.get("kind") == "window":  # it won't be there: the app again, or what the terminal runs
            c = open_now[spec["window"]]
            app = None if is_terminal(c) or is_jellyfin(c) else window_app(c)[0]
            spec = {"kind": "app", "app": app} if app else as_saved(c)
        x, y, w, h = place[n]
        return {**(with_drives(spec) if spec.get("kind") == "film" else spec), "slot": n, "x": round(x * mon["width"]), "y": round(y * mon["height"]),
                "w": round(w * mon["width"]), "h": round(h * mon["height"])}
    return outcome(name, None if write_layout(name, ws_id, mon, kept(tree), replace) else "exists")


def cmd_fill(pid=None):
    """Ask what goes in one tile: the one with mpv pid PID (a click on an empty
    slot) or the focused window."""
    # a click can land as an earlier question closes; one already open stays the only one
    lock = take_lock(1.5)
    if not lock:
        return 0
    c = (next((c for c in hypr_json("clients") if c["pid"] == pid), None) if pid
         else hypr_json("activewindow"))
    t = tile_slot(c)
    if not t:
        notify("That isn't a layout tile")
        return 1
    (slot, total, name), ws_id = t, c["workspace"].get("id")
    s = {"addr": c["address"], "pid": c["pid"], "total": total, "name": name}
    data = load_layout(name)
    leaf = next((l for l in layout_leaves(data, {}) if l["slot"] == slot), {"slot": slot})
    playing = not parse_slot_title(c["title"])
    if ask_slot(ws_id, slot, s, leaf, load_state(), single=True, playing=playing) == RESUME:
        fill_slots(ws_id, data)
    lock.close()
    return 0


def cmd_resume():
    ws_id = hypr_json("activeworkspace")["id"]
    slots = slots_on(ws_id)
    if not slots:
        notify(f"No empty slots on workspace {number(ws_id)}")
        return 0
    lock = take_lock(0)
    if not lock:
        notify(busy_message(), urgent=True)
        return 1
    fill_slots(ws_id, load_layout(next(iter(slots.values()))["name"]))
    lock.close()
    return 0


# ---------------------------------------------------------------- misc

def file_name(said):
    """A layout's name as its file can have it."""
    return said.strip().replace("/", "-").lstrip(".")


def saved_names():
    return sorted(p.stem for p in LAYOUT_DIR.glob("*.json")
                  if not p.name.startswith(".")) if LAYOUT_DIR.exists() else []


def saved_file(name):
    """The file of a saved layout, by the name it is listed with: anything else, such as a path, is refused."""
    if name not in saved_names():
        raise RuntimeError(f"No saved layout '{name}'")
    return LAYOUT_DIR / f"{name}.json"


def cmd_menu():
    if hypr_json("activewindow").get("class") == SLOT_CLASS:
        return cmd_fill()
    resume = [RESUME] if slots_on(hypr_json("activeworkspace")["id"]) else []
    names = saved_names()
    infos, shown, by_entry = [], [], {}
    row_actions = [{"name": "Rename", "icon": "edit"}, {"name": "Delete", "icon": "delete"}]
    for n in names:
        d = json.loads((LAYOUT_DIR / f"{n}.json").read_text())
        infos.append(f"Load  {n}   ({d['slots']} windows, saved {d['saved']})")
        by_entry[infos[-1]] = n  # a name can have spaces in it
        shown.append({"label": n, "icon": "view_quilt",
                      "detail": f"{d['slots']} windows · saved {d['saved']}", "actions": row_actions})
    save_entry = "💾  Save this workspace as…"
    choice, action = choose_action(resume + infos + [save_entry], "Layouts › ",
                                   items=[present(e) for e in resume] + shown
                                   + [{"label": "Save this workspace as…", "icon": "save"}])
    if not choice:
        return 0
    name = by_entry.get(choice)
    if name and action == "Delete":
        (LAYOUT_DIR / f"{name}.json").unlink()
        notify(f"Deleted layout {name}")
        return cmd_menu()
    if name and action == "Rename":
        new = file_name(ask_text(f"Rename {name} to › ", "Rename", "edit") or "")
        if rename_layout(name, new) == "exists":
            notify(f"There is a layout called {new} already", urgent=True)
        return cmd_menu()
    if choice == RESUME:
        return cmd_resume()
    if choice == save_entry:
        name = file_name(ask_text("Layout name › ", "Save", "save") or "")
        if not name:
            return 0
        why = save_workspace(name, None, False)
        if why == "exists":
            notify(f"There is a layout called {name} already", urgent=True)
        elif why:
            notify(f"No tiled windows on workspace {number(hypr_json('activeworkspace')['id'])}", urgent=True)
        else:
            notify(f"Saved {name}")
        return 1 if why else 0
    return cmd_load(name, None, "ask") if name else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("save"); p.add_argument("name"); p.add_argument("-w", "--workspace", type=int)
    p.add_argument("--replace", action="store_true")
    p = sub.add_parser("rename"); p.add_argument("name"); p.add_argument("new")
    p = sub.add_parser("load"); p.add_argument("name"); p.add_argument("-w", "--workspace", type=int)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--saved", action="store_const", const="saved", dest="mode")
    g.add_argument("--empty", action="store_const", const="empty", dest="mode")
    p = sub.add_parser("layouts"); p.add_argument("id", nargs="?"); p.add_argument("--fill", type=json.loads, default={})
    p = sub.add_parser("open"); p.add_argument("id"); p.add_argument("-w", "--workspace", type=int)
    p.add_argument("--fill", type=json.loads, default={})
    p = sub.add_parser("keep"); p.add_argument("id"); p.add_argument("name")
    p.add_argument("--fill", type=json.loads, default={})
    p.add_argument("--replace", action="store_true")
    sub.add_parser("videos")
    p = sub.add_parser("fill"); p.add_argument("--pid", type=int)
    sub.add_parser("resume")
    sub.add_parser("list")
    p = sub.add_parser("show"); p.add_argument("name")
    p = sub.add_parser("delete"); p.add_argument("name")
    a = ap.parse_args()
    try:
        if a.cmd is None:
            return cmd_menu()
        if a.cmd == "save":
            name = file_name(a.name)
            return outcome(name, save_workspace(name, a.workspace, a.replace))
        if a.cmd == "rename":
            new = file_name(a.new)
            return outcome(new, rename_layout(a.name, new))
        if a.cmd == "load":
            return cmd_load(a.name, a.workspace, a.mode or "ask")
        if a.cmd == "layouts":
            return cmd_layouts(a.id, a.fill)
        if a.cmd == "videos":
            return cmd_videos()
        if a.cmd == "open":
            return cmd_open(a.id, a.fill, a.workspace)
        if a.cmd == "keep":
            return cmd_keep(a.id, a.name, a.fill, a.replace)
        if a.cmd == "fill":
            return cmd_fill(a.pid)
        if a.cmd == "resume":
            return cmd_resume()
        if a.cmd == "list":
            print("\n".join(saved_names()))
        elif a.cmd == "show":
            d = json.loads(saved_file(a.name).read_text())
            for leaf in leaves(d["tree"]):
                print(f"{leaf['slot']:>3}  {leaf['w']}x{leaf['h']}+{leaf['x']}+{leaf['y']}  "
                      f"{describe(leaf) or leaf.get('kind') or '(empty)'}")
        elif a.cmd == "delete":
            saved_file(a.name).unlink()
        return 0
    except RuntimeError as e:
        notify(str(e), urgent=True)
        return 1
    except Exception as e:  # run from a keybind or a click: nobody sees a traceback
        notify(f"hyprlayout failed: {type(e).__name__}: {e}", urgent=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
