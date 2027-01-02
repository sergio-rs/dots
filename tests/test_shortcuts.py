"""The desktop's shortcuts (hypr/hyprland/keybinds.lua), loaded in plain Lua against a stand-in for Hyprland's `hl`:
none is bound twice, none takes four keys, one that the sheet leaves out is a second way to something it lists, the
README's are bound, a module's keys are bound only while the shell says it's on (services/ShellKeys.qml writes them), and what the app keys run opens the
system's default (launch_default.sh), the first app installed or says there is none (launch_first_available.sh). In a real Hyprland: test_shortcuts_nested_hyprland.py.
Run with: python3 tests/run.py shortcuts
"""
import collections
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HYPR = Path(__file__).resolve().parents[1] / 'dots/.config/hypr'
LAUNCH = HYPR / 'hyprland/scripts/launch_first_available.sh'
RECORDER = f'package.path = "{HYPR}/?.lua;{HYPR}/?/init.lua;" .. package.path\n' + '''
local binds = {}
local function said(what)
    if type(what) ~= "table" then return tostring(what) end
    local parts = {}
    for key, value in pairs(what) do table.insert(parts, key .. "=" .. said(value)) end
    table.sort(parts)
    return "{" .. table.concat(parts, " ") .. "}"
end
-- hl.dsp.window.close() and the like: a table that says what was asked
local function dispatcher(name)
    return setmetatable({}, {
        __index = function(_, key) return dispatcher(name .. "." .. key) end,
        __call = function(_, what) return { name = name, what = what == nil and "" or said(what) } end,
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
-- A bind that runs a function is what the function does, on workspace 1 and with no zoom
local did
function hl.dispatch(action) table.insert(did, action.name .. " " .. action.what) end
function hl.exec_cmd(command) table.insert(did, command) end
function hl.config(options) table.insert(did, said(options)) end
function hl.get_config() return 2 end
function hl.get_active_workspace() return { id = 1 } end
function hl.get_current_submap() return "" end
local function acts(action)
    if type(action) == "table" then return action.name .. " " .. action.what end
    did = {}
    action()
    return table.concat(did, " ")
end
require("hyprland.lib")
require("hyprland.keybinds")
require("custom.keybinds")
for _, bind in ipairs(binds) do
    local what = acts(bind.action)
    print(bind.keys .. "\\t" .. tostring(bind.flags.release or false) .. "\\t" .. (bind.flags.description or "") .. "\\t" .. what:gsub("%s+", " ") .. "\\t" .. tostring(bind.flags.locked or false))
end
'''
DIGITS = {f'code:{9 + i}': str(i % 10) for i in range(1, 11)}


def written(on=None):
    """[(modifiers, key, released, description, action, locked)] as the files write them, with ON the shell's list of what's on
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
        keys, released, description, action, locked = line.split('\t')
        *mods, key = keys.split(' + ')
        rows.append((frozenset(mods), key, released == 'true', description, action, locked == 'true'))
    return rows


def load(on=None):
    """The same, a key by what it types: the binds that share one count as one key."""
    return [(mods, DIGITS.get(key, key.lower()), *rest) for mods, key, *rest in written(on)]


def chords(rows):
    return {(' + '.join(sorted(mods)), key) for mods, key, *_ in rows}


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class BindsTest(unittest.TestCase):
    ALL = ('sidebar', 'read', 'music', 'home', 'server', 'passwords', 'translate')
    MODULES = {'sidebar': {('SUPER', 'b')}, 'read': {('SUPER', 'y')}, 'music': {('SUPER', 'm')}, 'home': {('SUPER', 'h')}, 'server': {('SUPER', 'j')},
               'translate': {('SHIFT + SUPER', 't')},
               'passwords': {('SUPER', 'p'), ('SHIFT + SUPER', 'p')}}

    def test_no_shortcut_is_bound_twice(self):
        by_chord = collections.defaultdict(list)
        for mods, key, released, _, action, _ in load(self.ALL):
            by_chord[mods, key, released].append(action)
        for chord, actions in by_chord.items():
            # A second one on purpose runs only while the shell is dead
            live = [a for a in actions if 'TEST_ALIVE' not in a]
            self.assertEqual(len(live), 1, (chord, actions))

    def test_none_takes_four_keys(self):
        for mods, key, *_ in load(self.ALL):
            self.assertLessEqual(len(mods), 2, (mods, key))

    def test_one_the_sheet_leaves_out_is_a_second_way_to_something_it_lists(self):
        rows = load(self.ALL)
        listed = {action for *_, description, action, _ in rows if description}
        chords_listed = {(mods, key) for mods, key, _, description, *_ in rows if description}
        for mods, key, _, description, action, _ in rows:
            # A key with its name on it (volume, brightness) needs no line
            if description or key.startswith('xf86') or (mods, key) in chords_listed:
                continue
            if 'TEST_ALIVE' in action:  # For when the shell is down: what the key does with it up is what counts
                action = next(live for m, k, _, _, live, _ in rows if (m, k) == (mods, key) and 'TEST_ALIVE' not in live)
            self.assertIn(action, listed, (mods, key))

    def test_shift_captures_the_whole_screen_with_the_shell_down_or_the_screen_locked_too(self):
        does = collections.defaultdict(list)
        for mods, key, _, _, action, locked in load():
            does[mods, key].append((action, locked))
        for key, script in {'s': 'screenshot-screen.sh', 'r': 'record.sh --fullscreen --sound'}.items():
            with self.subTest(key=key):
                (action, locked), = does[frozenset({'SUPER', 'SHIFT'}), key]
                self.assertTrue(action.endswith(script), action)
                self.assertTrue(locked)
                self.assertTrue(any('TEST_ALIVE' in action for action, _ in does[frozenset({'SUPER'}), key]))
        self.assertEqual(does[frozenset(), 'print'], does[frozenset({'SUPER', 'SHIFT'}), 's'])

    def test_w_and_e_ask_for_the_systems_default_and_alt_f4_closes(self):
        does = {(mods, key): action for mods, key, _, _, action, _ in load()}
        for key, default in {'w': 'x-scheme-handler/https WebBrowser', 'e': 'inode/directory FileManager'}.items():
            self.assertIn(f'launch_default.sh {default} ', does[frozenset({'SUPER'}), key])
        self.assertEqual(does[frozenset({'ALT'}), 'f4'], does[frozenset({'SUPER'}), 'q'])

    def test_the_readmes_shortcuts_are_bound(self):
        table = (HYPR.parents[2] / 'README.md').read_text().split('## Shortcuts')[1].split('```')[0]
        rows = re.findall(r'^\| (<kbd>.*?) \| (.*) \|$', table, re.M)
        self.assertGreater(len(rows), 5)
        bound = {(' + '.join(sorted(mods)), key.replace('super_l', '')) for mods, key, *_ in load(self.ALL)}
        named = {'.': 'period', '←': 'left', '↑': 'up', '→': 'right', '↓': 'down'}
        for keys, does in rows:
            first, *others = re.findall(r'<kbd>(.*?)</kbd>', keys)
            self.assertEqual(first, 'Super')
            for key in others or ['']:
                key = named.get(key, key.lower())
                self.assertIn(('SUPER', key), bound, keys)
                if 'with <kbd>Shift</kbd>' in does:
                    self.assertIn(('SHIFT + SUPER', key), bound, keys)

    def test_a_module_that_is_off_has_no_shortcut(self):
        every = chords(load(self.ALL))
        for module, keys in self.MODULES.items():
            self.assertLessEqual(keys, every, module)
            self.assertEqual(every - chords(load([m for m in self.ALL if m != module])), keys, module)

    def test_until_the_shell_first_runs_only_translation_has_none(self):
        self.assertEqual(chords(load(self.ALL)) - chords(load()), self.MODULES['translate'])


class LaunchTest(unittest.TestCase):
    def launch(self, installed, *commands, say=False):
        """What ran, each app a stand-in that writes down its name and arguments; with SAY, what the script says would."""
        with tempfile.TemporaryDirectory(prefix='launch-') as folder:
            bin_dir, log = Path(folder) / 'bin', Path(folder) / 'log'
            bin_dir.mkdir()
            for name in (*installed, 'notify-send'):
                (bin_dir / name).write_text(f'#!/bin/sh\necho "$(/usr/bin/basename "$0") $*" >> "{log}"\n')
                (bin_dir / name).chmod(0o755)
            bash = shutil.which('bash')
            # The app runs in the background, so its pipe closing says it has ended
            log.touch()
            run = subprocess.run([bash, str(LAUNCH), *commands], env={'PATH': str(bin_dir), **({'LAUNCH_SAY': '1'} if say else {})},
                                 stdout=subprocess.PIPE, timeout=10, check=not say, text=True)
            return (run.stdout, log.read_text()) if say else log.read_text().strip()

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

    def test_asked_what_it_would_open_it_says_so_and_opens_nothing(self):
        entries = ('first', 'command -v nvim && kitty -1 nvim')
        self.assertEqual(self.launch(['kitty', 'nvim'], *entries, say=True), (entries[1] + '\n', ''))
        self.assertEqual(self.launch(['kitty'], *entries, say=True), ('', ''))


class DefaultAppTest(unittest.TestCase):
    """What Super+E opens with Dolphin-like `files` and an editor installed, and DEFAULT the system's app for a folder."""
    def opens(self, default, has_gio=True, say=False):
        with tempfile.TemporaryDirectory(prefix='default-') as folder:
            bin_dir, log, apps = Path(folder) / 'bin', Path(folder) / 'log', Path(folder) / 'share/applications'
            bin_dir.mkdir()
            apps.mkdir(parents=True)
            (apps / 'files.desktop').write_text('[Desktop Entry]\nCategories=Qt;System;FileManager;\n')
            (apps / 'editor.desktop').write_text('[Desktop Entry]\nCategories=TextEditor;NotAFileManager;\n')
            does = {'xdg-mime': f'echo "{default}"', 'first': f'echo first >> "{log}"',
                    **({'gio': f'echo "$1 $(/usr/bin/basename "$2")" >> "{log}"'} if has_gio else {})}
            for name, what in does.items():
                (bin_dir / name).write_text(f'#!/bin/sh\n{what}\n')
                (bin_dir / name).chmod(0o755)
            for name in ('grep', 'dirname', 'bash'):
                (bin_dir / name).symlink_to(shutil.which(name))
            log.touch()
            run = subprocess.run([shutil.which('bash'), str(LAUNCH.with_name('launch_default.sh')), 'inode/directory', 'FileManager', 'first'],
                                 env={'PATH': str(bin_dir), 'HOME': folder, 'XDG_DATA_DIRS': f'{folder}/none:{folder}/share',
                                      **({'LAUNCH_SAY': '1'} if say else {})}, stdout=subprocess.PIPE, timeout=10, check=True, text=True)
            return (run.stdout.strip().removeprefix(folder), log.read_text()) if say else log.read_text().strip()

    def test_the_systems_default_opens(self):
        self.assertEqual(self.opens('files.desktop'), 'launch files.desktop')

    def test_with_none_or_one_of_another_kind_the_first_installed_opens(self):
        for default in ('', 'gone.desktop', 'editor.desktop'):
            with self.subTest(default=default):
                self.assertEqual(self.opens(default), 'first')
        self.assertEqual(self.opens('files.desktop', has_gio=False), 'first')

    def test_asked_what_it_would_open_it_says_so_and_opens_nothing(self):
        self.assertEqual(self.opens('files.desktop', say=True), ('/share/applications/files.desktop', ''))
        self.assertEqual(self.opens('editor.desktop', say=True), ('first', ''))


if __name__ == '__main__':
    unittest.main()
