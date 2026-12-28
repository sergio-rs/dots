#!/usr/bin/env python3
"""Save a Hyprland (dwindle) workspace's tiling layout and rebuild it later,
choosing what goes into each slot.

Your own shortcut runs it (README.md, "Shortcuts"). Layouts live in ~/.config/hyprlayout/. Every slot is an
mpv window (a "tile", see hyprlayout-tile.lua), so mpv has to be installed.

Loading asks once what fills the layout: what was saved, files picked in one
dialog (one per slot, in order; extras queue in the last slot), a folder's
videos, or nothing. Videos play in the tile itself, so no window is replaced.
Afterwards, drop a file onto any tile to play it there, click an empty one to
choose what goes in it, or focus any tile and press your shortcut. Other apps
still take a slot's place: they split the tile and the tile closes.

  hyprlayout.py                     menu (the shell's search, else fuzzel): load a saved layout
                                    or save this workspace (a saved one's row has
                                    buttons to rename or delete it);
                                    on a tile, choose what goes in it
  hyprlayout.py save NAME [-w WS]   save the tiled windows of WS (default: active workspace)
  hyprlayout.py load NAME [-w WS]   rebuild NAME on WS (default: active workspace, must be empty)
                                    WS is Hyprland's id: 11 is the second screen's 1
        --saved                     fill every slot with what was there when saved, no questions
        --empty                     only build the empty slots
  hyprlayout.py fill [--pid PID]    choose what goes in a tile (default: the focused window)
  hyprlayout.py resume              go through the empty slots of the active workspace again
  hyprlayout.py list | show NAME | delete NAME
"""
import argparse
import fcntl
import functools
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

LAYOUT_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hyprlayout"
STATE_FILE = LAYOUT_DIR / ".state.json"
LOCK_FILE = LAYOUT_DIR / ".lock"
SOCK_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "hyprlayout"
TILE_SCRIPT = Path(os.path.abspath(__file__)).with_name("hyprlayout-tile.lua")
VIDEO_EXT = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg",
             ".ts", ".m2ts", ".ogv", ".3gp", ".gif"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}  # mpv shows these too
SLOT_CLASS = "hyprlayout-slot"
SLOT_TITLE = re.compile(r"Slot (\d+)/(\d+)(?: · (.*))?$")
SLOT_BG = "#1e1e2e"
WINDOW_TIMEOUT = 20.0
TOL = 3  # px slack when looking for a straight cut between windows
QS = ["qs", "-c", os.environ.get("qsConfig", "ii")]


# ---------------------------------------------------------------- hyprland

def hypr_json(*args):
    return json.loads(subprocess.run(["hyprctl", "-j", *args], capture_output=True,
                                     text=True, check=True).stdout)


def lua(code):
    out = subprocess.run(["hyprctl", "eval", code], capture_output=True, text=True).stdout.strip()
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


def clients_on(ws_id):
    return [c for c in hypr_json("clients") if c["workspace"].get("id") == ws_id and c["mapped"]]


def wait_new_window(ws_id, known, timeout=WINDOW_TIMEOUT, pid=None, stop=None):
    """The new window on ws_id, or None after timeout, or as soon as stop() (if given) is true."""
    end = time.time() + timeout
    while time.time() < end:
        for c in clients_on(ws_id):
            if c["address"] not in known and (pid is None or c["pid"] == pid):
                time.sleep(0.05)  # let the layout settle
                return c
        if stop and stop():
            return None
        time.sleep(0.05)
    return None


def left(ws_id):
    """A new window opens on the workspace in view: true once the user went to another."""
    return hypr_json("activeworkspace")["id"] != ws_id


def number(ws_id):
    """What the bar calls this workspace: a second screen's 11 is its 1 (hypr/custom/workspaces.lua)."""
    file = Path(os.environ.get("XDG_RUNTIME_DIR", ""), "hypr", os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", ""),
                "workspace-screens")
    for line in file.read_text().splitlines() if file.is_file() else []:
        kind, first, last, *_ = line.split("\t")
        if kind == "on" and int(first) <= ws_id <= int(last):
            return ws_id - int(first) + 1
    return ws_id


def notify(msg, urgent=False):
    print(msg, file=sys.stderr)
    subprocess.run(["notify-send", "-a", "hyprlayout", *(["-u", "critical"] if urgent else []),
                    "Layout", msg], check=False)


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


def cmd_save(name, ws):
    ws_id = ws if ws is not None else hypr_json("activeworkspace")["id"]
    wins = [c for c in clients_on(ws_id) if not c["floating"] and not c["fullscreen"]]
    if not wins:
        notify(f"No tiled windows on workspace {number(ws_id)}", urgent=True)
        return 1
    mon = next(m for m in hypr_json("monitors") if m["id"] == wins[0]["monitor"])
    rects = []
    for c in wins:
        cls, (cmd, cwd) = c["class"], proc_info(c["pid"])
        if cls == SLOT_CLASS:
            # an empty slot saves as empty, a tile as the files it plays
            files = None if parse_slot_title(c["title"]) else tile_files(c["pid"])
            cls, cmd, cwd = ("mpv", mpv_cmd(files), None) if files else (cls, None, cwd)
        rect = {"x": c["at"][0] - mon["x"], "y": c["at"][1] - mon["y"],
                "w": c["size"][0], "h": c["size"][1],
                "class": cls, "title": c["title"], "cmd": cmd, "cwd": cwd}
        # the drive each file is on, so loading finds it if the drive mounts elsewhere
        drives_used = {d[1]: d[0] for d in map(drive_of, leaf_files(rect)) if d}
        if drives_used:
            rect["drives"] = drives_used
        rects.append(rect)
    tree = build_tree(rects)
    for i, leaf in enumerate(leaves(tree), 1):
        leaf["slot"] = i
    LAYOUT_DIR.mkdir(parents=True, exist_ok=True)
    data = {"name": name, "saved": time.strftime("%Y-%m-%d %H:%M"), "workspace": ws_id,
            "monitor": {"name": mon["name"], "width": mon["width"], "height": mon["height"]},
            "slots": len(rects), "tree": tree}
    (LAYOUT_DIR / f"{name}.json").write_text(json.dumps(data, indent=1))
    notify(f"Saved '{name}': {len(rects)} windows from workspace {number(ws_id)}")
    return 0


# ---------------------------------------------------------------- load

def spawn(cmd, cwd=None, env=None):
    return subprocess.Popen(cmd, cwd=cwd if cwd and os.path.isdir(cwd) else None, env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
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
    try:
        os.kill(s["pid"], signal.SIGTERM)
    except ProcessLookupError:
        pass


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


class Builder:
    def __init__(self, ws_id, total, name, plan=None, lock=None):
        self.ws_id, self.total, self.name, self.lock = ws_id, total, name, lock
        self.plan = plan or {}  # slot number -> files its tile opens with
        self.opened = 0
        self.default_ratio = hypr_json("getoption", "dwindle:default_split_ratio")["float"]

    def open_slot(self, slot):
        if self.lock:
            set_busy(self.lock, f"Still building layout '{self.name}' on workspace {number(self.ws_id)} "
                                f"({self.opened} of {self.total} tiles up). Wait for it to finish.")
        known = {c["address"] for c in clients_on(self.ws_id)}
        argv, env = tile_cmd(slot, self.total, self.name, self.plan.get(slot))
        p = spawn(argv, env=env)
        c = wait_new_window(self.ws_id, known, pid=p.pid,
                            stop=lambda: p.poll() is not None or left(self.ws_id))
        if not c:
            p.kill()
            if left(self.ws_id):
                raise RuntimeError(f"Left workspace {number(self.ws_id)} while layout '{self.name}' was "
                                   f"building: stopped at slot {slot} of {self.total}")
            raise RuntimeError(f"slot {slot}'s window never showed up")
        self.opened += 1
        return c["address"]

    def build(self, node, addr):
        if "split" not in node:
            return
        focus_window(addr)
        layoutmsg("preselect " + ("r" if node["split"] == "v" else "d"))
        # whichever window holds a subtree ends up in its first slot
        new_addr = self.open_slot(leaves(node["b"])[0]["slot"])
        focus_window(addr)
        # 0.56 only takes deltas; a fresh split starts at default_split_ratio
        delta = node["ratio"] - self.default_ratio
        if abs(delta) > 0.0005:
            layoutmsg(f"splitratio {delta:+.4f}")
        self.build(node["a"], addr)
        self.build(node["b"], new_addr)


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
        return json.loads((LAYOUT_DIR / f"{name}.json").read_text()) if name else None
    except (OSError, ValueError):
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
                           capture_output=True, text=True, timeout=15)
    except OSError:
        return False, None
    except subprocess.TimeoutExpired:
        return True, None  # it may show yet: no fuzzel beside it
    if r.returncode != 0 or r.stdout.strip() != "ok":
        return False, None
    checked = time.monotonic()
    while not reply.exists():
        time.sleep(0.05)
        if time.monotonic() - checked < 2:
            continue
        checked = time.monotonic()
        try:  # a shell that restarted meanwhile has no request, and won't answer
            p = subprocess.run([*QS, "ipc", "call", target, "pending"],
                               capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            continue  # busy, not gone
        if p.returncode == 0 and p.stdout.strip() == rid:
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
    try:
        mounts = json.loads(subprocess.run(["findmnt", "-J", "-l", "-o", "TARGET,SOURCE,FSTYPE"],
                                           capture_output=True, text=True, check=True).stdout)
    except (OSError, subprocess.CalledProcessError, ValueError):
        mounts = {}
    for f in mounts.get("filesystems", []):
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
    if leaf.get("class") != "mpv" or not leaf.get("cmd"):
        return []
    cwd = leaf.get("cwd") or ""
    return [a if "://" in a else os.path.join(cwd, a)
            for a in leaf["cmd"][1:] if not a.startswith("-")]


@functools.lru_cache(maxsize=None)
def drives():
    """Drive name -> its mount points: where it is mounted now, and where fstab
    mounts it (an automount that nothing has opened yet only shows there)."""
    def run_json(*args):
        return json.loads(subprocess.run(args, capture_output=True, text=True, check=True).stdout)

    def walk(devs):
        for d in devs:
            yield d
            yield from walk(d.get("children") or [])
    try:
        devs = run_json("lsblk", "-J", "-o", "LABEL,UUID,MOUNTPOINTS")["blockdevices"]
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError):
        return {}
    try:
        fstab = run_json("findmnt", "--fstab", "-J", "-o", "TARGET,SOURCE")["filesystems"]
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError):
        fstab = []
    out = {}
    for d in walk(devs):
        if not d.get("label"):
            continue
        sources = (f"UUID={d.get('uuid')}", f"LABEL={d['label']}")
        points = out.setdefault(d["label"], [])
        for m in [m for m in d.get("mountpoints") or [] if m] + [
                f["target"] for f in fstab if f.get("source") in sources]:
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
            if moved != path and os.path.exists(moved):
                return moved
    return None


def resolve_files(leaf):
    """A saved leaf's files that can be found now, and how many can't."""
    found, missing = [], 0
    for f in leaf_files(leaf):
        moved = None if "://" in f or os.path.exists(f) else find_moved(f, leaf.get("drives") or {})
        if moved or "://" in f or os.path.exists(f):
            found.append(moved or f)
        else:
            missing += 1
    return found, missing


def describe(leaf):
    cmd = leaf.get("cmd")
    if not cmd:
        return None
    files = leaf_files(leaf)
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
    then the placeholder closes and its half goes back to the new window."""
    focus_window(s["addr"])
    known = {c["address"] for c in clients_on(ws_id)}
    proc = None
    if launcher:
        if not launch_app(f"Slot {slot}/{s['total']} app › "):
            return False
    else:
        proc = spawn(run, cwd)
    c = wait_new_window(ws_id, known, stop=lambda: left(ws_id))
    if not c:
        if proc:
            # a window that shows up later would split the slot instead of taking it
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if left(ws_id):
            notify(f"Slot {slot}: left workspace {number(ws_id)} before its window opened. "
                   "Click the slot to try again")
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
    if not leaf_files(leaf):
        return fill_slot(ws_id, slot, s, leaf["cmd"], leaf.get("cwd"))
    files, _ = resolve_files(leaf)
    if not files:
        notify(f"Slot {slot}: the saved video isn't there. Is its drive connected?", urgent=True)
        return False
    return play_in(ws_id, slot, s, files)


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


def cmd_load(name, ws, mode):
    data = load_layout(name)
    if not data:
        notify(f"No saved layout '{name}'", urgent=True)
        return 1
    if ws is not None:
        focus_workspace(ws)
        time.sleep(0.15)
    active = hypr_json("activeworkspace")
    ws_id = active["id"]
    if [c for c in clients_on(ws_id) if not c["floating"]]:
        notify(f"Workspace {number(ws_id)} isn't empty. Go to an empty one, or use -w N.", urgent=True)
        return 1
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
    plan = {}
    apps = [l for l in leaves(tree) if l.get("cmd") and not leaf_files(l)]
    if mode == "saved":
        missing = 0
        for l in leaves(tree):
            files, miss = resolve_files(l)
            missing += miss
            if files:
                plan[l["slot"]] = files
        if missing and not plan and not apps:
            notify("None of the saved videos were found. Is their drive connected?", urgent=True)
            return 0
        if missing:
            notify("1 saved video not found: its slot stays empty" if missing == 1
                   else f"{missing} saved videos not found: those slots stay empty")
    elif mode in ("files", "folder"):
        paths = pick(mode == "folder", None, load_state())
        if mode == "folder" and paths:
            paths = folder_videos(paths[0])
            if not paths:
                notify("No videos in that folder", urgent=True)
        if not paths:
            return 0
        plan = spread(paths, total)
    b = Builder(ws_id, total, name, plan, lock)
    b.build(tree, b.open_slot(1))
    if mode == "saved":  # apps still take a slot's place
        set_busy(lock, f"Still starting layout '{name}''s apps on workspace {number(ws_id)}. "
                       "Wait for it to finish.")
        for leaf in apps:
            s = slots_on(ws_id).get(leaf["slot"])
            if s:
                fill_slot(ws_id, leaf["slot"], s, leaf["cmd"], leaf.get("cwd"))
    if mode == "each":
        set_busy(lock, ASKING)
        fill_slots(ws_id, data)
    else:
        focus_first(ws_id)
    lock.close()
    return 0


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

def saved_names():
    return sorted(p.stem for p in LAYOUT_DIR.glob("*.json")
                  if not p.name.startswith(".")) if LAYOUT_DIR.exists() else []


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
        new = (ask_text(f"Rename {name} to › ", "Rename", "edit") or "").strip().replace("/", "-").lstrip(".")
        if new and new != name:
            if (LAYOUT_DIR / f"{new}.json").exists():
                notify(f"There is a layout called {new} already", urgent=True)
            else:
                d = json.loads((LAYOUT_DIR / f"{name}.json").read_text())
                (LAYOUT_DIR / f"{new}.json").write_text(json.dumps({**d, "name": new}, indent=1))
                (LAYOUT_DIR / f"{name}.json").unlink()
        return cmd_menu()
    if choice == RESUME:
        return cmd_resume()
    if choice == save_entry:
        name = ask_text("Layout name › ", "Save", "save")
        name = (name or "").strip().replace("/", "-").lstrip(".")
        return cmd_save(name, None) if name else 0
    return cmd_load(name, None, "ask") if name else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("save"); p.add_argument("name"); p.add_argument("-w", "--workspace", type=int)
    p = sub.add_parser("load"); p.add_argument("name"); p.add_argument("-w", "--workspace", type=int)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--saved", action="store_const", const="saved", dest="mode")
    g.add_argument("--empty", action="store_const", const="empty", dest="mode")
    p = sub.add_parser("fill"); p.add_argument("--pid", type=int)
    sub.add_parser("resume")
    sub.add_parser("list")
    p = sub.add_parser("show"); p.add_argument("name")
    p = sub.add_parser("delete"); p.add_argument("name")
    a = ap.parse_args()
    if a.cmd in (None, "load") and not shutil.which("mpv"):
        notify("hyprlayout needs mpv for its empty slots: install mpv", urgent=True)
        return 1
    try:
        if a.cmd is None:
            return cmd_menu()
        if a.cmd == "save":
            return cmd_save(a.name, a.workspace)
        if a.cmd == "load":
            return cmd_load(a.name, a.workspace, a.mode or "ask")
        if a.cmd == "fill":
            return cmd_fill(a.pid)
        if a.cmd == "resume":
            return cmd_resume()
        if a.cmd == "list":
            print("\n".join(saved_names()))
        elif a.cmd == "show":
            d = json.loads((LAYOUT_DIR / f"{a.name}.json").read_text())
            for leaf in leaves(d["tree"]):
                print(f"{leaf['slot']:>3}  {leaf['w']}x{leaf['h']}+{leaf['x']}+{leaf['y']}  "
                      f"{describe(leaf) or '(empty)'}")
        elif a.cmd == "delete":
            (LAYOUT_DIR / f"{a.name}.json").unlink()
        return 0
    except RuntimeError as e:
        notify(str(e), urgent=True)
        return 1
    except Exception as e:  # run from a keybind or a click: nobody sees a traceback
        notify(f"hyprlayout failed: {type(e).__name__}: {e}", urgent=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
