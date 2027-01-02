"""demo: the desktop on invented data, for the README's and the website's captures. The shell runs on the demo
fixture (QS_FIXTURE=demo) in a sandbox that reaches none of this machine's files, accounts, sessions or network
(demo/sandbox.sh), drawn headless at the size asked, and each surface asked is saved as a screenshot."""
import fcntl
import functools
import getpass
import json
import os
import pwd
import re
import socket
import unicodedata
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from cli.checks import COMMAND, ROOT, SHELL, run
from cli.dev import Refusal, tilde

DEMO = ROOT / "demo"
# On disk: /tmp is in memory, and a run's files are a few megabytes
WORK = Path.home() / ".cache/dots-demo"
QUEUE = Path("/tmp")  # Where this PC's heavy jobs, whatever repo they come from, take turns (turn)
SIZES = {"desktop": (2560, 1440), "laptop": (1920, 1080)}
WALLPAPER = ROOT / "dots/.config/quickshell/ii/assets/images/default_wallpaper.png"
# Each surface's shot: the IPC call that opens it (none for the desktop)
SURFACES = {"desktop": "", "read": "sidebarTab open read", "watch": "sidebarTab open watch",
            "music": "sidebarTab open music", "photos": "sidebarTab open photos", "home": "sidebarTab open home", "server": "sidebarTab open server",
            "github": "sidebarTab open github",
            "right": "sidebarRight open", "emoji": "search emojiToggle"}
NEEDS = {"tesseract": "tesseract", "unshare": "util-linux", "dbus-run-session": "dbus", "kwin_wayland": "kwin", "start-hyprland": "hyprland",
         "qs": "quickshell", "grim": "grim"}
# Stand-ins on the sandbox's PATH for what could reach an account or this machine's personal files: each writes down
# how it was called (calls.log) and fails. Under the fixture nothing calls them, so any line there is a leak to fix.
# Python isn't one: the shell's own helpers (the wallpaper's colours, the clock's place) read only the demo's files,
# and the sandbox has neither network nor the user's files; its calls are written down (python.log) and go on.
SOURCES = ("secret-tool", "curl", "wget", "gh", "bw", "cliphist", "checkupdates", "yay", "whoami",
           "songrec", "ssh", "tailscale", "notify-send", "xdg-open", "wl-copy", "wl-paste", "mpv")
STAND_IN = '#!/bin/sh\nprintf \'%s\\n\' "$(basename "$0") $*" >> "{log}"\nexit 1\n'
PASS_THROUGH = '#!/bin/sh\nprintf \'%s\\n\' "$(basename "$0") $*" >> "{log}"\nexec /usr/bin/$(basename "$0") "$@"\n'
FREE_NEEDED = 2 * 1024 ** 3  # A run takes 1 to 2 GB (measured 26 Dec 2026), and there may be no swap
# The demo's clock, so two runs give the same pixels: a Thursday morning in December, with the day's first event
# ahead. It takes libfaketime; without it the clock is this machine's.
TIME = "2026-12-10 09:12"
FAKETIME = Path("/usr/lib/faketime/libfaketime.so.1")
# Quickshell allocates with jemalloc, which deadlocks with libfaketime before main; glibc's allocator, loaded first,
# stands in for it (demo/hyprland.lua starts the shell the same way)
PRELOAD = f"/usr/lib/libc_malloc_debug.so.0 {FAKETIME}"


@functools.cache
def faketime():
    """Whether libfaketime can give the shell the demo's clock: installed, and Quickshell starts under it as the
    sandbox starts it (PRELOAD); if it hangs, the clock stays this machine's."""
    if not FAKETIME.is_file():
        return False
    try:
        subprocess.run(["qs", "--version"], env={**os.environ, "LD_PRELOAD": PRELOAD, "FAKETIME": f"@{TIME}:00"},
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=5)  # Killed if it hangs
    except subprocess.TimeoutExpired:
        return False
    return True


def clock_note():
    """Why the clock is this machine's, and what would give the demo its own."""
    if FAKETIME.is_file():
        return "libfaketime hangs this Quickshell at start, so the clock is this machine's: two runs differ"
    return "The clock is this machine's, so two runs differ: sudo pacman -S --needed libfaketime gives it the demo's time"
# Notifications in the sidebar, a few minutes old at the demo's time: the app, its icon in the installed theme
# (ICON_THEME), a picture of the shell's own (assets/demo) or none, what it says, and how many minutes ago
ICON_THEME = "breeze-dark"  # KDE's, LGPL; the sandbox sees /usr/share/icons, so nothing of it is copied
# ... or an own library's (its library.json's "notifications", the same fields as lists)
NOTIFICATIONS = [("Thunderbird", "internet-mail", "avatars/user.png", "User",
                  "Still on for climbing at 18:30? I'll bring the rope.", 4),
                 ("Syncthing", "folder-sync", "", "Photos up to date", "1,284 files in sync with nas", 38)]


def size(text):
    if text in SIZES:
        return SIZES[text]
    width, x, height = text.partition("x")
    if not (x and width.isdigit() and height.isdigit() and 640 <= int(width) <= 7680 and 480 <= int(height) <= 4320):
        raise Refusal(f"--size {text}: give desktop ({'x'.join(map(str, SIZES['desktop']))}), laptop "
                      f"({'x'.join(map(str, SIZES['laptop']))}) or WIDTHxHEIGHT", code=2)
    return int(width), int(height)


def available():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) * 1024
    return 0


# The leak check: what each shot says (OCR), against the owner's private terms and what this machine would give away
def private_terms():
    """The private terms tests/test_private_terms.py checks the repo for, from the same place: numbered, as only
    their number may be shown."""
    text = os.environ.get("DOTS_PRIVATE_TERMS", "")
    if not text.strip():
        path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "dots-hyprland/private-terms"
        text = path.read_text() if path.is_file() else ""
    lines = [line.strip() for line in text.splitlines()]
    return {term: f"private term {number}" for number, term in enumerate(lines, 1) if term and not term.startswith("#")}


def lines_of(command):
    result = run(command)
    return result.stdout.splitlines() if result and result.returncode == 0 else []


def machine_terms():
    """What this machine would give away, each with what it is: its user and their name, its host name and home
    folder, the git identity, its saved Wi-Fi networks, its addresses (not a container bridge's) and hardware
    addresses, its DNS search domains (a tailnet's among them), its tailnet's machines, its paired Bluetooth devices
    and the hosts it knows by name (/etc/hosts, ~/.ssh/config), those with a name that names something (named).
    Read here, outside the sandbox, and only read.
    Networks merely in range are left out: a neighbour's named "Internet" or "Home" would match the shell's own
    words."""
    user = getpass.getuser()
    terms = {user: "the user name", socket.gethostname(): "this machine's name", str(Path.home()): "the home folder"}
    real_name = pwd.getpwnam(user).pw_gecos.split(",")[0]
    terms[real_name] = "the user's real name"
    for key in ("user.name", "user.email"):
        for value in lines_of(["git", "config", "--global", key]):
            terms[value] = f"git's {key}"
    for line in lines_of(["nmcli", "-t", "-f", "TYPE,NAME", "connection", "show"]):
        kind, _, name = line.partition(":")
        if kind == "802-11-wireless":
            terms[name.replace("\\:", ":")] = "a Wi-Fi network this machine has saved"
    for line in lines_of(["ip", "-o", "address", "show"]):
        device, address = line.split()[1], line.split()[3].split("/")[0]
        if not address.startswith(("127.", "::1", "fe80")) and not device.startswith(("docker", "br-", "veth")):
            terms[address] = "an address of this machine's"
    for path in Path("/sys/class/net").glob("*/address"):
        address = path.read_text().strip()
        if address and address != "00:00:00:00:00:00":
            terms[address] = "a hardware address of this machine's"
    resolv = Path("/etc/resolv.conf")
    for line in resolv.read_text().splitlines() if resolv.is_file() else []:
        if line.startswith(("search", "domain")):
            # One with a dot names a place (a tailnet's); a single word (a router's "home", "lan") names none
            for domain in (d for d in line.split()[1:] if "." in d.strip(".")):
                terms[domain] = "a DNS search domain of this machine's"
    status = run(["tailscale", "status", "--json"])
    if status and status.returncode == 0:
        try:
            peers = json.loads(status.stdout).get("Peer") or {}
        except ValueError:
            peers = {}
        for peer in peers.values():
            for name in (peer.get("HostName"), (peer.get("DNSName") or "").split(".")[0]):
                if name and named(name):
                    terms[name] = "a machine on this tailnet"
    for line in lines_of(["bluetoothctl", "devices", "Paired"]):
        parts = line.split(" ", 2)
        if len(parts) == 3:
            terms[parts[2]] = "a Bluetooth device paired with this machine"
    hosts = Path("/etc/hosts")
    for line in hosts.read_text().splitlines() if hosts.is_file() else []:
        for name in line.split("#")[0].split()[1:]:
            if named(name) and name not in ("localhost.localdomain", "ip6-localhost", "ip6-loopback"):
                terms[name] = "a host this machine knows by name"
    ssh = Path.home() / ".ssh/config"
    for line in ssh.read_text().splitlines() if ssh.is_file() else []:
        words = line.split()
        if words and words[0].lower() in ("host", "hostname"):
            for name in words[1:]:
                if "*" not in name and named(name):
                    terms[name] = "a host this machine knows by name"
    for name in ("config.json", "fork.json"):  # The shell's own services' addresses, as its settings name them
        path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "illogical-impulse" / name
        try:
            text = path.read_text()
        except OSError:
            continue
        for host in re.findall(r"https?://([^/:\s\"']+)", text):
            if named(host) and not host.endswith(("example.com", "example.org", "google.com", "lens.google.com")):
                terms[host] = "a service's address in the shell's settings"
    return terms


def named(name):
    """Whether a machine's name names something: a plain word (a service's machine called "music", a router's
    "home") is also one of the shell's own words, while one with a digit, a dash or a dot is someone's."""
    return bool(re.search(r"[0-9._-]", name))


def squeeze(text):
    """Lower case, letters and digits only, accents dropped: OCR splits and joins words its own way, and its English
    model mostly reads "Peñalara" as "Penalara"."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^0-9a-z]+", "", plain.lower())


class OcrError(Exception):
    pass


def ocr(shot, blank=False):
    """The shot's lines of text. A shot OCR can't read is an error, never a clean shot; one read with no text in it
    is too, unless it may be BLANK (a hover's crop, such as an emoji's cell)."""
    try:
        result = subprocess.run(["tesseract", str(shot), "-", "--psm", "11"], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise OcrError(f"tesseract took over 2 minutes on {shot.name}")
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    if result.returncode or not (lines or blank):
        raise OcrError(f"tesseract read nothing in {shot.name}: {result.stderr.strip().splitlines()[-1:] or 'no text'}")
    return lines


def leaks(shots, terms, blank=()):
    """Each shot's text, read by OCR, and the terms in it, by what they are. Terms too short to tell from OCR's
    noise (under 4 letters and digits) are left out. A shot in BLANK may hold no text."""
    wanted = {squeeze(term): what for term, what in terms.items() if len(squeeze(term)) >= 4}
    found = []
    for shot in shots:
        # Line by line, so a short term doesn't match across two words of different lines
        lines = [squeeze(line) for line in ocr(shot, shot in blank)]
        found += [{"shot": shot.name, "term": what} for term, what in sorted(wanted.items())
                  if any(term in line for line in lines)]
    return found


def demo_time(text, flag="--time"):
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M")
    except ValueError:
        raise Refusal(f"{flag} {text}: give it as YYYY-MM-DD HH:MM", code=2)


SYSTEM_APPS = Path("/usr/share/applications")  # The sandbox sees these entries, and their icons, as they are


def own_app(entry):
    """Where the icon is of an app installed only for this user (an AppImage), or None: the sandbox hides their home."""
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    try:
        text = (data / f"applications/{entry}.desktop").read_text()
    except OSError:
        return None
    icon = next((line[5:].strip() for line in text.splitlines() if line.startswith("Icon=")), "")
    if icon.startswith("/"):
        return Path(icon) if Path(icon).is_file() else None
    found = [path for path in (data / "icons/hicolor").glob("*/apps/*")
             if path.name in (f"{icon}.png", f"{icon}.svg") and path.is_file()]
    # The largest: a drawing, or by its folder's size (512x512, 256x256@2; one with no size comes after), and one in a
    # single colour (symbolic) only where there is no other
    return max(found, key=lambda path: (path.parts[-3] != "symbolic", path.suffix == ".svg",
                                        int(re.match(r"\d*", path.parts[-3])[0] or 0)), default=None)


def prepare(uid, now, notices=None):
    """A fresh demo home and runtime folder in WORK: the fork's Hyprland, the demo's settings, the stand-ins, and the
    notifications in the sidebar (NOTIFICATIONS, or an own library's)."""
    shutil.rmtree(WORK, ignore_errors=True)
    home, run = WORK / "home", WORK / "run"
    (home / ".config/quickshell/ii").mkdir(parents=True)  # Where the sandbox mounts the checkout's shell
    shutil.copytree(ROOT / "dots/.config/hypr", home / ".config/hypr")
    shutil.copy(DEMO / "hyprland.lua", home / ".config/hypr/demo.lua")
    settings = home / ".config/illogical-impulse"
    settings.mkdir(parents=True)
    shutil.copy(DEMO / "fork.json", settings / "fork.json")
    wallpaper = Path.home() / ".config/quickshell/ii/assets/images/default_wallpaper.png"  # As the sandbox sees it
    (settings / "config.json").write_text((DEMO / "config.json").read_text().replace("WALLPAPER", str(wallpaper)))
    for entry in json.loads((DEMO / "config.json").read_text())["dock"]["pinnedApps"]:
        if not (SYSTEM_APPS / f"{entry}.desktop").is_file() and (icon := own_app(entry)):
            apps = home / ".local/share/applications"  # An entry of the demo's own: theirs holds their paths
            apps.mkdir(parents=True, exist_ok=True)
            shutil.copy(icon, apps / f"{entry}{icon.suffix}")
            (apps / f"{entry}.desktop").write_text(
                f"[Desktop Entry]\nType=Application\nName={entry}\nExec=true\n"
                f"Icon={Path.home() / '.local/share/applications' / (entry + icon.suffix)}\n")
    for folder in ("tmp", "shm", "empty"):  # The sandbox's /tmp, /dev/shm and /run/dbus
        (WORK / folder).mkdir(mode=0o700)
    (run / "out").mkdir(parents=True)
    run.chmod(0o700)
    bin_dir = run / "bin"
    bin_dir.mkdir()
    log = f"/run/user/{uid}/out/calls.log"
    for name in SOURCES:
        (bin_dir / name).write_text(STAND_IN.format(log=log))
        (bin_dir / name).chmod(0o755)
    for name in ("python3", "python"):
        (bin_dir / name).write_text(PASS_THROUGH.format(log=f"/run/user/{uid}/out/python.log"))
        (bin_dir / name).chmod(0o755)
    shutil.copy(DEMO / "bin/nmcli", bin_dir / "nmcli")
    notifications = home / ".cache/quickshell/notifications"
    notifications.mkdir(parents=True)
    (notifications / "notifications.json").write_text(json.dumps([
        {"notificationId": i + 1, "appName": app, "appIcon": icon, "summary": summary, "body": body,
         "image": str(Path.home() / ".config/quickshell/ii/assets/demo" / picture) if picture else "",
         "time": int((now.timestamp() - minutes * 60) * 1000), "urgency": "normal"}
        for i, (app, icon, picture, summary, body, minutes) in enumerate(notices or NOTIFICATIONS)]))
    # end-4's welcome has been seen
    state = home / ".local/state/quickshell/user"
    state.mkdir(parents=True)
    (state / "first_run.txt").write_text("This file is just here to confirm you've been greeted :>\n")
    return run / "out"


def ready():
    """What every run needs before it starts: the tools, OCR's English, and no other run. The lock it
    returns is held while it stays open."""
    missing = [f"{name} ({package})" for name, package in NEEDS.items() if not shutil.which(name)]
    if missing:
        raise Refusal(f"the demo needs {', '.join(missing)}",
                      "sudo pacman -S --needed " + " ".join(sorted({NEEDS[m.split()[0]] for m in missing})))
    if "eng" not in lines_of(["tesseract", "--list-langs"]):  # Without it OCR reads nothing, and the check can't run
        raise Refusal("the leak check needs tesseract's English data", "sudo pacman -S --needed tesseract-data-eng")
    # One run at a time: a second would empty the first one's folder under it
    WORK.parent.mkdir(parents=True, exist_ok=True)
    lock = open(WORK.with_name("dots-demo.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise Refusal("another dots demo is running", "wait for it to end, then run it again")
    return lock


def turn(alone=False):
    """Waits for a turn in the queue all of this PC's heavy jobs share (docs/cli.md has its steps), then refuses if memory
    is low. The gate keeps the order; the lock is shared, as a run takes 1 to 2 GB and fits beside others, unless it needs
    the PC to itself (alone). The turn lasts while the file this returns stays open, so it ends with this process however
    that goes: no child gets the file. Only a command takes one, and one at a time: with a job waiting at the gate, a
    second would wait for the first."""
    kind = fcntl.LOCK_EX if alone else fcntl.LOCK_SH
    try:
        project = (Path.home() / ".config/heavy-job/first").read_text().strip()
    except OSError:
        project = ""
    ahead = project in Path.cwd().parts  # This run is of the project whose jobs go before those that wait
    said = False

    def opened(path, flags):  # Any user's jobs share them; Linux refuses O_CREAT on another user's file in /tmp
        return os.open(path, flags & ~os.O_CREAT if os.path.exists(path) else flags, 0o666)

    def can(file, how):
        nonlocal said
        try:
            fcntl.flock(file, how | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if not said:
                print("Waiting for this PC's other heavy jobs to end (Ctrl+C to give up)", file=sys.stderr, flush=True)
            said = True
            return False

    def take(file, how):
        if not can(file, how):
            fcntl.flock(file, how)
    mask = os.umask(0)
    try:
        lock, gate, first, line = (open(QUEUE / f"heavy-job.{name}", "a", opener=opened) for name in ("lock", "gate", "first", "line"))
    except OSError as why:
        raise Refusal(f"can't open {why.filename}, which this PC's heavy jobs take turns with: {why.strerror}",
                      "whoever owns it: make it a file everyone can write, chmod 666")
    finally:
        os.umask(mask)
    with gate, first, line:  # Closed, each lets go
        if ahead:
            take(first, fcntl.LOCK_SH)
            take(gate, fcntl.LOCK_EX)
            take(lock, kind)
        elif project:  # So that those that wait keep their order as they let one pass
            take(line, fcntl.LOCK_EX)
        mine = ahead
        while not mine:
            take(gate, fcntl.LOCK_EX)
            while True:  # Only who has the gate tries the lock, so trying again loses no place
                mine = can(lock, kind)
                if not can(first, fcntl.LOCK_EX):  # One that goes first waits: it gets the gate and the lock
                    mine = False
                    fcntl.flock(lock, fcntl.LOCK_UN)
                    fcntl.flock(gate, fcntl.LOCK_UN)
                    fcntl.flock(first, fcntl.LOCK_EX)
                    fcntl.flock(first, fcntl.LOCK_UN)
                    break
                fcntl.flock(first, fcntl.LOCK_UN)
                if mine:
                    break
                time.sleep(0.2)
    if available() < FREE_NEEDED:
        raise Refusal(f"only {available() / 1024 ** 3:.1f} GB of memory is free, and this takes 1 to 2 GB",
                      "close something heavy, then run it again")
    return lock


def image(path):
    """--wallpaper's image, or None for the shell's own."""
    if not path:
        return None
    path = Path(path).expanduser()
    if not path.is_file() or path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        raise Refusal(f"--wallpaper {tilde(path)}: give a PNG, JPEG or WebP image", code=2)
    return path


# The night: the day's wallpaper dimmer, less saturated and tinted navy. At 45% the night stills read as near black
# (about half the day's light)
NIGHT = ["-modulate", "65,70,100", "-fill", "#0b1030", "-colorize", "30%"]


def wallpaper_image(wallpaper, width, height, night, dest):
    """The wallpaper cut to the output, as the night's when night."""
    subprocess.run(["magick", str(wallpaper), "-resize", f"{width}x{height}^", "-gravity", "center", "-extent",
                    f"{width}x{height}", *(NIGHT if night else []), str(dest)], check=True, capture_output=True)


def scheme(wallpaper):
    """The scheme the shell's own "auto" picks for an image, from its own script, run as the shell does: with its
    venv's Python, or the system's without one. The script's own fallback where neither can."""
    venv = os.environ.get("ILLOGICAL_IMPULSE_VIRTUAL_ENV") or Path.home() / ".local/state/quickshell/.venv"
    python = shutil.which(f"{venv}/bin/python") or "python3"
    script = ROOT / "dots/.config/quickshell/ii/scripts/colors/scheme_for_image.py"
    found = subprocess.run([python, str(script), str(wallpaper)], capture_output=True, text=True).stdout.strip()
    return found or "scheme-tonal-spot"


def theme(wallpaper, width, height, night):
    """The demo's wallpaper and the colours the shell makes from it, in the demo's home: the image cut to the output,
    darker and bluer at night, and its scheme from matugen with only the shell's template (no hooks, nothing written
    outside the demo's home). Gives the setting that points the shell at it."""
    if not shutil.which("matugen"):
        raise Refusal("the wallpaper's colours need matugen, as the shell's own wallpaper switch does",
                      f"{COMMAND} install, which brings it with the shell's packages")
    dest = WORK / "home/Pictures/wallpaper.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    wallpaper_image(wallpaper, width, height, night, dest)
    colors = WORK / "home/.local/state/quickshell/user/generated/colors.json"
    colors.parent.mkdir(parents=True, exist_ok=True)
    config = WORK / "matugen.toml"
    config.write_text(f"[config]\nversion_check = false\n\n[templates.m3colors]\n"
                      f"input_path = '{ROOT / 'dots/.config/matugen/templates/colors.json'}'\noutput_path = '{colors}'\n")
    result = subprocess.run(["matugen", "image", str(dest), "--config", str(config), "--mode", "dark",
                             "--source-color-index", "0", "--type", scheme(dest), "--quiet"], capture_output=True, text=True)
    if result.returncode or not colors.is_file():
        raise Refusal(f"matugen couldn't make the wallpaper's colours: {result.stderr.strip() or 'no output'}")
    return {"background": {"wallpaperPath": str(Path.home() / "Pictures/wallpaper.png")}}


LIBRARY_IN = ".local/share/dots-demo-library"  # Where an own library goes in the sandbox's home


def library_dir(text):
    """--library's folder: library.json and covers/ (scripts/demo/library.py builds them), and maybe a fork.json of
    settings over the demo's. Kept outside the repo; only the run's folder gets a copy."""
    if text is None:
        return None
    folder = Path(text).expanduser()
    if not (folder / "library.json").is_file():
        raise Refusal(f"--library {text}: no library.json in it",
                      "build one: python3 dots/.config/quickshell/ii/scripts/demo/library.py build FOLDER", code=2)
    try:
        json.loads((folder / "library.json").read_text())
        if (folder / "fork.json").is_file():
            json.loads((folder / "fork.json").read_text())
    except ValueError as e:
        raise Refusal(f"--library {text}: {e}", code=2)
    return folder


def deep_merge(base, over):
    """over's settings on base's, object by object; a list or a value replaces"""
    return {**base, **{key: deep_merge(base[key], value) if isinstance(value, dict) and isinstance(base.get(key), dict)
                       else value for key, value in over.items()}}


def sandbox(width, height, scale, wait, steps, now, timeout=120, venv=None, config=None, wallpaper=None, night=False,
            library=None):
    """Runs the shell in the sandbox on a fresh demo home, then the steps (a bash script of demo/sandbox.sh's shot,
    call, back, hits, record and stop), at the time `now` (None: this machine's clock). Gives the folder they wrote
    into and the calls that reached a stand-in."""
    uid, gid = os.getuid(), os.getgid()
    notices = json.loads((library / "library.json").read_text()).get("notifications") if library else None
    shots_dir = prepare(uid, now or datetime.now(), notices)
    (shots_dir.parent / "steps.sh").write_text(steps)
    if wallpaper or night:
        config = {**theme(wallpaper or WALLPAPER, width, height, night), **(config or {})}
    if library:  # The user's own titles and covers, and their settings over the demo's
        shutil.copytree(library, WORK / "home" / LIBRARY_IN, ignore=shutil.ignore_patterns("picks.json"))
        if (library / "fork.json").is_file():
            fork = WORK / "home/.config/illogical-impulse/fork.json"
            fork.write_text(json.dumps(deep_merge(json.loads(fork.read_text()), json.loads((library / "fork.json").read_text()))))
    if config:  # Settings of its own over the demo's (config.json's keys, a level deep)
        settings = WORK / "home/.config/illogical-impulse/config.json"
        merged = json.loads(settings.read_text())
        for key, value in config.items():
            merged[key] = {**merged.get(key, {}), **value} if isinstance(value, dict) else value
        settings.write_text(json.dumps(merged))
    # Killed with this process, however it dies: its memory must not stay in use once the turn is over
    command = ["setpriv", "--pdeathsig", "KILL",
               "unshare", "--user", "--map-root-user", "--mount", "--net", "--uts", "--pid", "--fork", "--kill-child",
               "bash", str(DEMO / "sandbox.sh"), "outer", str(WORK), str(Path.home()), str(uid), str(gid), str(SHELL),
               str(width), str(height), str(scale), str(wait)]
    # Nothing of the caller's session goes in: no display, no bus, no token
    env = {"PATH": f"/run/user/{uid}/bin:/usr/local/bin:/usr/bin:/bin", "HOME": str(Path.home()),
           "XDG_RUNTIME_DIR": f"/run/user/{uid}", "LANG": "en_GB.UTF-8", "QS_FIXTURE": "demo", "QS_ICON_THEME": ICON_THEME,
           "DBUS_SYSTEM_BUS_ADDRESS": "unix:path=/nonexistent", "XDG_CURRENT_DESKTOP": "Hyprland",
           # Animations by the clock: headless, frames come only as fast as demo/sandbox.sh reads the screen, and Qt
           # would move them a frame's worth each
           "QSG_USE_SIMPLE_ANIMATION_DRIVER": "1"}
    for helper in ("pointer.py", "hovers.py"):  # The sandbox's own pointer, and where it rests
        shutil.copy(DEMO / helper, shots_dir.parent / helper)
    if venv:  # The music playing, the battery and the headphones (demo/fakes.py)
        shutil.copy(DEMO / "fakes.py", shots_dir.parent / "fakes.py")
        env["DEMO_VENV"] = str(venv)
    if library:
        env["QS_FIXTURE_LIBRARY"] = str(Path.home() / LIBRARY_IN)
    if now:  # The sandbox gives it to the shell alone (demo/hyprland.lua), with libfaketime
        env["DEMO_FAKETIME"] = "@" + now.strftime("%Y-%m-%d %H:%M:%S")
    try:
        result = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                timeout=wait + timeout)
    except subprocess.TimeoutExpired:
        raise Refusal("the demo didn't finish in time", f"its logs are in {tilde(shots_dir)}")
    calls_log = shots_dir / "calls.log"
    calls = calls_log.read_text().splitlines() if calls_log.is_file() else []
    log = (shots_dir / "sandbox.log").read_text().strip() if (shots_dir / "sandbox.log").is_file() else ""
    if result.returncode or not log.endswith("done"):
        raise Refusal(f"the demo stopped early: {(log.splitlines() or [result.stderr.strip() or 'no log'])[-1]}",
                      f"its logs are in {tilde(shots_dir)}")
    return shots_dir, calls


def cmd_demo(args, out):
    width, height = size(args.size)
    shots = list(dict.fromkeys(args.open or ["desktop"]))
    if not 0 <= args.wait <= 60:
        raise Refusal(f"--wait {args.wait}: give 0 to 60 seconds", code=2)
    if not 0.5 <= args.scale <= 3:
        raise Refusal(f"--scale {args.scale}: give 0.5 to 3", code=2)
    now = demo_time(args.time) if faketime() else None
    wallpaper = image(args.wallpaper)
    target = Path(args.out).expanduser() if args.out else WORK.with_name("dots-demo-shots")
    if target.resolve().is_relative_to(WORK.resolve()):  # Each run starts by emptying WORK
        raise Refusal(f"--out {tilde(target)}: the next run empties {tilde(WORK)}, so give a folder outside it", code=2)
    plan = {"size": f"{width}x{height}", "scale": args.scale, "shots": shots, "out": str(target),
            "time": args.time if now else "this machine's"}
    if args.dry_run:
        if not args.json:
            out.gap()
            out.row("info", "primary", f"Would save {', '.join(shots)} at {width}x{height} in {tilde(target)}",
                    "the shell on the demo fixture, headless, in a sandbox with no network", under=False)
            out.gap()
        return 0, {"ok": True, "dry_run": True, **plan}
    held = ready(), turn()  # noqa: F841 # To the end
    if not args.json:
        out.gap()
        out.row("info", "primary", f"Starting the demo at {width}x{height}, headless", "about 20 s", under=False)
    # Each panel opened once first: the first opening builds its window, slower than the move the shot waits for
    steps = "".join(f"call {SURFACES[name]}\nsettle\nback\n" for name in shots if SURFACES[name])
    steps += "".join(f"call {SURFACES[name]}\nsettle\nshot {name}\nback\n" if SURFACES[name] else f"shot {name}\n"
                     for name in shots)
    shots_dir, calls = sandbox(width, height, args.scale, args.wait, steps, now, wallpaper=wallpaper,
                               library=library_dir(args.library))
    calls_log = shots_dir / "calls.log"
    if not all((shots_dir / f"{name}.png").is_file() for name in shots):
        raise Refusal("the demo didn't take every shot", f"its logs are in {tilde(shots_dir)}")
    try:
        found = leaks([shots_dir / f"{name}.png" for name in shots], {**machine_terms(), **private_terms()})
    except OcrError as e:
        raise Refusal(f"the leak check couldn't read the shots: {e}", "sudo pacman -S --needed tesseract "
                      f"tesseract-data-eng; the shots are in {tilde(shots_dir)}, unchecked")
    warnings = [] if now else [clock_note()]
    if calls or found:  # Kept where they were made, for a look, and never put where they'd be used
        if not args.json:
            for leak in found:
                out.row("fail", "destructive", f"{leak['shot']} shows {leak['term']}",
                        "find it and give the demo its own", under=False)
            if calls:
                out.row("fail", "destructive", f"{len(calls)} calls reached a stand-in for a personal source",
                        f"{tilde(calls_log)} lists them", under=False)
            out.row("info", "primary", f"Nothing saved in {tilde(target)}", f"the shots are in {tilde(shots_dir)}",
                    under=False)
            out.gap()
        return 1, {"ok": False, **plan, "saved": [], "calls": calls, "leaks": found, "warnings": warnings}
    # Only once every shot is in and checked; in the demo's own folder, an earlier run's shot of another surface goes,
    # as it would pass for this run's (a folder given with --out keeps what isn't this run's)
    target.mkdir(parents=True, exist_ok=True)
    if not args.out:
        for name in SURFACES:
            (target / f"{name}.png").unlink(missing_ok=True)
    saved = []
    for name in shots:
        shutil.copy(shots_dir / f"{name}.png", target / f"{name}.png")
        saved.append(str(target / f"{name}.png"))
    if not args.json:
        for path in saved:
            out.row("pass", "success", f"Saved {tilde(path)}", under=False)
        for warning in warnings:
            text, _, fix = warning.partition(": ")
            out.row("info", "primary", text, fix, under=False)
        out.row("pass", "success", "Nothing personal in the shots", "no stand-in called, and OCR finds none of the "
                "private terms or of this machine's names, networks and addresses", under=False)
        out.gap()
    return 0, {"ok": True, **plan, "saved": saved, "calls": [], "leaks": [], "warnings": warnings}


def register(sub, common):
    s = sub.add_parser("demo", help="screenshots of the desktop on invented data, drawn headless in a sandbox that "
                       "reaches none of your files, accounts or network", parents=[common], allow_abbrev=False)
    s.add_argument("--size", default="desktop", help="desktop (2560x1440), laptop (1920x1080) or WIDTHxHEIGHT")
    s.add_argument("--scale", type=float, default=1.0, help="the output's scale, 1 by default")
    s.add_argument("--open", action="append", choices=list(SURFACES), metavar="SURFACE",
                   help=f"a shot to take, again for more: {', '.join(SURFACES)} (the desktop alone by default)")
    s.add_argument("--time", default=TIME, help=f"the demo's clock, YYYY-MM-DD HH:MM ({TIME}); needs libfaketime")
    s.add_argument("--wait", type=int, default=4, help="seconds to let the shell settle before the first shot")
    s.add_argument("--wallpaper", help="an image of yours as the wallpaper, the colours made from it (the shell's "
                   "own by default); never copied anywhere but the run's folder")
    s.add_argument("--library", help="a folder of your own titles, covers, music and Home readings in place of the "
                   "free set (scripts/demo/library.py builds it); never copied anywhere but the run's folder")
    s.add_argument("--out", help=f"where the shots go ({tilde(WORK.with_name('dots-demo-shots'))} by default)")
    s.set_defaults(fn=cmd_demo)
    from cli import demo_capture  # It builds on this module
    demo_capture.register(s, common)
    return s
