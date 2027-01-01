"""The shortcuts in a real Hyprland (tests/nested_hyprland.py: one of the test's own, out of the session's reach), with a
~/.config/hypr/local/keybinds.lua as someone may have it: it takes off a key we no longer bind, and has every example of
docs/shortcuts.md as it is written. Hyprland binds what the files say and complains of nothing, and each example is
pressed and does what it says; `qs` and the recorder are stand-ins that write down what they were asked. Skipped where
there is no Hyprland (CI) or little memory. The rules one by one, in plain Lua: test_shortcuts.py.
Run with: python3 tests/run.py shortcuts_nested
"""
import re
import unittest
from pathlib import Path

import nested_hyprland
import test_shortcuts

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = '\n'.join(re.findall(r'```lua\n(.*?)```', (ROOT / 'docs/shortcuts.md').read_text(), re.S))
MASKS = {'SHIFT': 1, 'CTRL': 4, 'ALT': 8, 'SUPER': 64}
STAND_IN = '#!/bin/sh\necho "$(basename "$0") $*" >> "$HOME/said"\nexit 1\n'
RECORDER = '.config/quickshell/ii/scripts/videos/record.sh'
SCRIPT = f'''
import time
from pathlib import Path
said = Path.home() / "said"
for name in ("bin/qs", "{RECORDER}"):
    (Path.home() / name).chmod(0o755)
def press(keys, wait=0):
    """What the stand-ins were asked by these keys."""
    said.write_text("")
    h.press("combo " + keys)
    time.sleep(wait)
    return said.read_text().splitlines()
def window():
    return h.ask("clients")[0]
seen = {{"errors": h.ctl("configerrors"), "binds": h.ask("binds")}}
h.window("a")
h.do('hl.dsp.window.float({{ action = "toggle" }})')
h.do("hl.dsp.window.move({{ x = 5, y = 5 }})")
h.do("hl.dsp.window.resize({{ x = 400, y = 300 }})")
seen["corner"] = window()["at"]
press("super+space")
seen["centred"] = [window()["at"], window()["floating"]]
press("ctrl+super+p")
seen["pinned"] = window()["pinned"]
press("ctrl+super+p")
press("super+shift+z")
seen["sent"] = h.windows()["a"]
press("super+z")
seen["shown"] = [m["specialWorkspace"]["name"] for m in h.ask("monitors")]
seen["asked"] = {{keys: press(keys, 0.7) for keys in ("super+alt+p", "super+alt+r", "ctrl+alt+r", "ctrl+super+l")}}
answer(seen)
'''


class ShortcutsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        why = nested_hyprland.missing()
        if why:
            raise unittest.SkipTest(why)
        cls.run_once()

    @classmethod
    def run_once(cls):
        cls.seen = nested_hyprland.run(SCRIPT, files={
            '.config/hypr/before.lua': 'hl.env("PATH", HOME .. "/bin:/usr/bin:/bin")\n',
            '.config/hypr/local/keybinds.lua': 'hl.unbind("SUPER + SHIFT + D")\nhl.unbind("SUPER + ALT + Space")\n' + EXAMPLES,
            'bin/qs': STAND_IN, RECORDER: STAND_IN})

    def test_a_local_file_that_takes_off_a_key_that_is_gone_is_no_error(self):
        self.assertIn(self.seen['errors'], ('', 'no errors'))

    def test_hyprland_binds_what_the_file_says_and_the_local_ones(self):
        def chord(mods, key):
            mods = {*mods, 'SUPER'} if key.startswith('SUPER_') else mods  # The key is its own modifier
            return sum(MASKS[mod] for mod in mods), key.lower()
        ours = {chord(mods, key) for mods, key, *_ in test_shortcuts.written()}
        theirs = {chord(keys.split(' + ')[:-1], keys.split(' + ')[-1]) for keys in re.findall(r'hl\.bind\("([^"]+)"', EXAMPLES)}
        taken_off = {chord(keys.split(' + ')[:-1], keys.split(' + ')[-1]) for keys in re.findall(r'hl\.unbind\("([^"]+)"', EXAMPLES)}
        self.assertEqual(ours & theirs, taken_off)  # The others are on keys that are free
        bound = {(bind['modmask'], bind['key'].lower() or f'code:{bind["keycode"]}') for bind in self.seen['binds']}
        self.assertEqual(bound, ours | theirs)

    def test_the_one_taken_off_runs_only_the_new(self):
        at, floating = self.seen['centred']
        self.assertTrue(floating)
        self.assertNotEqual(at, self.seen['corner'])

    def test_the_window_examples_work(self):
        self.assertTrue(self.seen['pinned'])
        self.assertEqual(self.seen['sent'], 'special:special')
        self.assertEqual(self.seen['shown'], ['special:special'])

    def test_the_examples_that_run_something_ask_for_it(self):
        asked = self.seen['asked']
        self.assertEqual(asked['super+alt+p'], ['qs -c ii ipc call bitwarden autotypePassword'])
        self.assertEqual(asked['super+alt+r'], ['qs -c ii ipc call TEST_ALIVE', 'record.sh '])
        self.assertEqual(asked['ctrl+alt+r'], ['record.sh --fullscreen'])
        self.assertTrue(any('picker' in line for line in asked['ctrl+super+l']), asked)

    def test_what_they_ask_the_shell_for_exists(self):
        shell = ROOT / 'dots/.config/quickshell/ii'
        source = '\n'.join(path.read_text() for path in (shell / 'modules/ii').rglob('*.qml'))
        asked = re.findall(r'"quickshell:(\w+)"', EXAMPLES)
        self.assertEqual(len(asked), 2)
        for name in asked:
            self.assertIn(f'name: "{name}"', source)
        self.assertIn('function autotypePassword(', (shell / 'services/Bitwarden.qml').read_text())


if __name__ == '__main__':
    unittest.main()
