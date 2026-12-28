"""The keyboard layout Hyprland starts with (hypr/custom/general.lua), loaded in plain Lua against a stand-in for
Hyprland's `hl`: the one fork.json names (the welcome window's and Settings' choice), wherever the user keeps their
settings; US with AltGr for accents when it names none, when it isn't whole, or when it names what isn't a layout or
one that can't type a password; and the user's own file (hypr/custom/local.lua runs it last) over all of it. And the
layouts the shell offers (scripts/keyboard_layouts.py): every one is applied as it is and types a to z and 0 to 9.
Run with: python3 tests/run.py keyboard_layout
"""
import json
import re
import shutil
import string
import subprocess
import tempfile
import unittest
from pathlib import Path

HYPR = Path(__file__).resolve().parents[1] / 'dots/.config/hypr'
LAYOUTS = HYPR.parent / 'quickshell/ii/scripts/keyboard_layouts.py'
XKB = Path('/usr/share/X11/xkb/rules/base.lst')
DEFAULT = ('us', 'altgr-intl')
RECORDER = f'package.path = "{HYPR}/?.lua;" .. package.path\n' + '''
local input = {}
hl = setmetatable({}, { __index = function(_, name)
    return function(first)
        if name == "config" then
            for key, value in pairs(first.input or {}) do
                input[key] = value
            end
        end
    end
end })
dofile(arg[1])
print(input.kb_layout .. ":" .. input.kb_variant)
'''


def layout(fork_json, own=None, settings=None):
    """(kb_layout, kb_variant) for a fork.json's text (None: no such file yet) and the user's own general.lua, the
    settings in a folder of the home that XDG_CONFIG_HOME names, or in ~/.config."""
    with tempfile.TemporaryDirectory(prefix='hypr-layout-') as home:
        for path, text in ((f'{settings or ".config"}/illogical-impulse/fork.json', fork_json), ('.config/hypr/local/general.lua', own)):
            if text is not None:
                (Path(home) / path).parent.mkdir(parents=True)
                (Path(home) / path).write_text(text)
        recorder = Path(home) / 'recorder.lua'
        recorder.write_text(RECORDER)
        said = subprocess.run(['lua', str(recorder), str(HYPR / 'custom/general.lua')], check=True,
                              env={'HOME': home, **({'XDG_CONFIG_HOME': f'{home}/{settings}'} if settings else {})},
                              stdout=subprocess.PIPE, text=True).stdout
    return tuple(said.strip().split(':'))


def saved(value):
    return json.dumps({'appearance': {'motionScheme': 'calm'}, 'keyboardLayout': value}, indent=2)


def typed(value):
    """The Latin letters and the numbers a layout has, on the levels its keys reach."""
    name, _, variant = value.partition(':')
    keymap = subprocess.run(['xkbcli', 'compile-keymap', '--layout', name, '--variant', variant], capture_output=True, text=True).stdout
    altgr = 'ISO_Level3_Shift' in keymap.split('key <RALT>')[1].split('}')[0]
    levels = [row.split(',')[:None if altgr else 2] for row in re.findall(r'\[(\s[^\](]*)\]', keymap)]
    return {symbol.strip() for row in levels for symbol in row}


@unittest.skipUnless(shutil.which('lua') and shutil.which('jq') and shutil.which('xkbcli') and XKB.is_file(), "needs lua, jq and XKB's layouts")
class KeyboardLayoutTest(unittest.TestCase):
    def test_the_saved_layout_is_the_one_applied(self):
        self.assertEqual(layout(saved('es')), ('es', ''))
        self.assertEqual(layout(saved('us:altgr-intl')), DEFAULT)

    def test_it_is_read_where_the_shell_saves_it(self):
        self.assertEqual(layout(saved('es'), settings='my config'), ('es', ''))

    # Hyprland starts before the shell has ever written fork.json, and a hand-edited one can say anything
    def test_us_with_altgr_without_a_saved_one(self):
        for fork_json in (None, '', '{}', saved(''), saved('es"; os.exit()'), saved("es'; exit"), saved('russian'), saved('es:bad-variant'),
                          saved('us,es'), saved(5), 'not json', '{"keyboardLayout": "es",', saved('es') + saved('es'),
                          '{"bar": {"keyboardLayout": "es"}}'):
            with self.subTest(fork_json=fork_json):
                self.assertEqual(layout(fork_json), DEFAULT)

    def test_the_users_own_file_wins(self):
        own = 'hl.config({ input = { kb_layout = "fr", kb_variant = "" } })'
        self.assertEqual(layout(saved('es'), own), ('fr', ''))

    # On its own, one with no Latin letters locks its user out at the lock screen
    def test_only_a_layout_that_types_a_password_is_offered_or_applied(self):
        offered = {entry['value'] for entry in json.loads(subprocess.run(['python3', LAYOUTS, 'en_US'], check=True, capture_output=True, text=True).stdout)}
        self.assertLessEqual({'us:altgr-intl', 'us', 'es', 'de', 'fr'}, offered)
        known = XKB.read_text().split('! layout\n')[1].split('\n\n')[0].splitlines()
        needed = set(string.ascii_lowercase + string.digits)
        for value in {'us:altgr-intl', *(line.split()[0] for line in known)} - {'custom'}:
            with self.subTest(layout=value):
                types = needed <= typed(value)
                self.assertEqual(value in offered, types)
                self.assertEqual(layout(saved(value)), (value.split(':')[0], value.partition(':')[2]) if types else DEFAULT)
        self.assertNotIn('ru', offered)

    # The Burmese one has them behind AltGr, but no key of a real keyboard is its AltGr; the Lithuanian's right Alt is
    def test_letters_no_key_reaches_do_not_count(self):
        offered = {entry['value'] for entry in json.loads(subprocess.run(['python3', LAYOUTS, 'en_US'], check=True, capture_output=True, text=True).stdout)}
        self.assertNotIn('mm', offered)
        self.assertEqual(layout(saved('mm')), DEFAULT)
        self.assertIn('lt', offered)
        self.assertEqual(layout(saved('lt')), ('lt', ''))


if __name__ == '__main__':
    unittest.main()
