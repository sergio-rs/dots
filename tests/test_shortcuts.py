"""The desktop's shortcuts (hypr/hyprland/keybinds.lua, then hypr/custom/keybinds.lua), loaded in plain Lua against a
stand-in for Hyprland's `hl`: none is bound twice, a module's keys are bound only while the shell says it's on
(services/ShellKeys.qml writes them), and what the app keys run (launch_first_available.sh) opens the first app
installed or says there is none. Whether Hyprland runs each one is by eye.
Run with: python3 tests/run.py shortcuts
"""
import collections
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HYPR = Path(__file__).resolve().parents[1] / 'dots/.config/hypr'
LAUNCH = HYPR / 'hyprland/scripts/launch_first_available.sh'
RECORDER = f'package.path = "{HYPR}/?.lua;{HYPR}/?/init.lua;" .. package.path\n' + '''
local binds = {}
-- hl.dsp.window.close() and the like: a table that says what was asked, a command whole
local function dispatcher(name)
    return setmetatable({}, {
        __index = function(_, key) return dispatcher(name .. "." .. key) end,
        __call = function(_, what) return { name = name, what = type(what) == "string" and what or "" } end,
    })
end
hl = setmetatable({ dsp = dispatcher("dsp") }, { __index = function() return function() end end })
function hl.bind(keys, action, flags)
    table.insert(binds, { keys = keys, action = action, flags = flags or {} })
end
function hl.unbind(keys)
    for i = #binds, 1, -1 do
        if binds[i].keys == keys then table.remove(binds, i) end
    end
end
function hl.define_submap(_, fill) fill() end
require("hyprland.lib")
require("hyprland.keybinds")
require("custom.keybinds")
for _, bind in ipairs(binds) do
    local what = type(bind.action) == "table" and bind.action.name .. " " .. bind.action.what or "function"
    print(bind.keys .. "\\t" .. tostring(bind.flags.release or false) .. "\\t" .. (bind.flags.description or "") .. "\\t" .. what:gsub("%s+", " "))
end
'''
DIGITS = {f'code:{9 + i}': str(i % 10) for i in range(1, 11)}


def written(on=None):
    """[(modifiers, key, released, description, action)] as the files write them, with ON the shell's list of what's on
    (None: it hasn't run yet)."""
    with tempfile.TemporaryDirectory(prefix='shortcuts-') as home:
        if on is not None:
            state = Path(home) / '.local/state/quickshell/user'
            state.mkdir(parents=True)
            (state / 'shell-keys').write_text(''.join(f'{name}\n' for name in on))
        recorder = Path(home) / 'recorder.lua'
        recorder.write_text(RECORDER)
        lines = subprocess.run(['lua', str(recorder)], env={'HOME': home}, check=True, stdout=subprocess.PIPE,
                               text=True).stdout.splitlines()
    rows = []
    for line in lines:
        keys, released, description, action = line.split('\t')
        *mods, key = keys.split(' + ')
        rows.append((frozenset(mods), key, released == 'true', description, action))
    return rows


def load(on=None):
    """The same, a key by what it types: the binds that share one count as one key."""
    return [(mods, DIGITS.get(key, key.lower()), *rest) for mods, key, *rest in written(on)]


def chords(rows):
    return {(' + '.join(sorted(mods)), key) for mods, key, *_ in rows}


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class BindsTest(unittest.TestCase):
    ALL = ('sidebar', 'read', 'music', 'home', 'passwords', 'translate')
    MODULES = {'sidebar': {('SUPER', 'b'), ('SUPER', 'a'), ('ALT + SUPER', 'b')}, 'read': {('SUPER', 'y')},
               'music': {('SUPER', 'm')}, 'home': {('SUPER', 'h')}, 'translate': {('SHIFT + SUPER', 't')},
               'passwords': {('CTRL + SUPER', 'p'), ('ALT + SUPER', 'p'), ('ALT + SHIFT + SUPER', 'p')}}

    def test_no_shortcut_is_bound_twice(self):
        by_chord = collections.defaultdict(list)
        for mods, key, released, _, action in load(self.ALL):
            by_chord[mods, key, released].append(action)
        for chord, actions in by_chord.items():
            # Two on purpose: one that runs only while the shell is dead, and Ctrl+Print, which saves and copies
            live = [a for a in actions if 'TEST_ALIVE' not in a]
            if chord[1] != 'print':
                self.assertEqual(len(live), 1, (chord, actions))

    def test_a_module_that_is_off_has_no_shortcut(self):
        every = chords(load(self.ALL))
        for module, keys in self.MODULES.items():
            self.assertLessEqual(keys, every, module)
            self.assertEqual(every - chords(load([m for m in self.ALL if m != module])), keys, module)

    def test_until_the_shell_first_runs_only_translation_has_none(self):
        self.assertEqual(chords(load(self.ALL)) - chords(load()), self.MODULES['translate'])


class LaunchTest(unittest.TestCase):
    def launch(self, installed, *commands):
        """What ran, each app a stand-in that writes down its name and arguments."""
        with tempfile.TemporaryDirectory(prefix='launch-') as folder:
            bin_dir, log = Path(folder) / 'bin', Path(folder) / 'log'
            bin_dir.mkdir()
            for name in (*installed, 'notify-send'):
                (bin_dir / name).write_text(f'#!/bin/sh\necho "$(/usr/bin/basename "$0") $*" >> "{log}"\n')
                (bin_dir / name).chmod(0o755)
            bash = shutil.which('bash')
            # The app runs in the background, so its pipe closing says it has ended
            subprocess.run([bash, str(LAUNCH), *commands], env={'PATH': str(bin_dir)}, stdout=subprocess.PIPE, timeout=10,
                           check=True)
            return log.read_text().strip()

    def test_the_first_app_installed_opens(self):
        self.assertEqual(self.launch(['second', 'third'], 'first', 'second --new', 'third'), 'second --new')

    def test_an_app_that_opens_in_the_terminal_counts_only_when_it_is_installed_itself(self):
        entries = ('command -v nvim && kitty -1 nvim', 'command -v micro && kitty -1 micro')
        self.assertEqual(self.launch(['kitty', 'micro'], *entries), 'kitty -1 micro')
        self.assertEqual(self.launch(['kitty', 'nvim', 'micro'], *entries), 'kitty -1 nvim')

    def test_with_none_installed_a_notification_names_them(self):
        said = self.launch(['kitty'], 'first', 'command -v btop && kitty -1 btop')
        self.assertTrue(said.startswith('notify-send'), said)
        self.assertIn('first, btop.', said)
        said = self.launch(['btop'], 'first', 'command -v btop && kitty -1 btop')
        self.assertIn('first, kitty.', said)


if __name__ == '__main__':
    unittest.main()
