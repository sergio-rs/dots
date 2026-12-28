"""A Hyprland of a test's own, to plug screens in and out of and press keys on. It runs in namespaces of its own, as
demo/sandbox.sh's does: no display, bus, input device or graphics card of this machine within reach, its /tmp, home and
runtime folder new and empty, so neither the session's Hyprland nor its X display can be touched. It draws into a
headless KWin, which draws into memory.

In the test's process, `run(script, hypr)` starts it with the config folder HYPR and gives what SCRIPT (the body of a
Python program run inside, with `h` a Hyprland) printed. In the sandbox this file is that program.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEEDS = ('unshare', 'kwin_wayland', 'Hyprland', 'hyprctl', 'kitty')
FREE_NEEDED = 6  # GB: a desktop session shares the machine
# The config folder's own keybinds and rules run as they are; what the session starts with (hyprland.start) doesn't
CONFIG = '''
hl.monitor({ output = "", mode = "1280x720@60", position = "auto", scale = 1 })
hl.config({ xwayland = { enabled = false }, misc = { disable_watchdog_warning = true }, animations = { enabled = false } })
require("hyprland.lib")
if is_file_exists(HOME .. "/.config/hypr/before.lua") then require("before") end -- A test's own
if is_file_exists(HOME .. "/.config/hypr/custom/workspaces.lua") then require("custom.workspaces") end
require("hyprland.general")
require("hyprland.keybinds")
require("custom.keybinds")
hl.config({ animations = { enabled = false } })
if is_file_exists(HOME .. "/.config/hypr/workspaces.lua") then require("workspaces") end
'''
OUTER = '''
set -eu
work=$1 home=$2 uid=$3 gid=$4
mount -t tmpfs none /dev/input
for device in /dev/dri/card* /dev/uinput /dev/hidraw* /dev/video*; do
    [ -e "$device" ] && mount --bind /dev/null "$device"
done
mount -t proc proc /proc
mount --bind "$work/tmp" /tmp
mkdir -p "/run/user/$uid"
mount --bind "$work/run" "/run/user/$uid"
mount --bind "$work/empty" /run/dbus
mount --rbind "$work/home" "$home"
exec unshare --user --map-user="$uid" --map-group="$gid" -- python3 "/run/user/$uid/nested_hyprland.py"
'''


def missing():
    """Why it can't run here, or ''."""
    absent = [name for name in NEEDS if not shutil.which(name)]
    if absent:
        return f'needs {", ".join(absent)}'
    free = int(next(line for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable')).split()[1]) / 1024 ** 2
    return '' if free >= FREE_NEEDED else f'needs {FREE_NEEDED} GB of memory free'


def run(script, hypr=ROOT / 'dots/.config/hypr', files=None, timeout=90):
    """What SCRIPT gives, inside: `h` is the Hyprland, and `answer(value)` what comes back. FILES go in the home."""
    uid, gid = os.getuid(), os.getgid()
    with tempfile.TemporaryDirectory(prefix='nested-hyprland-', dir='/var/tmp') as folder:
        work = Path(folder)
        for name in ('tmp', 'run', 'empty', 'home'):
            (work / name).mkdir(mode=0o700)
        shutil.copytree(hypr, work / 'home/.config/hypr')
        (work / 'home/.config/hypr/nested.lua').write_text(CONFIG)
        for path, text in (files or {}).items():
            (work / 'home' / path).parent.mkdir(parents=True, exist_ok=True)
            (work / 'home' / path).write_text(text)
        shutil.copy(__file__, work / 'run/nested_hyprland.py')
        shutil.copy(ROOT / 'demo/pointer.py', work / 'run/pointer.py')
        (work / 'run/script.py').write_text(script)
        result = subprocess.run(['unshare', '--user', '--map-root-user', '--mount', '--net', '--pid', '--fork', '--kill-child',
                                 'bash', '-c', OUTER, 'outer', str(work), str(Path.home()), str(uid), str(gid)],
                                env={'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': str(Path.home()), 'LANG': 'C.UTF-8',
                                     'XDG_RUNTIME_DIR': f'/run/user/{uid}'},
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
        answer = work / 'run/answer.json'
        if result.returncode or not answer.is_file():
            log = work / 'run/hyprland.log'
            raise AssertionError(result.stdout + result.stderr + (log.read_text()[-3000:] if log.is_file() else ''))
        return json.loads(answer.read_text())


class Hyprland:
    pause = 0.35

    def __init__(self):
        self.runtime = Path(os.environ['XDG_RUNTIME_DIR'])
        if list(Path('/tmp').glob('.X*')):
            raise SystemExit('an X display is within reach')
        self.log = open(self.runtime / 'hyprland.log', 'w')
        subprocess.Popen(['kwin_wayland', '--virtual', '--no-lockscreen', '--no-global-shortcuts', '--width', '1280', '--height', '720',
                          '--socket', 'host-0'], stdout=self.log, stderr=self.log)
        self.until(lambda: (self.runtime / 'host-0').exists())
        # What it frees is overwritten, so that using it after crashes it here rather than some day
        self.process = subprocess.Popen(['Hyprland', '--config', str(Path.home() / '.config/hypr/nested.lua')], stdout=self.log,
                                        stderr=self.log, env={**os.environ, 'WAYLAND_DISPLAY': 'host-0', 'MALLOC_PERTURB_': '165'})
        self.until(lambda: list((self.runtime / 'hypr').glob('*/.socket.sock')))
        os.environ['HYPRLAND_INSTANCE_SIGNATURE'] = next((self.runtime / 'hypr').glob('*')).name
        self.until(lambda: list(self.runtime.glob('wayland-?')))
        os.environ['WAYLAND_DISPLAY'] = next(self.runtime.glob('wayland-?')).name
        self.until(lambda: self.ask('monitors'))
        self.main = self.ask('monitors')[0]['name']
        self.pointer = None
        self.settle()

    @staticmethod
    def until(ready, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if ready():
                return
            time.sleep(0.05)
        raise SystemExit(f'waited {seconds} s in vain, line {sys._getframe(1).f_lineno}')

    def settle(self):
        time.sleep(self.pause)

    def ctl(self, *words):
        said = subprocess.run(['hyprctl', *words], capture_output=True, text=True)
        self.settle()
        return said.stdout.strip()

    @staticmethod
    def ask(what):
        said = subprocess.run(['hyprctl', what, '-j'], capture_output=True, text=True).stdout
        return json.loads(said) if said.strip().startswith(('[', '{')) else None

    def batch(self, *commands):
        """These at once, one after another with nothing in between."""
        return self.ctl('--batch', ' ; '.join(commands))

    def switch(self, name, on):
        """A screen off or on in the config, as one that has no connector to unplug in here."""
        self.ctl('eval', f'hl.monitor({{ output = "{name}", ' + ('disabled = false, mode = "1280x720@60", position = "auto", scale = 1 })'
                                                               if on else 'disabled = true })'))

    def alive(self):
        """Hyprland is the one started, and answers."""
        return self.process.poll() is None and bool(self.ask('version'))

    def reached(self):
        """The workspaces the keys go to, from each screen: five back at a time to its first, Super+1 to 0, then
        Ctrl+Super+right on past them."""
        found, self.pause = {}, 0.12
        for name in sorted(self.shown()):
            self.look(name)
            self.press(*['combo ctrl+super+up'] * 6)
            found[name] = []
            for keys in [f'super+{n}' for n in '1234567890'] + ['ctrl+super+right'] * 8:
                self.press(f'combo {keys}')
                found[name].append(self.shown()[self.focused()])
        return found

    def do(self, lua):
        return self.ctl('dispatch', lua)

    def plug(self, name):
        said = self.ctl('output', 'create', 'headless', name)
        self.until(lambda: name in self.shown())
        self.settle()
        return said

    def unplug(self, name):
        said = self.ctl('output', 'remove', name)
        self.until(lambda: name not in self.shown())
        self.settle()
        return said

    def window(self, title):
        """A window called TITLE on the workspace in use."""
        subprocess.Popen(['kitty', '--title', title, '-o', 'allow_remote_control=no', 'sleep', '1000'], stdout=self.log, stderr=self.log)
        self.until(lambda: title in self.windows())
        self.settle()

    def windows(self):
        """Each window's workspace; the scratchpad by its name, as it has no id."""
        return {window['title']: window['workspace'].get('id', window['workspace']['name']) for window in self.ask('clients')}

    def on(self):
        """Each window's screen."""
        names = {monitor['id']: monitor['name'] for monitor in self.ask('monitors')}
        return {window['title']: names.get(window['monitor']) for window in self.ask('clients')}

    def boxes(self):
        return {window['title']: window['at'] + window['size'] for window in self.ask('clients')}

    def shown(self):
        """The workspace each screen shows."""
        return {monitor['name']: monitor['activeWorkspace']['id'] for monitor in self.ask('monitors')}

    def focused(self):
        return next(monitor['name'] for monitor in self.ask('monitors') if monitor['focused'])

    def look(self, name):
        """To this screen, the pointer with it: Hyprland leaves it where it is if the focus is there already."""
        for other in self.shown():
            if other != name and self.focused() == name:
                self.do(f'hl.dsp.focus({{ monitor = "{other}" }})')
        self.do(f'hl.dsp.focus({{ monitor = "{name}" }})')

    def press(self, *steps):
        """demo/pointer.py's steps (`combo super+3`, `scroll 1`), on this Hyprland's own virtual keyboard and wheel."""
        fifo = self.runtime / 'keys'
        if not self.pointer:
            os.mkfifo(fifo)
            self.pointer = subprocess.Popen(['python3', str(self.runtime / 'pointer.py'), str(fifo), '1280', '720'], stdout=subprocess.PIPE, text=True)
            self.pointer.stdout.readline()
        fifo.write_text(' ; '.join(steps) + '\n')
        said = self.pointer.stdout.readline()
        if said.startswith('error'):
            raise SystemExit(said)
        self.settle()


if __name__ == '__main__':
    given = {}
    exec(compile(Path(os.environ['XDG_RUNTIME_DIR'], 'script.py').read_text(), 'script.py', 'exec'),
         {'h': Hyprland(), 'answer': lambda value: given.update(value=value)})
    Path(os.environ['XDG_RUNTIME_DIR'], 'answer.json').write_text(json.dumps(given['value']))
