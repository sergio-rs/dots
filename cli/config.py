"""The settings the modules ask for, where each lives, and reading and writing them.

end-4's config.json and the fork's fork.json are the shell's own files: the shell watches both and rewrites each
from its declared keys, so a key the CLI writes that the shell doesn't declare is gone at its next write. Secrets
live in the keyring (secret-tool, service illogical-impulse-bar) or, for Vikunja, a token file. Nothing here prints
or returns a secret: one is read only to move it into the slot that keeps the value it replaced, or back.
"""
import functools
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

SERVICE = "illogical-impulse-bar"
FILES = {"fork": "fork.json", "end4": "config.json"}
KINDS = (*FILES, "keyring", "file")  # file: a token file, its path the value of the fork key named
# Where the shell looks for a token file while its fork key isn't in the file (ForkConfig.qml's defaults).
FILE_DEFAULTS = {"todo.vikunja.tokenPath": "~/.config/illogical-impulse/vikunja-token"}
# The shell's own declarations of both files' keys, with the value each has while it isn't in the file
SHELL_CONFIGS = {"fork": "ForkConfig.qml", "end4": "Config.qml"}
QML_FOLDER = Path(__file__).resolve().parents[1] / "dots/.config/quickshell/ii/modules/common"
PREVIOUS = ".previous"  # a secret's earlier value: its keyring account, or its file's name, with this after it


class ConfigError(ValueError):
    """A config file or a value the CLI can't use: exit code 1, with what to do."""


@dataclass(frozen=True)
class Target:
    kind: str
    path: str

    def __str__(self):
        return f"{self.kind}:{self.path}"

    @property
    def secret(self):
        return self.kind in ("keyring", "file")


def parse_target(text):
    kind, sep, path = text.partition(":")
    if not sep or kind not in KINDS or not path:
        raise ValueError(f"{text!r} isn't fork:<key>, end4:<key>, keyring:<account> or file:<fork key>")
    return Target(kind, path)


def config_folder(env=os.environ):
    return Path(env.get("XDG_CONFIG_HOME") or Path(env.get("HOME", "~")) / ".config").expanduser() / "illogical-impulse"


def blank(value):
    return value is None or value == "" or value == []


def write_atomic(path, text, mode=0o644):
    """TEXT in PATH, all or nothing: a temporary file beside it, made with its mode, then renamed over it."""
    path = path.resolve()  # through a link to the file it names, which stays a link
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


@functools.cache
def shell_defaults(kind):
    """{dotted key: value}: each bool and string the shell declares in KIND's file, as it reads one that isn't written."""
    defaults, path, depth = {}, [], 0  # path: [(name, the depth its block opened at)]
    for line in (QML_FOLDER / SHELL_CONFIGS[kind]).read_text().splitlines():
        line = re.sub(r"\s//.*", "", line)
        block = re.search(r"property JsonObject (\w+): JsonObject \{", line)
        value = re.search(r'property (?:bool|string) (\w+): (true|false|"[^"\\]*")', line)
        if value:
            defaults[".".join([name for name, _ in path] + [value[1]])] = json.loads(value[2])
        depth += line.count("{") - line.count("}")
        if block:
            path.append((block[1], depth))
        while path and depth < path[-1][1]:
            path.pop()
    return defaults


class Keyring:
    """secret-tool, with every value kept off the terminal and out of this process's output."""

    def lookup(self, account):
        """Whether the keyring holds ACCOUNT, by secret-tool's exit status alone; None without secret-tool."""
        try:
            r = subprocess.run(["secret-tool", "lookup", "service", SERVICE, "account", account],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        except FileNotFoundError:
            return None
        except subprocess.TimeoutExpired:
            return False
        return r.returncode == 0

    def read(self, account):
        """ACCOUNT's value, None when the keyring doesn't hold it. Only for moving it to another account."""
        r = subprocess.run(["secret-tool", "lookup", "service", SERVICE, "account", account],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
        return r.stdout.rstrip("\n") if r.returncode == 0 else None

    def store(self, account, value):
        if not shutil.which("secret-tool"):
            raise OSError(f"secret-tool isn't installed yet, so {account} can't be saved: bin/dots install "
                          "installs it; then log in to Hyprland, where the keyring runs, and answer it again")
        r = subprocess.run(["secret-tool", "store", f"--label={SERVICE} {account}", "service", SERVICE, "account", account],
                           input=value, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)
        if r.returncode:
            raise OSError(f"secret-tool couldn't save {account}: {r.stderr.strip() or 'no keyring answered'}")


class Config:
    """Both files as they are on disk, the changes made to them, and the keyring."""

    def __init__(self, folder=None, keyring=None):
        self.folder = folder or config_folder()
        self.keyring = keyring or Keyring()
        self.paths = {kind: self.folder / name for kind, name in FILES.items()}
        self.exists = {kind: path.exists() for kind, path in self.paths.items()}
        self.data = {}
        for kind, path in self.paths.items():
            try:
                self.data[kind] = json.loads(path.read_text()) if self.exists[kind] else {}
            except json.JSONDecodeError as e:
                raise ConfigError(f"{path} isn't valid JSON ({e}): fix it or move it away, and the shell writes a new one")
            if not isinstance(self.data[kind], dict):
                raise ConfigError(f"{path} isn't a JSON object: fix it or move it away, and the shell writes a new one")
        self.changed = []  # [str(target)], in the order set

    def get(self, target):
        """A setting's value, None when it isn't in its file. Never for a secret."""
        assert not target.secret, "secrets are never read"
        node = self.data[target.kind]
        for part in target.path.split("."):
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return node

    def token_file(self, target):
        return Path(self.get(Target("fork", target.path)) or FILE_DEFAULTS.get(target.path, "")).expanduser()

    def is_set(self, target):
        if target.kind == "keyring":
            return bool(self.keyring.lookup(target.path))
        if target.kind == "file":
            path = self.token_file(target)
            return path.is_file() and path.stat().st_size > 0
        return not blank(self.get(target))

    def slots(self, target):
        """Where secret TARGET lives, and where the value it replaced is kept: two accounts, or two files."""
        if target.kind == "keyring":
            return target.path, target.path + PREVIOUS
        path = self.token_file(target)
        if path == Path(""):
            raise ConfigError(f"fork:{target.path} names no file to keep the token in")
        return path, path.with_name(path.name + PREVIOUS)

    def _read(self, slot):
        if isinstance(slot, str):
            return self.keyring.read(slot)
        return slot.read_text().strip() if slot.is_file() else None

    def _write(self, slot, value):
        if isinstance(slot, str):
            self.keyring.store(slot, value)
        else:
            write_atomic(slot, value.strip() + "\n", mode=0o600)

    def replace(self, target, value, dry_run=False):
        """Set secret TARGET to VALUE, first keeping the value it had (if any) as its previous one."""
        current, previous = self.slots(target)
        if not dry_run:
            old = self._read(current)
            if old == value.strip():  # the same value again: keeping it would lose the one before it
                return
            if old:
                self._write(previous, old)
            self._write(current, value)
        self.changed.append(str(target))

    def restore(self, target, dry_run=False):
        """Swap secret TARGET with the value it replaced, so a second restore undoes the first; False without one."""
        current, previous = self.slots(target)
        earlier = self._read(previous)
        if not earlier:
            return False
        if not dry_run:
            old = self._read(current)
            self._write(current, earlier)  # the earlier value first: should the second write fail, it's still back
            if old:
                self._write(previous, old)
        self.changed.append(str(target))
        return True

    def put(self, target, value, dry_run=False):
        """Set TARGET to VALUE: a file's key in memory, until save(); a secret at once, but not with dry_run."""
        if target.secret:
            current, _ = self.slots(target)
            if not dry_run:
                self._write(current, value)
        else:
            *parents, leaf = target.path.split(".")
            node = self.data[target.kind]
            for part in parents:
                node = node.setdefault(part, {})
                if not isinstance(node, dict):
                    raise ConfigError(f"{target} sits under a value that isn't an object in {FILES[target.kind]}")
            node[leaf] = value
        self.changed.append(str(target))

    def save(self):
        for kind in FILES:
            if any(change.startswith(f"{kind}:") for change in self.changed):
                path = self.paths[kind]
                mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
                write_atomic(path, json.dumps(self.data[kind], indent=4, ensure_ascii=False) + "\n", mode)
