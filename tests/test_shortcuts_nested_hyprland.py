"""The shortcuts in a real Hyprland (tests/nested_hyprland.py: one of the test's own, out of the session's reach), with a
~/.config/hypr/local/keybinds.lua as someone may have it: it takes off a key we no longer bind and one we do, and has the
README's own examples. Hyprland binds what the files say and complains of nothing, and the keys it can show here do what
they say. Skipped where there is no Hyprland (CI) or little memory. The rules one by one, in plain Lua: test_shortcuts.py.
Run with: python3 tests/run.py shortcuts_nested
"""
import re
import unittest
from pathlib import Path

import nested_hyprland
import test_shortcuts

README = (Path(__file__).resolve().parents[1] / 'README.md').read_text()
EXAMPLES = re.search(r'```lua\n(.*?)```', README.split('## Shortcuts')[1], re.S)[1]
MASKS = {'SHIFT': 1, 'CTRL': 4, 'ALT': 8, 'SUPER': 64}
SCRIPT = '''
seen = {"errors": h.ctl("configerrors"), "binds": h.ask("binds")}
h.window("a")
def floats():
    return h.ask("clients")[0]["floating"]
seen["tiled"] = floats()
h.press("combo super+space")
seen["floating"] = floats()
h.press("combo super+space")
seen["tiled again"] = floats()
h.press("combo super+shift+z")
seen["sent"] = h.windows()["a"]
h.press("combo super+z")
seen["shown"] = [m["specialWorkspace"]["name"] for m in h.ask("monitors")]
h.press("combo super+d")
seen["taken off"] = h.ask("clients")[0]["fullscreen"]
h.press("combo super+f")
seen["left on"] = h.ask("clients")[0]["fullscreen"]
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
        mine = 'hl.unbind("SUPER + SHIFT + D")\nhl.unbind("SUPER + ALT + Space")\nhl.unbind("SUPER + D")\n' + EXAMPLES
        cls.seen = nested_hyprland.run(SCRIPT, files={'.config/hypr/local/keybinds.lua': mine})

    def test_a_local_file_that_takes_off_a_key_that_is_gone_is_no_error(self):
        self.assertIn(self.seen['errors'], ('', 'no errors'))

    def test_hyprland_binds_what_the_file_says_and_the_local_ones(self):
        def chord(mods, key):
            mods = {*mods, 'SUPER'} if key.startswith('SUPER_') else mods  # The key is its own modifier
            return sum(MASKS[mod] for mod in mods), key.lower()
        ours = {chord(mods, key) for mods, key, *_ in test_shortcuts.written() if (mods, key) != ({'SUPER'}, 'D')}
        theirs = {chord(keys.split(' + ')[:-1], keys.split(' + ')[-1]) for keys in re.findall(r'hl\.bind\("([^"]+)"', EXAMPLES)}
        self.assertEqual(ours & theirs, set())
        bound = {(bind['modmask'], bind['key'].lower() or f'code:{bind["keycode"]}') for bind in self.seen['binds']}
        self.assertEqual(bound, ours | theirs)

    def test_super_and_space_floats_a_window_and_puts_it_back(self):
        self.assertEqual([self.seen[when] for when in ('tiled', 'floating', 'tiled again')], [False, True, False])

    def test_the_readmes_scratchpad_works(self):
        self.assertEqual(self.seen['sent'], 'special:special')
        self.assertEqual(self.seen['shown'], ['special:special'])

    def test_a_key_the_local_file_takes_off_does_nothing(self):
        self.assertEqual(self.seen['taken off'], 0)
        self.assertNotEqual(self.seen['left on'], 0)


if __name__ == '__main__':
    unittest.main()
