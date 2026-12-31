"""The modules' manifests and doctor's checks. Every check only reads the machine."""
import base64
import hashlib
import http.client
import json
import os
import re
import secrets
import shutil
import ssl
import socket
import subprocess
import tempfile
import threading
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path

from cli import config as configs

ROOT = Path(__file__).resolve().parents[1]
COMMAND = "bin/dots"  # how every message names the CLI: bin/dots in the checkout, until install puts dots on PATH
MODULES = ROOT / "modules"
SHELL = ROOT / "dots/.config/quickshell/ii"

# Each check kind: the keys it needs besides kind and label, and those it may have. url, token, user, page and a
# file's path name the module's own questions, whose answers the check reads and whose config set it gives as the fix.
KINDS = {"package": ({"names", "fix"}, set()), "font": ({"family", "fix"}, set()), "submodule": ({"path", "fix"}, set()),
         "bus-name": ({"name", "fix"}, set()), "command": ({"run", "fix"}, set()), "file": ({"path"}, set()),
         "http": ({"url"}, set()), "status-page": ({"url", "page"}, set()),
         "auth": ({"url", "token", "scheme", "path"}, {"user"})}
ASKED = {"file": ("path",), "http": ("url",), "status-page": ("url", "page"),
         "auth": ("url", "token", "user")}  # the keys that name a question
TIMEOUT = 4  # seconds for each address and each keyring lookup
DEADLINE = 10  # seconds doctor waits for all its checks together; they run at once, so most take far less
MODULE_KEYS = {"title", "icon", "tagline", "summary", "uses", "group", "always", "on", "opt_in", "requires", "packages",
               "pkgbuilds", "files", "setup", "ask", "check"}
GROUPS = ("Your desktop", "Your media", "Your own server", "For developers")  # in the order listed
ASK_KEYS = {"name", "to", "label", "help", "example", "pattern", "optional", "unless", "with", "list"}
PKGBUILDS = ROOT / "packages/arch"  # end-4's meta packages, one folder each
# How install copies a path under dots/: sync makes it the same (backing up what it replaces or removes),
# update copies and replaces the repo's files but removes nothing (for a folder other tools write to too),
# soft-backup leaves a changed file and puts the new one beside it as .new, skip-if-exists copies it only once.
FILE_MODES = {"sync", "update", "soft-backup", "skip-if-exists"}
# A [[setup]] step has the standard's when, run and does: run names one of these built-in steps (cli/install.py),
# each with its own keys besides, and when is install, the one time dots runs a step.
SETUP_KINDS = {"venv": {"path", "requirements", "python"}, "groups": {"names"}, "kernel-module": {"name"},
               "service": {"name", "scope"}, "gsettings": {"schema", "key", "value"},
               "kconfig": {"file", "group", "key", "value"}, "font": {"family", "repo", "to"}}


class ManifestError(Exception):
    pass


@dataclass(frozen=True)
class Check:
    module: str
    kind: str
    label: str
    fix: str
    args: dict


@dataclass(frozen=True)
class Ask:
    """One question a module asks: its answer goes to `to`. config get and set know it as <module>.<name>."""
    module: str
    name: str
    to: configs.Target
    label: str
    help: str = ""
    example: str = ""
    pattern: str = ""
    optional: bool = False
    list: bool = False  # a list of strings, typed with commas between
    unless: str = ""  # another of the module's questions, whose answer does instead of this one's
    with_: str = ""  # another of them, without whose answer this one isn't asked (a login, and its server's address)

    @property
    def key(self):
        return f"{self.module}.{self.name}"

    @property
    def fix(self):
        return f"{COMMAND} config set {self.key} " + ("-" if self.to.secret else "<value>")


@dataclass(frozen=True)
class Module:
    name: str
    title: str
    icon: str
    tagline: str
    group: str
    always: bool
    packages: tuple
    checks: tuple
    pkgbuilds: tuple = ()
    files: tuple = ()  # ({path, mode, except}), path under dots/
    setup: tuple = ()  # ({kind, ...}), as SETUP_KINDS has them
    summary: str = ""
    on_key: configs.Target = None  # the shell's own setting that says whether it's on
    requires: tuple = ()
    asks: tuple = ()
    opt_in: bool = False  # only on by its own name, and its packages go when it's off (a permission)
    on: bool = False  # as the config has it, from resolve()


def needed(ask, module, config):
    """Whether MODULE lacks something without ASK's answer: not an optional one, nor one another's answer stands in for,
    nor one that only goes with another still unanswered."""
    answered = {a.name for a in module.asks if config.is_set(a.to)}
    return not ask.optional and ask.unless not in answered and (not ask.with_ or ask.with_ in answered)


def resolve(module, config):
    """MODULE with whether it's on, from its on-key. One not in its file is as the shell reads it, its declared default,
    in a fork.json from since modules (the shell writes their "modules" block in it). A config from before modules
    has none: then a module is on when it asks nothing of the files, or when one of its questions there is answered.
    Without a fork.json, only what end-4's config.json turns on (Weather) is on besides Desktop."""
    if module.always:
        return replace(module, on=True)
    value = config.get(module.on_key)
    if value is None and module.opt_in:
        value = False
    if value is None and config.get(configs.Target("fork", "modules")) is not None:
        value = configs.shell_defaults(module.on_key.kind).get(module.on_key.path)
    if value is None:
        settings = [a for a in module.asks if not a.to.secret]
        value = config.exists["fork"] and (not settings or any(config.is_set(a.to) for a in settings))
    return replace(module, on=bool(value))


def parse_module(name, data):
    """A module from its manifest's TOML, refusing what it doesn't know, so a typo fails here and not as a check
    that silently never runs."""
    def need(table, key, kind, where):
        if not isinstance(table.get(key), kind):
            raise ManifestError(f"modules/{name}.toml: {where}{key} must be a {kind.__name__}")
        return table[key]

    unknown = set(data) - MODULE_KEYS
    if unknown:
        raise ManifestError(f"modules/{name}.toml: unknown keys {', '.join(sorted(unknown))}")
    packages = tuple(data.get("packages", []))
    checks = []
    if packages:
        checks.append(Check(name, "package", "Packages", "sudo pacman -S --needed {missing}", {"names": list(packages)}))
    pkgbuilds = tuple(data.get("pkgbuilds", []))
    for folder in pkgbuilds:
        if not (PKGBUILDS / folder / "PKGBUILD").is_file():
            raise ManifestError(f"modules/{name}.toml: pkgbuilds: there's no packages/arch/{folder}/PKGBUILD")
    if pkgbuilds:
        checks.append(Check(name, "package", "end-4's desktop packages", f"{COMMAND} install builds them from "
                            "packages/arch", {"names": list(pkgbuilds)}))
    files = tuple(data.get("files", []))
    for i, raw in enumerate(files):
        where = f"files {i + 1}: "
        if set(raw) - {"path", "mode", "except"} or not {"path", "mode"} <= set(raw):
            raise ManifestError(f"modules/{name}.toml: {where}takes path, mode and except")
        if raw["mode"] not in FILE_MODES:
            raise ManifestError(f"modules/{name}.toml: {where}mode {raw['mode']!r} is none of {', '.join(sorted(FILE_MODES))}")
        source = ROOT / "dots" / raw["path"]
        if not raw["path"].startswith((".config/", ".local/share/")) or not source.exists():
            raise ManifestError(f"modules/{name}.toml: {where}there's no dots/{raw['path']} under .config or .local/share")
        if raw.get("except") and not (raw["mode"] in ("sync", "update") and source.is_dir()):
            raise ManifestError(f"modules/{name}.toml: {where}except is for a folder in sync or update mode")
        if raw["mode"] == "soft-backup" and source.is_dir():
            raise ManifestError(f"modules/{name}.toml: {where}soft-backup is for a file, not a folder")
    setup = tuple(data.get("setup", []))
    for i, raw in enumerate(setup):
        where = f"setup {i + 1}: "
        kind = need(raw, "run", str, where)
        if kind not in SETUP_KINDS:
            raise ManifestError(f"modules/{name}.toml: {where}run {kind!r} is none of {', '.join(SETUP_KINDS)}")
        if need(raw, "when", str, where) != "install":
            raise ManifestError(f"modules/{name}.toml: {where}when is install, the one time dots runs a step")
        need(raw, "does", str, where)
        if set(raw) - {"when", "run", "does"} != SETUP_KINDS[kind]:
            raise ManifestError(f"modules/{name}.toml: {where}a {kind} step takes when, run, does and "
                                f"{', '.join(sorted(SETUP_KINDS[kind]))}")
    raw_checks = data.get("check", [])

    def target(text, where, kinds):
        try:
            found = configs.parse_target(text)
        except ValueError as e:
            raise ManifestError(f"modules/{name}.toml: {where}{e}") from None
        if found.kind not in kinds:
            raise ManifestError(f"modules/{name}.toml: {where}{text} must be one of {', '.join(k + ':' for k in kinds)}")
        return found

    settings = ("fork", "end4")
    asks = []
    for i, raw in enumerate(data.get("ask", [])):
        where = f"ask {i + 1}: "
        unknown = set(raw) - ASK_KEYS
        if unknown:
            raise ManifestError(f"modules/{name}.toml: {where}unknown keys {', '.join(sorted(unknown))}")
        asks.append(Ask(name, need(raw, "name", str, where), target(need(raw, "to", str, where), where, configs.KINDS),
                        need(raw, "label", str, where), raw.get("help", ""), raw.get("example", ""),
                        raw.get("pattern", ""), bool(raw.get("optional")), bool(raw.get("list")), raw.get("unless", ""),
                        raw.get("with", "")))
        if asks[-1].list and asks[-1].to.secret:
            raise ManifestError(f"modules/{name}.toml: {where}a secret is one value, not a list")
    if len({a.name for a in asks}) < len(asks):
        raise ManifestError(f"modules/{name}.toml: two questions share a name")
    by_name = {a.name: a for a in asks}
    for a in asks:
        for key, other in (("unless", a.unless), ("with", a.with_)):
            if other and other not in by_name:
                raise ManifestError(f"modules/{name}.toml: {a.name}'s {key} names no question: {other!r}")
    for i, raw in enumerate(raw_checks):
        where = f"check {i + 1}: "
        kind = need(raw, "kind", str, where)
        if kind not in KINDS:
            raise ManifestError(f"modules/{name}.toml: {where}kind {kind!r} is none of {', '.join(KINDS)}")
        required, optional = KINDS[kind]
        unknown = set(raw) - required - optional - {"kind", "label"}
        if unknown or not required <= set(raw):
            raise ManifestError(f"modules/{name}.toml: {where}a {kind} check takes {', '.join(sorted(required))} and "
                                f"label" + (f", and may have {', '.join(sorted(optional))}" if optional else ""))
        args = {key: raw[key] for key in required | optional if key in raw}
        for key, value in args.items():
            lists = key in ("names", "run")
            if not (isinstance(value, list) and value and all(isinstance(v, str) for v in value) if lists
                    else isinstance(value, str)):
                raise ManifestError(f"modules/{name}.toml: {where}{key} must be a {'list of strings' if lists else 'string'}")
        for key in ASKED.get(kind, ()):
            if key in args:
                if args[key] not in by_name:
                    raise ManifestError(f"modules/{name}.toml: {where}{key} names {args[key]!r}, which no question is")
                args[key] = by_name[args[key]]
                if args[key].to.secret != (key == "token"):
                    raise ManifestError(f"modules/{name}.toml: {where}{key} must name a question " +
                                        ("kept in the keyring or a token file" if key == "token" else "that isn't a secret"))
        if kind == "auth":
            if args["scheme"] not in SCHEMES:
                raise ManifestError(f"modules/{name}.toml: {where}scheme {args['scheme']!r} is none of "
                                    f"{', '.join(SCHEMES)}")
            if not args["path"].startswith("/"):
                raise ManifestError(f"modules/{name}.toml: {where}path must start with /")
        checks.append(Check(name, kind, need(raw, "label", str, where), raw.get("fix", ""), args))
    if "uses" in data:
        need(data, "uses", str, "")
    elif any(a.to.secret or not a.optional for a in asks):
        raise ManifestError(f"modules/{name}.toml: it asks for something it can't do without, or a secret: uses must say "
                            "which account or server it needs")
    always = bool(data.get("always", False))
    if always == ("on" in data):
        raise ManifestError(f"modules/{name}.toml: a module is either always on or has an on key, the setting that "
                            "turns it on")
    return Module(name, need(data, "title", str, ""), data.get("icon", ""), data.get("tagline", ""),
                  data.get("group", ""), always, packages, tuple(checks), pkgbuilds, files, setup, data.get("summary", ""),
                  target(data["on"], "on: ", settings) if "on" in data else None,
                  tuple(data.get("requires", [])), tuple(asks), bool(data.get("opt_in")))


def load_modules(folder=MODULES, config=None):
    """Every module, Desktop (core) first, then by group, each on or off as CONFIG (this user's, by default) has it."""
    config = config or configs.Config()
    paths = sorted((p for p in folder.glob("*.toml") if p.stem != "presets"), key=lambda p: (p.stem != "core", p.stem))
    modules = []
    for path in paths:
        try:
            data = tomllib.loads(path.read_text())
        except tomllib.TOMLDecodeError as e:
            raise ManifestError(f"modules/{path.name}: {e}") from None
        modules.append(parse_module(path.stem, data))
    order = lambda m: (not m.always, GROUPS.index(m.group) if m.group in GROUPS else len(GROUPS), m.name)
    modules.sort(key=order)
    names = {m.name for m in modules}
    for module in modules:
        unknown = [r for r in module.requires if r not in names]
        if unknown:
            raise ManifestError(f"modules/{module.name}.toml: requires {', '.join(unknown)}, which no module is called")
    return [resolve(m, config) for m in modules]


def run(cmd, timeout=10):
    """cmd's result, or None when its program isn't installed. One that hangs fails."""
    if not shutil.which(cmd[0]):
        return None
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 1, "", f"{cmd[0]} didn't answer in {timeout} s")


# The kinds whose errors install itself puts right: what it installs (packages, fonts, the services they bring)
# and what only runs once it has (the session bus). Any other error, the checkout's or an answer's, stops install.
INSTALLED = {"package", "font", "bus-name"}


class Finding(dict):
    """A finding as doctor's JSON gives it, and whether install puts it right, which isn't part of the JSON."""
    install_fixes = False


def finding(check, level, message, fix="", install_fixes=None, **more):
    """What a check found. Every problem says what to do about it, so one without a fix is a bug here."""
    if level != "ok" and not fix:
        raise ValueError(f"{check.label}: a {level} finding needs its fix")
    found = Finding(level=level, module=check.module, message=message, fix=fix, **more)
    found.install_fixes = check.kind in INSTALLED if install_fixes is None else install_fixes
    return found


def stops_install(found):
    """The errors install refuses to run past without --force."""
    return [f for f in found if f["level"] == "error" and not f.install_fixes]


def check_package(check):
    names = check.args["names"]
    # -T prints the names no installed package satisfies, provides included (quickshell-git for quickshell).
    r = run(["pacman", "-T", *names])
    if r is None:
        return finding(check, "error", f"{check.label}: pacman isn't here, and only Arch is supported for now",
                       "use Arch Linux or a distro built on it")
    missing = r.stdout.split()
    if r.returncode not in (0, 127):
        return finding(check, "error", f"{check.label}: pacman -T failed: {r.stderr.strip()}",
                       f"see that pacman works (sudo pacman -Syu), then {COMMAND} doctor again")
    if missing:
        fix = check.fix.replace("{missing}", " ".join(missing))
        if fix.startswith("sudo pacman ") and any(r and r.returncode for r in (run(["pacman", "-Si", n]) for n in missing)):
            fix = fix.replace("sudo pacman", "yay", 1)  # One from the AUR: yay installs those of both
        return finding(check, "error", f"{check.label}: {', '.join(missing)} not installed", fix)
    return finding(check, "ok", f"{check.label}: all {len(names)} installed")


def check_font(check):
    family = check.args["family"]
    r = run(["fc-list", ":", "family"])
    if r is None:
        return finding(check, "error", f"{check.label}: fontconfig isn't installed", "sudo pacman -S --needed fontconfig")
    families = {name.strip() for line in r.stdout.splitlines() for name in line.split(",")}
    if family not in families:
        return finding(check, "error", f"{check.label}: {family} isn't installed", check.fix)
    return finding(check, "ok", f"{check.label}: {family}")


def check_submodule(check):
    path = check.args["path"]
    r = run(["git", "-C", str(ROOT), "submodule", "status", "--", path])
    if r is None or r.returncode or not r.stdout.strip():
        has_files = (ROOT / path).is_dir() and any((ROOT / path).iterdir())
        return finding(check, "ok", f"{check.label}: in place") if has_files else \
            finding(check, "error", f"{check.label}: {path} is empty", check.fix)
    state = r.stdout[0]
    if state == "-":
        return finding(check, "error", f"{check.label}: {path} isn't set up", check.fix)
    if state == "U":
        return finding(check, "error", f"{check.label}: {path} has a merge conflict", f"resolve it in {path}")
    if state == "+":
        return finding(check, "warn", f"{check.label}: {path} is on another commit than this checkout names", check.fix)
    return finding(check, "ok", f"{check.label}: in place")


def check_bus_name(check):
    name = check.args["name"]
    bus = ["busctl", "--user", "call", "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus"]
    # Neither call starts the service: asking whether a name has an owner, or could have one, activates nothing.
    owned = run([*bus, "NameHasOwner", "s", name], timeout=5)
    if owned is None:
        return finding(check, "error", f"{check.label}: busctl isn't installed", "sudo pacman -S --needed systemd")
    if owned.returncode:
        return finding(check, "error", f"{check.label}: no session bus to ask ({owned.stderr.strip()})",
                       "run it from your desktop session")
    if owned.stdout.split() == ["b", "true"]:
        return finding(check, "ok", f"{check.label}: running")
    activatable = run([*bus, "ListActivatableNames"], timeout=5)
    if activatable and f'"{name}"' in activatable.stdout.split():
        return finding(check, "ok", f"{check.label}: starts when asked")
    return finding(check, "error", f"{check.label}: nothing provides {name}", check.fix)


def check_command(check, config):
    cmd = check.args["run"]
    r = run(cmd, timeout=TIMEOUT)
    if r is None:
        return finding(check, "error", f"{check.label}: {cmd[0]} isn't installed", f"{COMMAND} install installs it",
                       install_fixes=True)
    if r.returncode:
        return finding(check, "error", f"{check.label}: no", check.fix)
    return finding(check, "ok", f"{check.label}: yes")


def answered(check, config, ask):
    """ASK's answer; None when there is none, with the finding to report for it (none for an optional one)."""
    value = config.get(ask.to)
    if not configs.blank(value):
        return value, None
    return None, None if ask.optional else not_set(check, ask)


def not_set(check, ask):
    """An open question, as the standard reports one: its fix answers it, its help says where the answer is. A key
    doesn't stop install: the keyring it goes in is there only once install has run and you have logged in."""
    level = "info" if ask.optional else "error"
    return finding(check, level, f"{ask.label}: not set yet", ask.fix, install_fixes=ask.to.secret, ask=True,
                   **({"help": ask.help} if ask.help else {}))


def check_file(check, config):
    ask = check.args["path"]
    value, unanswered = answered(check, config, ask)
    if value is None:
        return unanswered
    if not Path(value).expanduser().exists():  # a folder on a drive that isn't plugged in, maybe
        return finding(check, "warn", f"{check.label}: {value} isn't there", ask.fix)
    return finding(check, "ok", f"{check.label}: {value}")


def read_secret(config, target):
    """The secret at TARGET, for one request and nothing else: never printed, logged or put in a message. None when
    it isn't there; raises OSError when there is no keyring to ask."""
    if target.kind == "file":
        path = config.token_file(target)
        try:
            return path.read_text().strip() or None
        except FileNotFoundError:
            return None
    try:
        r = subprocess.run(["secret-tool", "lookup", "service", configs.SERVICE, "account", target.path],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=TIMEOUT)
    except FileNotFoundError:
        raise OSError("secret-tool isn't installed") from None
    except subprocess.TimeoutExpired:
        raise OSError("the keyring didn't answer: is it locked?") from None
    if r.returncode and r.stderr.strip():  # an entry that isn't there fails without a word; no keyring says why
        raise OSError("no keyring answered")
    return r.stdout.strip() or None if r.returncode == 0 else None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer: it is reported as it is, never followed to an address nobody configured."""

    def redirect_request(self, *args):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def fetch(url, headers=None, data=None):
    """(status, the first 64 KiB of the body), for any answer the address gives; OSError or ValueError for none."""
    request = urllib.request.Request(url, data=data, headers={"User-Agent": "dots", **(headers or {})})
    try:
        with OPENER.open(request, timeout=TIMEOUT) as response:
            return response.status, response.read(65536)
    except urllib.error.HTTPError as e:
        with e:
            return e.code, e.read(65536)
    except http.client.HTTPException as e:  # something answered, but not in HTTP (an SSH port, say)
        raise OSError("it doesn't speak HTTP") from e


def unreachable(error):
    """Why an address gave no answer, in plain words."""
    reason = getattr(error, "reason", error)
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return f"no answer in {TIMEOUT} s"
    if isinstance(reason, ConnectionRefusedError):
        return "nothing listens there"
    if isinstance(reason, socket.gaierror):
        return "its name isn't found"
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "its certificate isn't trusted"
    if isinstance(error, ValueError):
        return "it isn't a web address"
    if isinstance(error.__cause__, http.client.HTTPException):
        return str(error)
    return str(reason) or type(reason).__name__


def reach(check, ask, url, headers=None, data=None):
    """(status, body, None) for what URL, at the address ASK gives, answers; (None, b"", the finding) when nothing
    does or its server fails."""
    try:
        status, body = fetch(url, headers, data)
    except (OSError, ValueError) as e:
        return None, b"", finding(check, "error", f"{check.label}: the address doesn't answer ({unreachable(e)})", ask.fix)
    if status >= 500:
        return None, b"", finding(check, "error", f"{check.label}: the address answers with a server error (HTTP {status})",
                                  f"see that {check.label} is running, then {COMMAND} doctor again")
    return status, body, None


def another_site(check, status, ask):
    return finding(check, "error", f"{check.label}: the address answers, but not as {check.label} does (HTTP {status}): "
                                   f"is it {check.label}'s own address?", ask.fix)


def check_http(check, config):
    """Whether an address answers: any answer below 500 counts, a refusal as much as a page, as homeserver has it."""
    ask = check.args["url"]
    url, unanswered = answered(check, config, ask)
    if url is None:
        return unanswered
    _, _, problem = reach(check, ask, url)
    return problem or finding(check, "ok", f"{check.label}: answers")


def check_status_page(check, config):
    """Whether Uptime Kuma answers and has the page the shell asks it for: the one named, or else the shell's default."""
    url_ask, page_ask = check.args["url"], check.args["page"]
    base, unanswered = answered(check, config, url_ask)
    if base is None:
        return unanswered
    page = config.get(page_ask.to)
    if page is None:
        page = configs.shell_defaults(page_ask.to.kind).get(page_ask.to.path)
    if not page:  # emptied in the file: the shell then asks for a page with no name
        return not_set(check, replace(page_ask, optional=False))
    url = f"{base.rstrip('/')}/api/status-page/{urllib.parse.quote(page, safe='')}"
    status, body, problem = reach(check, url_ask, url)
    if problem:
        return problem
    if 300 <= status < 400:  # http to https, say: the shell follows it, so the pill may well work
        return finding(check, "warn", f"{check.label}: the address redirects (HTTP {status}), so its status page isn't "
                                      "checked: give the one it leads to", url_ask.fix)
    kuma = body.lstrip().startswith(b"{")  # it answers in JSON, its 404 too; a long page is cut short by fetch
    if kuma and status == 404:
        return finding(check, "error", f"{check.label}: it has no status page called {page!r}", page_ask.fix)
    if not kuma or status != 200:
        return another_site(check, status, url_ask)
    return finding(check, "ok", f"{check.label}: answers, and has the page {page!r}")


def json_body(value):
    return json.dumps(value).encode()


def subsonic(url, secret, user):
    """Navidrome's Subsonic ping, with a salted token, so the password itself never leaves (as the shell sends it)."""
    name, _, password = secret.partition(":")
    salt = secrets.token_hex(6)
    query = urllib.parse.urlencode({"u": name, "t": hashlib.md5((password + salt).encode()).hexdigest(), "s": salt,
                                    "v": "1.16.1", "c": "dots", "f": "json"})
    return f"{url}?{query}", {}, None


def subsonic_answer(status, body):
    # Subsonic answers a wrong login with 200 and an error code: 40 wrong login, 41 tokens refused, 50 not allowed.
    try:
        answer = json.loads(body).get("subsonic-response", {})
    except ValueError:
        return None
    if answer.get("status") == "ok":
        return "ok"
    return "refused" if (answer.get("error") or {}).get("code") in (40, 41, 50) else None


def accepted(status, body):
    """Every one of these APIs answers in JSON: a 200 page of anything else is some other site at that address."""
    if 200 <= status < 300:
        try:
            json.loads(body)
        except ValueError:
            return None
        return "ok"
    return "refused" if status in (401, 403) else None


@dataclass(frozen=True)
class Scheme:
    """How one service takes its secret, as the shell's own scripts send it (scripts/homeserver, scripts/todo).
    request(url, secret, user) gives (url, headers, body); answer(status, body) says ok, refused or None (unexpected)."""
    request: object
    secret: str = "token"  # what the messages call it
    answer: object = accepted


SCHEMES = {
    "bearer": Scheme(lambda url, secret, user: (url, {"Authorization": f"Bearer {secret}"}, None)),
    "x-api-key": Scheme(lambda url, secret, user: (url, {"X-Api-Key": secret}, None), "API key"),
    # With no API version, the server's default: one it doesn't serve is refused (406) before the token is looked at.
    "paperless": Scheme(lambda url, secret, user: (url, {"Authorization": f"Token {secret}", "Accept": "application/json"},
                                                   None), "API token"),
    # Jellyfin refuses X-Emby-Token and ?api_key=: only this header.
    "jellyfin": Scheme(lambda url, secret, user: (url, {"Authorization": f'MediaBrowser Token="{secret}"'}, None),
                       "API key"),
    "kavita": Scheme(lambda url, secret, user: (
        f"{url}?{urllib.parse.urlencode({'apiKey': secret, 'pluginName': 'dots'})}", {}, b""), "API key"),
    "subsonic": Scheme(subsonic, "login", subsonic_answer),
    "basic": Scheme(lambda url, secret, user: (url, {
        "Authorization": "Basic " + base64.b64encode(secret.encode()).decode(), "Content-Type": "application/json"},
        json_body({"selector": {}, "lastN": 1})), "login"),
    # Decypharr's login form answers a right login with 303 to its pages.
    "decypharr": Scheme(lambda url, secret, user: (url, {"Content-Type": "application/json"}, json_body(
        dict(zip(("username", "password"), secret.partition(":")[::2])))), "login",
        lambda status, body: "ok" if status == 303 else accepted(status, body)),
    # PocketBase (Beszel) answers a wrong password with 400.
    "pocketbase": Scheme(lambda url, secret, user: (url, {"Content-Type": "application/json"},
                                                    json_body({"identity": user, "password": secret})), "password",
                         lambda status, body: "refused" if status == 400 else accepted(status, body)),
}


def credentials(check, config):
    """(user, secret, None) for CHECK's call; (None, None, the finding) when there's no call to make with them."""
    token_ask, scheme = check.args["token"], SCHEMES[check.args["scheme"]]
    user = None
    if "user" in check.args:
        user, unanswered = answered(check, config, replace(check.args["user"], optional=False))
        if user is None:
            return None, None, unanswered
    try:
        secret = read_secret(config, token_ask.to)
    except OSError as e:
        # The keyring comes with install and the login after it, so before them this can't stop install.
        return None, None, finding(check, "error", f"{check.label}: can't read its {scheme.secret}: {e}",
                                   f"unlock the keyring (log out and back in), or see {COMMAND} doctor's Desktop lines",
                                   install_fixes=True)
    if not secret:
        return None, None, not_set(check, token_ask)
    if scheme.secret == "login" and ":" not in secret:
        return None, None, finding(check, "error", f"{check.label}: the login in the keyring isn't user:password",
                                   token_ask.fix + " --replace")
    return user, secret, None


def check_auth(check, config):
    """One authenticated call to the service: whether the address answers, and whether it takes the secret. Without
    the secret, a plain request: a new machine has no keys yet, and a wrong address has to show before install."""
    url_ask, token_ask, scheme = check.args["url"], check.args["token"], SCHEMES[check.args["scheme"]]
    base, unanswered = answered(check, config, url_ask)
    if base is None:
        return unanswered
    user, secret, missing = credentials(check, config)
    if missing:
        return [reach(check, url_ask, base)[2], missing]
    url, headers, data = scheme.request(base.rstrip("/") + check.args["path"], secret, user)
    status, body, problem = reach(check, url_ask, url, headers, data)
    if problem:  # its message is built from the answer, never the secret: this makes sure
        problem["message"] = problem["message"].replace(secret, "…")
        return problem
    verdict = scheme.answer(status, body)
    if verdict == "ok":
        return finding(check, "ok", f"{check.label}: answers, and takes the {scheme.secret}")
    if verdict == "refused":
        code = f" (HTTP {status})" if status != 200 else ""  # Subsonic refuses with a 200
        return finding(check, "error", f"{check.label}: the {scheme.secret} is refused{code}",
                       token_ask.fix + " --replace")
    return another_site(check, status, url_ask)


def check_leftover(check):
    """The packages of an opt-in module that is off, which gives what nobody asks for any more."""
    left = leftover(check.args["names"])
    if left:
        return finding(check, "warn", f"{check.label}: off, but {', '.join(left)} is still installed", check.fix)
    return None


REMOVES_LEFTOVER = f"{COMMAND} install --packages-only"  # Never refused for another module's open question


def leftover(names):
    """Those of NAMES installed under that very name, not through another package that provides it."""
    return [n for n in names if (r := run(["pacman", "-Q", n])) and r.returncode == 0 and r.stdout.split()[:1] == [n]]


CHECKS = {"leftover": check_leftover, "package": check_package, "font": check_font, "submodule": check_submodule,
          "bus-name": check_bus_name}
SETTINGS_CHECKS = {"command": check_command, "file": check_file, "http": check_http,
                   "status-page": check_status_page, "auth": check_auth}


def check_modules(modules, config=None):
    """The findings for every check of the modules that are on, in their order. They run at once, so doctor takes
    about as long as its slowest check."""
    config = config or configs.Config()
    todo = [check for module in modules if module.on for check in module.checks]
    todo += [Check(m.name, "leftover", m.title, REMOVES_LEFTOVER, {"names": list(m.pkgbuilds)}) for m in modules
             if m.opt_in and not m.on]

    def one(check):
        if check.kind in CHECKS:
            return CHECKS[check.kind](check)
        return SETTINGS_CHECKS[check.kind](check, config)

    found = [None] * len(todo)

    def run_one(i, check):
        try:
            found[i] = one(check)
        except Exception as e:  # one broken check is its own finding; its text could carry a secret, its type can't
            found[i] = finding(check, "error", f"{check.label}: the check failed ({type(e).__name__})",
                               f"{COMMAND} doctor again; if it fails the same way, it's a bug in modules/{check.module}.toml "
                               "or bin/dots")

    # Daemon threads rather than a pool, so a check stuck where no timeout reaches (a name the resolver sits on)
    # can't hold doctor past the deadline, nor its exit.
    threads = [threading.Thread(target=run_one, args=(i, c), daemon=True) for i, c in enumerate(todo)]
    for thread in threads:
        thread.start()
    deadline = time.monotonic() + DEADLINE
    for thread in threads:
        thread.join(max(0, deadline - time.monotonic()))
    for i, check in enumerate(todo):
        if found[i] is None and threads[i].is_alive():
            found[i] = finding(check, "error", f"{check.label}: no answer in {DEADLINE} s",
                               f"see that {check.label} answers from this machine, then {COMMAND} doctor again")
    # A check gives one finding, none, or a list of either
    return [f for result in found for f in (result if isinstance(result, list) else [result]) if f] + open_questions(modules, config)


def open_questions(modules, config):
    """The questions no check reads that are still open: a check that reads one reports it itself."""
    found = []
    for module in (m for m in modules if m.on):
        read = {a.key for check in module.checks for a in check.args.values() if isinstance(a, Ask)}
        for ask in module.asks:
            if ask.key not in read and not config.is_set(ask.to) and (ask.optional or needed(ask, module, config)):
                found.append(not_set(Check(module.name, "ask", ask.label, ask.fix, {}), ask))
    return found


# Offscreen, Quickshell has no window backend, so a file that makes a PanelWindow can't compile, and nor can one that
# uses it, through any number of types. That's this check's blind spot (the tests load those with stubs), not an error:
# a failure counts when its chain of causes ends anywhere else.
NO_BACKEND = re.compile(r"No \w+ backend loaded")
USES = re.compile(r'(?:Type (?:\w+\.)?(?P<failed>\w+) unavailable|(?P<type>\w+) is not a type|'
                  r'module "(?P<module>[\w.]+)" is not installed)$')
LOCATION = re.compile(r"^(?:qs:@/qs/)?(?P<file>\S*?):(?P<line>-?\d+):-?\d+: ")

IDLE_INHIBIT_STUB = """pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool enabled: false
    property bool userIdle: true
}
"""

LOADER = """import QtQuick
import Quickshell
IMPORTS
ShellRoot {
    Timer {
        running: true
        interval: 0
        onTriggered: {
            const compile = url => {
                const component = Qt.createComponent(Qt.resolvedUrl(url), Component.PreferSynchronous);
                return component.status === Component.Error ? component.errorString() : "";
            };
            for (const [file, probe] of FILES) {
                let errors = compile(probe);
                // A probe's error names only its type: the file by its path says why
                if (errors && probe !== file)
                    errors += compile(file);
                console.log("DOTS-LOAD " + JSON.stringify({file: file, errors: errors}));
            }
            console.log("DOTS-LOAD-DONE");
            Qt.quit();
        }
    }
}
"""
# A type as the shell uses it: through its folder's module, inside a Component, so it compiles and nothing is created.
# By its path, a type beside it in its folder isn't found. A singleton can't sit in a Component, and the shell's own
# folder is no module: those go by their path.
PROBE = """import QtQuick
import {module}
QtObject {{
    property Component probe: Component {{ {type} {{}} }}
}}
"""


def probe(config, file, i):
    """The file the loader compiles for FILE (relative to the shell's folder)."""
    path = Path(file)
    if path.parent == Path(".") or "pragma Singleton" in (config / file).read_text():
        return file
    name = f"dots-probe/{i}.qml"
    (config / name).write_text(PROBE.format(module="qs." + ".".join(path.parent.parts), type=path.stem))
    return name


def offscreen_env(home):
    """The environment tests/shell_harness.py runs its shell in: a HOME of its own, no display and no crash
    reporter. And no session bus, so nothing it loads can reach the keyring or the desktop's services."""
    desktop = ("WAYLAND_DISPLAY", "DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE", "DBUS_SESSION_BUS_ADDRESS")
    runtime = home / "runtime"
    runtime.mkdir(mode=0o700)
    return dict({k: v for k, v in os.environ.items() if k not in desktop},
                HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"),
                XDG_CACHE_HOME=str(home / "cache"), XDG_RUNTIME_DIR=str(runtime),
                DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent", QT_QPA_PLATFORM="offscreen",
                QS_DISABLE_CRASH_HANDLER="1")


def cause(line):
    """An error line as "file:line: message", the file relative to the shell's folder."""
    m = LOCATION.match(line)
    return f"{m['file']}:{m['line']}: {line[m.end():].strip()}" if m else line.strip()


def passes_on(line, types, modules):
    """Whether LINE only passes on another file's failure: a type or module that is in the tree. A type that isn't
    (a typo) is a cause of its own."""
    m = USES.search(line)
    if not m:
        return False
    return m["module"] in modules if m["module"] else (m["failed"] or m["type"]) in types


def load_errors(results):
    """{cause: how many files it stops} for the files that failed, less the blind spot; and how many that left out."""
    causes, blind = {}, 0
    files = [Path(result["file"]) for result in results]
    types, modules = {f.stem for f in files}, {"qs." + ".".join(f.parent.parts) for f in files}
    for result in results:
        lines = [cause(line) for line in result["errors"].splitlines() if line.strip()]
        if not lines:
            continue
        found = [line for line in lines if not passes_on(line, types, modules)] or lines
        if all(NO_BACKEND.search(line) for line in found):
            blind += 1
            continue
        for line in dict.fromkeys(found):
            causes[line] = causes.get(line, 0) + 1
    return causes, blind


def check_shell(shell=None):
    """Every QML file in the shell's tree (this checkout's, or SHELL) compiled in an offscreen Quickshell, on a copy."""
    shell = shell or SHELL
    check = Check("core", "shell", "The shell loads", "", {})
    if not shutil.which("qs"):
        return finding(check, "error", "The shell loads: Quickshell (qs) isn't installed",
                       f"{COMMAND} install installs it (illogical-impulse-quickshell-git)")
    with tempfile.TemporaryDirectory(prefix="dots-shell-") as temp:
        home = Path(temp)
        config = home / "config/quickshell/ii"
        shutil.copytree(shell, config, ignore=shutil.ignore_patterns("__pycache__", ".git"))
        # A singleton whose window can't exist offscreen stops every service from loading, so it is stubbed as
        # tests/shell_harness.py stubs it, and isn't counted.
        (config / "services/IdleInhibit.qml").write_text(IDLE_INHIBIT_STUB)
        # In a module's folder only a capitalised file is a type; the others (the shapes' examples) the shell can't load.
        files = sorted(str(p.relative_to(config)) for p in config.rglob("*.qml")
                       if p.name != "IdleInhibit.qml" and (p.parent == config or p.name[0].isupper()))
        (config / "dots-probe").mkdir()
        probes = [[file, probe(config, file, i)] for i, file in enumerate(files)]
        # Quickshell knows a folder as a module only once the shell imports it; an import compiles none of its types.
        modules = sorted({"qs." + ".".join(Path(f).parent.parts) for f in files if Path(f).parent != Path(".")})
        imports = "\n".join(f"import {m}" for m in modules)
        # Beside shell.qml rather than over it, so the shell's own entry file is compiled too.
        loader = config / "dots-loader.qml"
        loader.write_text(LOADER.replace("IMPORTS", imports).replace("FILES", json.dumps(probes)))
        try:
            r = subprocess.run(["qs", "-p", str(loader), "--no-color"], cwd=config, env=offscreen_env(home),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            return finding(check, "error", "The shell loads: Quickshell didn't finish in 3 minutes",
                           f"{COMMAND} doctor --shell again; if it stops again, run qs -c ii in a terminal to see where")
    lines = r.stdout.splitlines()
    results = [json.loads(line.partition("DOTS-LOAD ")[2]) for line in lines if "DOTS-LOAD {" in line]
    if not any("DOTS-LOAD-DONE" in line for line in lines):
        tail = "\n".join(lines[-15:])
        return finding(check, "error", f"The shell loads: Quickshell stopped before every file was loaded:\n{tail}",
                       f"fix what the lines above name, then {COMMAND} doctor --shell again")
    causes, blind = load_errors(results)
    if causes:
        listed = "; ".join(f"{line} (stops {n} file{'s' * (n > 1)})" for line, n in sorted(causes.items()))
        return finding(check, "error", f"The shell loads: {len(causes)} QML error{'s' * (len(causes) > 1)}: {listed}",
                       f"fix those files, then {COMMAND} doctor --shell again")
    return finding(check, "ok", f"The shell loads: {len(results) - blind} QML files compile ({blind} make or use a "
                                "window, which needs a display, and are left to the tests)")
