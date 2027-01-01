"""A clipboard, a Hyprland and a notice of a test's own, as commands on its PATH, for the clipboard's tests. cliphist is
the real one, on a history in the test's home. Each fake writes what it was asked in the folder FAKES names.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

WINDOW = '0x5ca1ab1e'

WL_COPY = '''#!/usr/bin/env python3
import os, sys
from pathlib import Path
fakes = Path(os.environ['FAKES'])
if (fakes / 'no-copy').exists():
    sys.exit(1)
content = sys.stdin.buffer.read()
(fakes / 'clipboard').write_bytes(content)
with open(fakes / 'asked', 'a') as asked:
    print('copy', *sys.argv[1:], repr(content)[:60], file=asked)
'''

# What it answers is in `desktop.json`: a list of states, one a question, the last one for good
HYPRCTL = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
fakes = Path(os.environ['FAKES'])
if sys.argv[1] == 'dispatch':
    with open(fakes / 'asked', 'a') as asked:
        print('key', sys.argv[2], file=asked)
    refused = (fakes / 'refuses').read_text() if (fakes / 'refuses').exists() else ''
    print('warning: ' + refused if refused and refused in sys.argv[2] else 'ok')
    sys.exit()
states = json.loads((fakes / 'desktop.json').read_text())
if len(states) > 1:
    (fakes / 'desktop.json').write_text(json.dumps(states[1:]))
now = states[0]
layers = [{'namespace': 'quickshell:bar'}] + [{'namespace': 'quickshell:overview'}] * now.get('launcher', False)
window = {'address': now['window'], 'class': now.get('class', 'editor'), 'pid': now.get('pid', 0)} if now['window'] else {}
print(json.dumps(window), json.dumps({'HDMI-A-1': {'levels': {'2': layers}}}), json.dumps({'locked': now.get('locked', False)}), sep='\\n\\n\\n')
'''

XDG_OPEN = '''#!/bin/sh
printf 'open %s\\n' "$*" >> "$FAKES/asked"
'''

NOTIFY = '''#!/bin/sh
printf 'notice %s\\n' "$3" >> "$FAKES/asked"
'''


class Fakes:
    def __init__(self, home):
        self.folder = Path(home) / 'fakes'
        self.bin = self.folder / 'bin'
        self.bin.mkdir(parents=True)
        for name, text in (('wl-copy', WL_COPY), ('hyprctl', HYPRCTL), ('notify-send', NOTIFY), ('xdg-open', XDG_OPEN)):
            (self.bin / name).write_text(text)
            (self.bin / name).chmod(0o755)
        self.desktop({'window': WINDOW})
        self.env = {'PATH': f'{self.bin}:{os.environ["PATH"]}', 'FAKES': str(self.folder), 'HOME': str(home),
                    'XDG_CACHE_HOME': f'{home}/cache', 'XDG_CONFIG_HOME': f'{home}/config'}

    def desktop(self, *states):
        (self.folder / 'desktop.json').write_text(json.dumps(states))

    def set(self, name, text=''):
        (self.folder / name).write_text(text)

    def asked(self):
        """What the fakes were asked since the last time, a line each."""
        path = self.folder / 'asked'
        said = path.read_text().splitlines() if path.exists() else []
        path.unlink(missing_ok=True)
        return said

    def clipboard(self):
        return (self.folder / 'clipboard').read_bytes()

    def cliphist(self, *words, given=None, **env):
        return subprocess.run(['cliphist', *words], input=given, capture_output=True, env={**os.environ, **self.env, **env}).stdout

    def script(self, script, *words, wait=None):
        """The script as the shell runs it, or with `wait` seconds for the focus to return: each fake answer takes a Python's start."""
        start = [str(script)] if wait is None else ['-c', f'import clipboard, sys; clipboard.WAIT = {wait}; sys.exit(clipboard.main(*sys.argv[1:]))']
        return subprocess.run([sys.executable, *start, *words], capture_output=True, text=True, env={**os.environ, **self.env, 'PYTHONPATH': str(Path(script).parent), 'PYTHONDONTWRITEBYTECODE': '1'}, timeout=20)


def key(modifiers, name='V', window=WINDOW):
    return f'key hl.dsp.send_shortcut({{ mods = "{modifiers}", key = "{name}", window = "address:{window}" }})'
