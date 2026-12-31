"""install: makes the choices real. On Arch it installs the modules' packages and builds end-4's meta packages,
copies their files into your home with end-4's modes, runs the setup steps, puts dots on your PATH and restarts the
shell. Each step looks first and acts only on what isn't so yet, then looks again, so a second run has nothing to
do and --dry-run lists what a run would do, changing nothing."""
import filecmp
import grp
import hashlib
import json
import os
import pwd
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from cli import checks, config as configs, dev, ui
from cli.checks import COMMAND, PKGBUILDS, ROOT, run

ENTRY = ROOT / "bin/dots"
BUILDS = ROOT / "cache/pkgbuild"  # makepkg's folders: the checkout's cache, not /tmp, which is often small
SKIP_NAMES = {".git", "__pycache__", ".qmlls.ini"}  # never copied, never removed


class Failed(Exception):
    def __init__(self, message, fix=""):
        super().__init__(message)
        self.message, self.fix = message, fix


@dataclass(frozen=True)
class Probe:
    """What a step found: done, todo (with what doing it means, and act, which does it) or skipped, and why."""
    state: str
    text: str
    act: object = None
    detail: tuple = ()  # each file it would touch, for -v
    fix: str = ""  # for a skipped step: how to do it anyway


def done(text):
    return Probe("done", text)


def todo(text, act, detail=()):
    return Probe("todo", text, act, tuple(detail))


def skipped(text, fix=""):
    return Probe("skipped", text, fix=fix)


@dataclass(frozen=True)
class Step:
    section: str
    label: str
    probe: object  # () -> Probe; it only reads


def home():
    return Path.home()


def xdg(name, default):
    return Path(os.environ.get(name) or home() / default)


def place(path):
    """Where a path under dots/ (or under home, for a setup step) goes: XDG's folders where they are set."""
    for prefix, name in ((".config/", "XDG_CONFIG_HOME"), (".local/share/", "XDG_DATA_HOME"),
                         (".local/state/", "XDG_STATE_HOME")):
        if path.startswith(prefix):
            return xdg(name, prefix.rstrip("/")) / path[len(prefix):]
    return home() / path


def user():
    return pwd.getpwuid(os.getuid()).pw_name


def state():
    return xdg("XDG_STATE_HOME", ".local/state") / "dots"


def listfile():
    return configs.config_folder() / "installed_listfile"


def originals_file():
    """{path: its backup} for each file of yours that install replaced or removed, the first backup of it: what
    uninstall puts back. A later backup of the same path is of dots' own file."""
    return state() / "originals.json"


def packages_file():
    """The packages install added, one a line: the only ones uninstall --packages removes."""
    return state() / "packages"


def hashes_file():
    """{path: what install wrote there} for each file it wrote: uninstall removes a file only while it still holds
    that, and saves one you have changed since."""
    return state() / "hashes.json"


def fingerprint(path):
    """What PATH holds, to tell later whether it changed: a link's target, a file's sha256; None for a folder."""
    if path.is_symlink():
        return "link:" + os.readlink(path)
    if path.is_file():
        with open(path, "rb") as f:
            return "sha256:" + hashlib.file_digest(f, "sha256").hexdigest()
    return None


def read_hashes():
    return json.loads(hashes_file().read_text()) if hashes_file().exists() else {}


def lines(path):
    return path.read_text().splitlines() if path.exists() else []


def read_originals():
    return json.loads(originals_file().read_text()) if originals_file().exists() else {}


class Context:
    """One run: how commands get their terminal and sudo, the backup folder, what was written, which of the files it
    backed up were yours, and the packages it added."""

    def __init__(self, interactive, progress):
        self.interactive = interactive
        self.progress = progress  # a Term for the spinner, or None to stream each command's output (-v, --json)
        self.stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
        self.backup = None
        self.written = []
        self.originals = {}
        self.packages = []
        self.manual = []  # what the person has to do by hand afterwards
        self.current = ""  # the step running, for the spinner
        self.authorized = None  # set once sudo has the password; keeps it fresh until the run ends

    def sudo(self):
        # Outside a terminal there's no one to type a password: sudo fails at once rather than waiting.
        return ["sudo"] if self.interactive else ["sudo", "-n"]

    def authorize(self):
        """sudo's password asked once, before any spinner hides the prompt, and kept fresh while builds run:
        makepkg asks sudo for pacman only at the end of a build that can take longer than sudo remembers it."""
        if self.authorized:
            return
        if not self.interactive:
            # yay and makepkg would ask with no one to answer: each try counts as a wrong password, and three lock the account.
            if subprocess.run(["sudo", "-n", "true"], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
                raise Failed("sudo needs your password", "run it in a terminal, without -y")
        elif subprocess.run(["sudo", "-v"]).returncode:
            raise Failed("sudo didn't get your password")
        self.authorized = threading.Event()

        def refresh(stop):
            while not stop.wait(60):
                subprocess.run(["sudo", "-n", "-v"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)

        threading.Thread(target=refresh, args=(self.authorized,), daemon=True).start()

    def close(self):
        if self.authorized:
            self.authorized.set()

    def sh(self, cmd, input=None, cwd=None, env=None):
        """Run CMD behind a spinner, with the tail of its output if it fails; with -v or --json, its whole output
        on stderr, so --json's stdout stays one object."""
        if not shutil.which(cmd[0]):
            raise Failed(f"{cmd[0]} isn't installed")
        if cmd[0] in ("makepkg", "yay") or self.interactive and cmd[0] == "sudo":
            self.authorize()
        if cmd[0] in ("makepkg", "yay"):
            # makepkg installs with "sudo -k pacman", and -k asks again whatever sudo remembers: behind the spinner,
            # a prompt no one sees. PACMAN_AUTH is makepkg's own setting for the command it uses instead.
            env = {**(os.environ if env is None else env), "PACMAN_AUTH": "sudo"}
            env["CMAKE_BUILD_PARALLEL_LEVEL"] = env.get("CMAKE_BUILD_PARALLEL_LEVEL") or str(build_jobs())
        shown = " ".join(cmd[:4]) + (" …" if len(cmd) > 4 else "")
        if self.progress:
            with self.progress.step(f"{self.current} ({cmd[0]})") as step:
                code = step.follow(cmd, cwd, env=env, input=input)
        else:
            stdin = None if input is not None or self.interactive else subprocess.DEVNULL
            code = subprocess.run(cmd, input=input, stdin=stdin, cwd=cwd, env=env, text=True, stdout=sys.stderr).returncode
        if code:
            raise Failed(f"{shown} exited {code}",
                         "run it in a terminal, without -y, so sudo can ask for your password" if cmd[0] == "sudo"
                         and not self.interactive else "")

    def back_up(self, path):
        """PATH moved into this run's backup folder, under its path from home. A link stays a link."""
        if self.backup is None:
            folder, n = state() / "backups" / self.stamp, 1
            while folder.exists():  # a run in the same second: its own folder, or it would overwrite that one's
                folder, n = folder.with_name(f"{self.stamp}-{n}"), n + 1
            self.backup = folder
        rel = path.relative_to(home()) if path.is_relative_to(home()) else Path(*path.parts[1:])
        dest = self.backup / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        key = os.path.abspath(path)
        if key not in set(lines(listfile())) and key not in read_originals():
            self.originals[key] = str(dest)
        shutil.move(path, dest)
        return dest

    def install(self, cmd, cwd=None):
        """CMD, which installs packages: every one it adds, dependencies included, is recorded, so uninstall
        --packages removes those and never one you had before."""
        before = installed()
        self.sh(cmd, cwd=cwd)
        self.packages += sorted(installed() - before)


# Files

def excluded(rel, excepts):
    text = rel.as_posix()
    return any(part in SKIP_NAMES for part in rel.parts) or any(text == e or text.startswith(e + "/") for e in excepts)


def tree(root, excepts=()):
    """The files and links under ROOT, relative to it, less what's excluded."""
    found = set()
    if root.is_symlink() or not root.is_dir():
        return found
    for folder, dirs, files in os.walk(root):
        at = Path(folder).relative_to(root)
        links = [d for d in dirs if (Path(folder) / d).is_symlink()]
        dirs[:] = [d for d in dirs if d not in links and not excluded(at / d, excepts)]
        found |= {at / name for name in files + links if not excluded(at / name, excepts)}
    return found


def same(a, b):
    if a.is_symlink() or b.is_symlink():
        return a.is_symlink() and b.is_symlink() and os.readlink(a) == os.readlink(b)
    return b.is_file() and (a.stat().st_mode & 0o111) == (b.stat().st_mode & 0o111) and filecmp.cmp(a, b, shallow=False)


def counted(n, what):
    return f"{n} {what}{'s' * (n != 1)}"


def copy(ctx, source, dest):
    """SOURCE over DEST, which is backed up first if it's there."""
    if dest.is_symlink() or dest.exists():
        ctx.back_up(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir() and not source.is_symlink():
        shutil.copytree(source, dest, symlinks=True, ignore=lambda folder, names: [n for n in names if n in SKIP_NAMES])
        ctx.written += [dest / rel for rel in tree(dest)]
    else:
        shutil.copy2(source, dest, follow_symlinks=False)
        ctx.written.append(dest)


def sync_probe(source, dest, excepts):
    """What makes DEST the same as SOURCE: new, changed and gone files (relative paths)."""
    if source.is_file():
        if dest.is_symlink() or not dest.exists():
            return [Path(".")], [], []
        return ([], [], []) if same(source, dest) else ([], [Path(".")], [])
    have, want = tree(dest, excepts), tree(source, excepts)
    new = sorted(r for r in want - have)
    changed = sorted(r for r in want & have if not same(source / r, dest / r))
    return new, changed, sorted(have - want)


def file_step(entry):
    path, mode, excepts = entry["path"], entry["mode"], entry.get("except", [])
    source, dest = ROOT / "dots" / path, place(path)
    shown = dev.tilde(dest)

    def probe():
        if dest.is_symlink() and mode != "skip-if-exists":
            # A link is yours (~/.config/quickshell/ii pointing at a checkout, say): what it points at isn't ours.
            return skipped(f"{shown} is a link to {dev.tilde(Path(os.readlink(dest)))}, so it's left alone")
        if mode == "skip-if-exists":
            if dest.is_symlink() or dest.exists():
                return done(f"{shown} is there, and stays as it is")
            return todo(f"copy {shown}", lambda ctx: copy(ctx, source, dest))
        if mode == "soft-backup":
            if dest.exists() and not same(source, dest):
                new = dest.with_name(dest.name + ".new")
                if new.exists() and same(source, new):
                    return done(f"{shown} is yours; the new one waits beside it as {new.name}")
                return todo(f"put the new {dest.name} beside yours as {new.name}", lambda ctx: copy(ctx, source, new))
            if dest.exists():
                return done(f"{shown} is up to date")
            return todo(f"copy {shown}", lambda ctx: copy(ctx, source, dest))
        new, changed, gone = sync_probe(source, dest, excepts)
        if mode == "update":
            gone = []  # what else is there is another tool's, or yours
        if not (new or changed or gone):
            return done(f"{shown} is up to date")
        parts = [f"copy {counted(len(new), 'file')}"] * bool(new) + \
            [f"replace {counted(len(changed), 'file')}"] * bool(changed) + [f"remove {counted(len(gone), 'file')}"] * bool(gone)
        backed = " (backing up what it replaces or removes)" if changed or gone else ""

        def act(ctx):
            for rel in gone:
                ctx.back_up(dest / rel)
                folder = (dest / rel).parent
                while folder != dest and folder.is_dir() and not any(folder.iterdir()):
                    folder.rmdir()
                    folder = folder.parent
            for rel in new + changed:
                copy(ctx, source / rel, dest / rel)

        if source.is_file():
            return todo(f"replace {shown} (backing yours up)" if changed else f"copy {shown}", act)
        detail = [f"copy {r}" for r in new] + [f"replace {r}" for r in changed] + [f"remove {r}" for r in gone]
        return todo(f"{', '.join(parts)} in {shown}{backed}", act, detail)

    return Step("Files", path, probe)


# Packages

def build_jobs():
    """How many files a build compiles at once: one per core, and no more than fit in the free memory. One of Quickshell's
    takes up to 0.9 GB, and by itself ninja starts two more than there are cores: with 6 and 4 GB, Linux killed it."""
    cores = len(os.sched_getaffinity(0))
    try:
        free = next(int(line.split()[1]) for line in Path("/proc/meminfo").read_text().splitlines()
                    if line.startswith("MemAvailable:"))
    except (OSError, StopIteration):
        return cores
    return max(1, min(cores, free // 1024 ** 2))


def installed():
    r = run(["pacman", "-Qq"], timeout=30)
    return set(r.stdout.split()) if r and r.returncode == 0 else set()


def missing(names):
    r = run(["pacman", "-T", *names])
    return r.stdout.split() if r else list(names)


def in_repos(name):
    r = run(["pacman", "-Si", name])
    return bool(r) and r.returncode == 0


def read_pkgbuild(folder):
    """A PKGBUILD's name, version, whether pkgver() makes its version at build time, and its depends."""
    script = ('source ./PKGBUILD; printf "%s\\n" "$pkgname" "${epoch:+$epoch:}$pkgver-$pkgrel" "$(type -t pkgver)" '
              '"${depends[@]}"')
    r = subprocess.run(["bash", "-c", script], cwd=PKGBUILDS / folder, capture_output=True, text=True, timeout=10)
    if r.returncode:
        raise checks.ManifestError(f"packages/arch/{folder}/PKGBUILD doesn't load: {r.stderr.strip()}")
    name, version, kind, *depends = r.stdout.splitlines()
    return name, version, kind == "function", [d for d in depends if d]


def pkgbuild_step(folder):
    def probe():
        name, version, dynamic, depends = read_pkgbuild(folder)
        r = run(["pacman", "-Q", name])
        if not r or r.returncode:
            return todo(f"build and install {name}", lambda ctx: build(ctx, folder, depends))
        lacking = missing(depends) if depends else []
        if lacking:
            return todo(f"install what {name} needs ({', '.join(lacking)}) and rebuild it",
                        lambda ctx: build(ctx, folder, depends))
        installed = r.stdout.split()[-1]
        if not dynamic and installed != version:
            return todo(f"update {name} from {installed} to {version}", lambda ctx: build(ctx, folder, depends))
        return done(f"{name} {installed} installed")

    return Step("Packages", folder, probe)


def leftover_step(module):
    """What an opt-in module put on the system, taken away once it's off."""
    def probe():
        left = checks.leftover(module.pkgbuilds)
        if not left:
            return done("off, and nothing of it is here")
        return todo(f"remove {', '.join(left)}, as it's off",
                    lambda ctx: ctx.sh([*ctx.sudo(), "pacman", "-R", "--noconfirm", *left]))

    return Step("Packages", module.title, probe)


def remove(path):
    """PATH and everything in it, though makepkg leaves its pkg folder unreadable (mode 111)."""
    if not path.exists():
        return
    for folder, dirs, _ in os.walk(path):  # top down: each folder is opened up before the walk goes in
        for d in dirs:
            if not os.path.islink(os.path.join(folder, d)):
                os.chmod(os.path.join(folder, d), 0o700)
    shutil.rmtree(path)


def build(ctx, folder, depends):
    """As end-4's install-local-pkgbuild builds it: its depends through yay as dependencies, then makepkg -Afsi,
    in a copy of its folder so the checkout stays clean."""
    if depends:
        ctx.install(["yay", "-S", "--sudoloop", "--needed", "--noconfirm", "--asdeps", *depends])
    where = BUILDS / folder
    remove(where)
    shutil.copytree(PKGBUILDS / folder, where)
    ctx.install(["makepkg", "-Afsi", "--noconfirm"], cwd=where)
    remove(where)


def install_yay(ctx):
    """end-4's install-yay: yay-bin from the AUR, built with makepkg."""
    ctx.install([*ctx.sudo(), "pacman", "-S", "--needed", "--noconfirm", "base-devel", "git"])
    where = BUILDS / "yay-bin"
    remove(where)
    where.parent.mkdir(parents=True, exist_ok=True)
    ctx.sh(["git", "clone", "--depth", "1", "https://aur.archlinux.org/yay-bin.git", str(where)])
    ctx.install(["makepkg", "-si", "--noconfirm"], cwd=where)
    remove(where)


def package_steps(names, folders):
    aur = lambda: [n for n in missing(names) if not in_repos(n)]

    def repo_probe():
        lacking = [n for n in missing(names) if in_repos(n)]
        if not lacking:
            return done(f"all {len(names)} from Arch's repos installed")
        return todo(f"install {', '.join(lacking)} with pacman", lambda ctx: ctx.install(
            [*ctx.sudo(), "pacman", "-S", "--needed", "--noconfirm", *lacking]))

    def yay_probe():
        if shutil.which("yay"):
            return done("yay is installed")
        if not aur() and all(s.probe().state == "done" for s in builds):
            return done("not needed: nothing comes from the AUR")
        return todo("install yay, end-4's helper for the AUR's packages", install_yay)

    def aur_probe():
        lacking = [n for n in aur() if n != "yay"]
        if not lacking:
            return done("nothing to install from the AUR")
        return todo(f"install {', '.join(lacking)} with yay", lambda ctx: ctx.install(
            ["yay", "-S", "--sudoloop", "--needed", "--noconfirm", *lacking]))

    builds = [pkgbuild_step(f) for f in folders]
    return [Step("Packages", "From Arch's repos", repo_probe), Step("Packages", "yay", yay_probe),
            Step("Packages", "From the AUR", aur_probe), *builds]


# Setup steps, as end-4's 2.setups.sh has them

def output(cmd):
    r = run(cmd)
    return r.stdout.strip() if r and r.returncode == 0 else None


def setup_venv(raw):
    path, requirements = place(raw["path"]), ROOT / raw["requirements"]
    stamp = path / "dots-requirements.txt"  # the requirements it was last installed from

    def act(ctx):
        if not (path / "bin/python").exists():
            ctx.sh(["uv", "venv", "--prompt", ".venv", str(path), "-p", raw["python"]],
                   env=dict(os.environ, UV_NO_MODIFY_PATH="1"))
            ctx.written.append(path)
        ctx.sh(["uv", "pip", "install", "--python", str(path / "bin/python"), "-r", str(requirements)])
        shutil.copyfile(requirements, stamp)

    def probe():
        if (path / "bin/python").exists() and stamp.is_file() and filecmp.cmp(stamp, requirements, shallow=False):
            return done(f"in {dev.tilde(path)}")
        return todo(f"install them in {dev.tilde(path)} with uv", act)

    return probe


def setup_font(raw):
    family, dest = raw["family"], place(raw["to"])
    source = ROOT / "cache" / raw["repo"].rstrip("/").rpartition("/")[2]

    def act(ctx):
        if not (source / ".git").exists():
            ctx.sh(["git", "clone", "--depth", "1", raw["repo"], str(source)])
        for rel in tree(source):
            if not (dest / rel).exists() or not same(source / rel, dest / rel):
                copy(ctx, source / rel, dest / rel)
        ctx.sh(["fc-cache", "-f"])

    def probe():
        families = output(["fc-list", ":", "family"]) or ""
        if family in {name.strip() for line in families.splitlines() for name in line.split(",")}:
            return done("installed")
        return todo(f"download it from {raw['repo']} into {dev.tilde(dest)}", act)

    return probe


def setup_groups(raw):
    names, me = raw["names"], user()

    def member(group):
        try:
            g = grp.getgrnam(group)
        except KeyError:
            return False
        return me in g.gr_mem or pwd.getpwnam(me).pw_gid == g.gr_gid

    def probe():
        absent = [g for g in names if not group_exists(g)]
        outside = [g for g in names if not member(g)]
        if not outside:
            return done(f"you're in {', '.join(names)}")

        def act(ctx):
            for g in absent:
                ctx.sh([*ctx.sudo(), "groupadd", g])
            ctx.sh([*ctx.sudo(), "usermod", "-aG", ",".join(outside), me])
            ctx.manual.append("log out and back in, so your new groups count")

        made = f"make the {', '.join(absent)} group{'s' * (len(absent) > 1)} and " if absent else ""
        return todo(f"{made}add you to {', '.join(outside)} (it counts from your next login)", act)

    return probe


def group_exists(name):
    try:
        grp.getgrnam(name)
        return True
    except KeyError:
        return False


def setup_kernel_module(raw):
    name = raw["name"]
    conf = Path("/etc/modules-load.d") / f"{name}.conf"

    def probe():
        if conf.is_file() and name in conf.read_text().split():
            return done(f"loaded at boot ({conf})")
        return todo(f"load it at boot ({conf})", lambda ctx: ctx.sh([*ctx.sudo(), "tee", str(conf)], input=name + "\n"))

    return probe


def setup_service(raw):
    name, scope = raw["name"], raw["scope"]

    def systemctl(ctx=None):
        if scope == "system":
            return [*(ctx.sudo() if ctx else []), "systemctl"]
        if os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
            return ["systemctl", "--user"]
        # Logged in with su or ssh, there's no user bus to ask: systemd's machine manager reaches it.
        return [*(ctx.sudo() if ctx else ["sudo", "-n"]), "systemctl", f"--machine={user()}@.host", "--user"]

    def probe():
        if not Path("/run/systemd/system").is_dir():
            return skipped("systemd isn't running here (a container?), so it can't be turned on")
        if output([*systemctl(), "is-enabled", name]) == "enabled":
            return done("on")
        return todo(f"turn it on (systemctl{' --user' * (scope == 'user')} enable --now {name})",
                    lambda ctx: ctx.sh([*systemctl(ctx), "enable", "--now", name]))

    return probe


def session_bus():
    """Whether a session bus is there to write to: where nothing starts one (a container), gsettings can't."""
    address = os.environ.get("DBUS_SESSION_BUS_ADDRESS")
    if not address:
        return Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "bus").is_socket()
    path = next((part.partition("=")[2] for part in address.partition(":")[2].split(",")
                 if address.startswith("unix:") and part.startswith("path=")), None)
    return path is None or Path(path).is_socket()


def setup_gsettings(raw):
    schema, key, value = raw["schema"], raw["key"], raw["value"]

    def probe():
        if not session_bus():
            return skipped("no session bus here (a container?) for gsettings to write to",
                           f"dbus-run-session -- {COMMAND} install")
        now = output(["gsettings", "get", schema, key])
        if now is not None and now.strip("'") == value:
            return done(value)
        return todo(f"set it to {value}", lambda ctx: ctx.sh(["gsettings", "set", schema, key, value]))

    return probe


def setup_kconfig(raw):
    where = ["--file", raw["file"], "--group", raw["group"], "--key", raw["key"]]

    def probe():
        if output(["kreadconfig6", *where]) == raw["value"]:
            return done(raw["value"])
        return todo(f"set it to {raw['value']}", lambda ctx: ctx.sh(["kwriteconfig6", *where, raw["value"]]))

    return probe


SETUP = {"venv": setup_venv, "font": setup_font, "groups": setup_groups, "kernel-module": setup_kernel_module,
         "service": setup_service, "gsettings": setup_gsettings, "kconfig": setup_kconfig}


# dots on PATH

def bin_folder():
    return Path(os.environ.get("XDG_BIN_HOME") or home() / ".local/bin")


def link_step():
    link = bin_folder() / "dots"

    def probe():
        if link.is_symlink() and link.resolve() == ENTRY.resolve():
            return done(f"{dev.tilde(link)} runs this checkout's bin/dots")
        if (link.exists() or link.is_symlink()) and not (link.is_symlink() and link.resolve().name == "dots"):
            return skipped(f"{dev.tilde(link)} is something else, so it's left alone")
        return todo(f"link {dev.tilde(link)} to {dev.tilde(ENTRY)}", lambda ctx: (dev.point(link, ENTRY),
                                                                                    ctx.written.append(link)))

    return Step("dots on your PATH", "dots", probe)


# The plan

def plan(modules, off, arch, packages_only=False):
    names = list(dict.fromkeys(p for m in modules for p in m.packages))
    folders = [f for m in modules for f in m.pkgbuilds]
    # What is off goes first: taking a permission back doesn't wait for a download or a build that may fail
    steps = [*(leftover_step(m) for m in off if m.opt_in), *package_steps(names, folders)] if arch else []
    if packages_only:
        return steps
    steps += [file_step(entry) for m in modules for entry in m.files]
    if arch:
        for m in modules:
            for raw in m.setup:
                steps.append(Step("Setup", raw["does"], SETUP[raw["run"]](raw)))
    return steps + [link_step()]


def record(ctx):
    """What the step did, for uninstall: the files written, added to end-4's installed_listfile; which backups hold
    your own files; and the packages added."""
    before = set(lines(listfile()))
    after = before | {os.path.abspath(p) for p in ctx.written}
    if after != before:
        configs.write_atomic(listfile(), "\n".join(sorted(after)) + "\n")
    written = {os.path.abspath(p): fingerprint(Path(p)) for p in ctx.written}
    if written:
        configs.write_atomic(hashes_file(), json.dumps(read_hashes() | written, indent=1) + "\n")
    if ctx.originals:
        configs.write_atomic(originals_file(), json.dumps(read_originals() | ctx.originals, indent=1) + "\n")
    added = [p for p in ctx.packages if p not in lines(packages_file())]
    if added:
        configs.write_atomic(packages_file(), "\n".join(lines(packages_file()) + added) + "\n")
    ctx.written, ctx.originals, ctx.packages = [], {}, []


def restart(ctx, changed, dry_run):
    """The shell restarted from Hyprland, as bin/dots restart does, when this run changed something."""
    if not changed:
        return done("nothing changed, so it keeps running")
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return skipped("Hyprland isn't running here: the shell starts with your next Hyprland login")
    if dry_run:
        return todo(f"restart it from Hyprland ({COMMAND} restart)", None)
    try:
        dev.refuse_if_locked()
        failure = dev.restart_shell()["failure"]
    except dev.Refusal as e:
        return skipped(f"{e.message}; {e.fix}, then {COMMAND} restart")
    if failure:
        return skipped(f"restarted, but it doesn't load: {failure}", f"qs -c {dev.CONFIG} in a terminal shows the rest")
    return Probe("changed", "restarted from Hyprland")


def refuse(args, out, stops):
    """install doesn't run: doctor's errors that it can't put right itself, each with its fix."""
    nxt = list(dict.fromkeys(p["fix"] for p in stops)) + [f"{COMMAND} install again, or {COMMAND} install --force to "
                                                          "install with these still open"]
    if not args.json:
        out.gap()
        out.lines(f"Install stops at what {COMMAND} doctor found", "bold")
        for p in stops:
            out.row("error", "destructive", p["message"], p["fix"])
        out.gap()
        out.row("dot", "border", "Next: " + "; ".join(nxt[-1:]), under=False)
        out.gap()
    return 1, {"ok": False, "dry_run": args.dry_run, "refused": True, "steps": [], "problems": stops, "next": nxt}


MARKS = {"done": ("pass", "success"), "todo": ("info", "primary"), "changed": ("pass", "success"),
         "skipped": ("dot", "border"), "failed": ("error", "destructive")}


def cmd_install(args, out):
    config = configs.Config()
    if not config.exists["fork"]:
        raise dev.Refusal("there are no choices to install yet", f"{COMMAND} init chooses the modules first")
    shapes = ROOT / dev.SHAPES
    if not shapes.is_dir() or not any(shapes.iterdir()):
        raise dev.Refusal("the shell's shapes submodule isn't set up, and the shell can't load without it",
                          f"git -C {dev.tilde(ROOT)} submodule update --init --recursive")
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") and not args.dry_run:
        dev.refuse_if_locked()  # the shell reloads as its files are copied, and a reload under the lock ends it
    known = checks.load_modules(config=config)
    modules, off = [m for m in known if m.on], [m for m in known if not m.on]
    if not args.force and not args.packages_only:
        stops = checks.stops_install(checks.check_modules(modules, config))
        if stops:
            return refuse(args, out, stops)
    arch = bool(shutil.which("pacman"))
    tty = lambda stream: getattr(stream, "isatty", lambda: False)()
    progress = None if args.json or args.verbose else \
        ui.Term(ui.detect(os.environ, tty(sys.stderr), no_color=args.no_color), sys.stderr)
    ctx = Context(tty(sys.stdin) and tty(sys.stderr) and not args.json and not args.yes and "CI" not in os.environ,
                  progress)
    results, failed, section = [], None, None

    def show(step_section, label, state, text, fix="", detail=()):
        nonlocal section
        results.append({"section": step_section, "label": label, "state": state, "text": text,
                        **({"fix": fix} if fix else {}), **({"files": list(detail)} if detail else {})})
        if args.json or (state == "done" and not args.verbose):
            return
        if step_section != section:
            out.gap()
            out.lines(step_section, "bold")
            section = step_section
        what = {"todo": "Would ", "changed": "Done: "}.get(state, "") + text
        what = what[0].upper() + what[1:]
        out.row(*MARKS[state], f"{label}: {what}", fix)
        for line in detail if args.verbose else ():
            out.lines(line, "muted-foreground", first=" " * 9, indent=9)

    if not arch:
        show("Packages", "Packages", "skipped", f"pacman isn't here, and only Arch's packages are installed: "
             f"{COMMAND} doctor lists what's missing, for you to install")
        if not args.packages_only:
            show("Setup", "Setup", "skipped", "end-4's setup steps are for Arch, so they're left out")
    for step in plan(modules, off, arch, args.packages_only):
        try:
            found = step.probe()
            if found.state != "todo" or args.dry_run:
                show(step.section, step.label, found.state, found.text, found.fix, found.detail)
                continue
            ctx.current = f"{step.label}: {found.text[0].upper()}{found.text[1:]}"
            if not args.json and not progress:
                print(f"{ctx.current}…", file=sys.stderr)
            found.act(ctx)
            after = step.probe()
            if after.state == "todo":
                raise Failed(f"it didn't take: {after.text} is still to do")
            show(step.section, step.label, "changed", found.text, detail=found.detail)
        except Failed as e:
            failed = e
            show(step.section, step.label, "failed", e.message, e.fix)
            break
        except (OSError, subprocess.SubprocessError, checks.ManifestError) as e:
            failed = Failed(str(e))
            show(step.section, step.label, "failed", str(e))
            break
        finally:
            record(ctx)
    ctx.close()
    changed = any(r["state"] in ("changed", "todo") for r in results)
    if not failed and not args.packages_only:
        found = restart(ctx, changed, args.dry_run)
        show("The shell", "Restart", found.state, found.text)
    nxt = []
    if failed:
        nxt.append(failed.fix or f"fix what stopped it, then {COMMAND} install again: it picks up where it stopped")
    nxt.append(f"{COMMAND} doctor")
    if not args.json:
        out.gap()
        if ctx.backup:
            out.row("dot", "border", f"What it replaced is in {dev.tilde(ctx.backup)}", under=False)
        if failed:
            out.row("error", "destructive", f"Stopped at {results[-1]['label']}", under=False)
        elif args.dry_run:
            out.row("info", "primary", "Nothing changed (--dry-run)" if changed else "Nothing to do", under=False)
        else:
            out.row("pass", "success", "Installed" if changed else "Nothing to do: everything is in place", under=False)
        if ctx.manual:
            out.row("warning", "warning", "By hand: " + "; ".join(ctx.manual), under=False)
        out.row("dot", "border", "Next: " + "; ".join(nxt), under=False)
        out.gap()
    return 1 if failed else 0, {"ok": not failed, "dry_run": args.dry_run, "arch": arch, "changed": changed and not
                                args.dry_run, "steps": results, "backup": str(ctx.backup) if ctx.backup else None,
                                "next": nxt, "manual": ctx.manual}
