"""Workspaces per screen in a real Hyprland (tests/nested_hyprland.py: one of the test's own, out of the session's
reach), with real windows, keys and wheel, and a second screen plugged in and out. Skipped where there is no Hyprland
(CI) or little memory. Its rules one by one, in plain Lua: test_workspaces_per_screen.py.
Run with: python3 tests/run.py workspaces_nested
"""
import unittest

import nested_hyprland

START = '''
seen = {}
def note(name):
    seen[name] = {"windows": h.windows(), "on": h.on(), "shown": h.shown(), "focused": h.focused(), "errors": h.ctl("configerrors")}
'''


class Nested(unittest.TestCase):
    SCRIPT = ''
    FILES = {}

    @classmethod
    def setUpClass(cls):
        why = nested_hyprland.missing()
        if why:
            raise unittest.SkipTest(why)
        cls.run_once()

    @classmethod
    def run_once(cls):
        cls.seen = nested_hyprland.run(START + cls.SCRIPT + '\nanswer({"main": h.main, **seen})', files=cls.FILES)
        cls.main = cls.seen.pop('main')


# Each key on the second screen, where the first has windows on 1 and 3
class KeysTest(Nested):
    KEYS = {'super+3': 13, 'ctrl+super+right': 14, 'super+pageup': 13, 'super+pagedown': 14, 'super+wheeldown': 13, 'super+wheelup': 14,
            'ctrl+super+wheeldown': 13, 'ctrl+super+down': 18, 'ctrl+super+up': 13, 'super+1': 11, 'super+wheeldown again': 11,
            'ctrl+super+left': 11, 'super+0': 20}
    SENDS = {'super+shift+2': 12, 'super+alt+3': 13}
    CARRIES = {'super+shift+pagedown': 14, 'super+shift+pageup': 13, 'super+shift+wheelup': 14, 'super+shift+wheeldown': 13,
               'ctrl+super+shift+right': 14, 'super+alt+wheeldown': 13}
    SCRIPT = f'''
h.window("a")
h.press("combo super+3")
h.window("c")
h.plug("SECOND")
h.look("SECOND")
for keys in {list(KEYS)!r}:
    h.press("combo " + keys.split()[0])
    note(keys)
h.press("combo super+1")
h.window("w")
for keys in {list(SENDS)!r}:
    h.press("combo " + keys)
    note(keys)
    h.press("combo super+" + keys[-1])
for keys in {list(CARRIES)!r}:
    h.press("combo " + keys)
    note(keys)
h.look(h.main)
h.press("combo super+1")
note("first screen's 1")
h.press("combo super+wheelup")
note("first screen's wheel")
'''

    def test_going_to_one_moves_only_the_screen_in_use(self):
        for keys, there in self.KEYS.items():
            with self.subTest(keys=keys):
                self.assertEqual(self.seen[keys]['shown'], {self.main: 3, 'SECOND': there})
                self.assertEqual(self.seen[keys]['focused'], 'SECOND')

    def test_sending_a_window_keeps_it_on_the_screen_in_use(self):
        for keys, there in {**self.SENDS, **self.CARRIES}.items():
            with self.subTest(keys=keys):
                self.assertEqual(self.seen[keys]['windows'], {'a': 1, 'c': 3, 'w': there})
                self.assertEqual(self.seen[keys]['on']['w'], 'SECOND')

    def test_the_other_screen_has_its_own_1(self):
        self.assertEqual(self.seen["first screen's 1"]['shown'][self.main], 1)
        self.assertEqual(self.seen["first screen's wheel"]['shown'][self.main], 2)
        self.assertEqual(self.seen["first screen's 1"]['shown']['SECOND'], self.seen["first screen's wheel"]['shown']['SECOND'])


class PlugTest(Nested):
    SCRIPT = '''
h.window("a")
h.plug("SECOND")
h.look("SECOND")
h.window("left")
h.window("right")
h.do('hl.dsp.window.move({ direction = "l" })')
h.press("combo super+4")
h.window("fourth")
seen["tiled"] = h.boxes()
note("before")
h.unplug("SECOND")
note("unplugged")
h.press("combo super+3")
note("super+3")
h.ctl("reload")
note("reloaded")
h.plug("SECOND")
note("back")
seen["tiled back"] = h.boxes()
# Every screen off and on, as a sleep does, the second one first
h.unplug("SECOND")
h.ctl("eval", 'hl.monitor({ output = "%s", disabled = true })' % h.main)
import time; time.sleep(1)
h.plug("SECOND")
time.sleep(1)
note("second alone")
h.ctl("eval", 'hl.monitor({ output = "%s", disabled = false, mode = "1280x720@60", position = "auto", scale = 1 })' % h.main)
time.sleep(1)
note("both")
'''

    def test_its_windows_go_after_the_other_screens_and_the_keys_reach_them(self):
        self.assertEqual(self.seen['before']['windows'], {'a': 1, 'left': 11, 'right': 11, 'fourth': 14})
        self.assertEqual(self.seen['unplugged']['windows'], {'a': 1, 'left': 2, 'right': 2, 'fourth': 3})
        self.assertEqual(self.seen['super+3']['shown'], {self.main: 3})

    def test_they_go_back_as_they_were(self):
        self.assertEqual(self.seen['reloaded']['windows'], self.seen['unplugged']['windows'])
        self.assertEqual(self.seen['back']['windows'], self.seen['before']['windows'])
        self.assertEqual(self.seen['back']['on'], self.seen['before']['on'])
        self.assertEqual(self.seen['tiled back'], self.seen['tiled'])

    def test_every_screen_off_and_on_in_another_order(self):
        self.assertEqual(sorted(self.seen['second alone']['windows'].values()), [1, 1, 4, 5])
        self.assertEqual(self.seen['both']['windows'], self.seen['before']['windows'])
        self.assertEqual(self.seen['both']['on'], self.seen['before']['on'])

    def test_the_config_has_no_errors(self):
        self.assertEqual({state['errors'] for name, state in self.seen.items() if 'errors' in state}, {''})


# Screens that come and go faster than anything settles, with a config read again in between, and a lock screen's own
# empty workspaces shown meanwhile (Lock.qml)
class QuickTest(Nested):
    SCRIPT = '''
h.window("a")
h.window("hidden")
h.do('hl.dsp.window.move({ workspace = "special:special", follow = false })')
h.press("combo super+2")
h.window("full")
h.do("hl.dsp.window.fullscreen()")
h.plug("SECOND")
h.look("SECOND")
for n in (1, 2, 0):
    h.press("combo super+%d" % n)
    h.window("s%d" % n)
h.press("combo ctrl+super+right")
h.window("eleventh")
h.press("combo super+3")
note("super+3 from the eleventh")
h.window("float")
h.do("hl.dsp.window.float()")
def flags():
    return {window["title"]: [window["floating"], window["fullscreen"]] for window in h.ask("clients")}
seen["flags"] = flags()
note("before")
gone, back = "output remove SECOND", "output create headless SECOND"
for _ in range(5):
    h.batch(gone, back)
for _ in range(5):
    h.ctl("output", "remove", "SECOND")
    h.ctl("output", "create", "headless", "SECOND")
note("quick")
h.batch(gone, "reload")
note("reload in the unplug")
h.batch("reload", back, *["reload"] * 5)
note("reload in the plug")
h.unplug("SECOND")
h.do("hl.dsp.focus({ workspace = 2147483645 })")
h.plug("SECOND")
h.look(h.main)
h.do("hl.dsp.focus({ workspace = 2 })")
note("plugged in while locked")
for name in ("SECOND", h.main): # None left
    h.switch(name, False)
for name in ("SECOND", h.main):
    h.switch(name, True)
note("all off and on")
seen["flags after"] = flags()
seen["reached"] = h.reached()
'''

    def test_no_window_is_lost_and_each_is_back_where_it_was(self):
        before = self.seen['before']
        self.assertEqual(before['windows'], {'a': 1, 'hidden': 'special:special', 'full': 2, 's1': 11, 's2': 12, 's0': 20,
                                             'eleventh': 21, 'float': 13})
        for name in ('quick', 'reload in the plug', 'plugged in while locked', 'all off and on'):
            with self.subTest(name=name):
                self.assertEqual({**self.seen[name], 'shown': 0, 'focused': 0}, {**before, 'shown': 0, 'focused': 0})
        self.assertEqual(self.seen['flags after'], self.seen['flags'])

    def test_with_the_screen_gone_the_number_keys_reach_them(self):
        self.assertEqual(self.seen['reload in the unplug']['windows'], {
            'a': 1, 'hidden': 'special:special', 'full': 2, 's1': 3, 's2': 4, 'float': 5, 's0': 6, 'eleventh': 7})

    def test_the_keys_reach_each(self):
        self.assertLessEqual({11, 12, 13, 20, 21}, set(self.seen['reached']['SECOND']))
        self.assertLessEqual({1, 2}, set(self.seen['reached'][self.main]))

    def test_a_number_from_past_the_tenth_is_the_screens_own(self):
        self.assertEqual(self.seen['super+3 from the eleventh']['shown'], {self.main: 2, 'SECOND': 13})


# What goes wrong in it stays in it: the rest of the config loads, and the keys work
class Failing(Nested):
    SCRIPT = '''
h.window("a")
h.press("combo super+3")
h.window("c")
h.plug("SECOND")
h.look("SECOND")
h.window("s")
note("on")
h.press("combo super+wheelup")
h.press("combo super+wheeldown")
note("wheel")
h.unplug("SECOND")
h.ctl("reload")
note("unplugged")
'''

    def test_the_keys_work_and_no_window_is_lost(self):
        for name in ('on', 'wheel', 'unplugged'):
            self.assertEqual(sorted(self.seen[name]['windows']), ['a', 'c', 's'])
            self.assertEqual(self.seen[name]['windows']['c'], 3)
            self.assertLess(max(self.seen[name]['windows'].values()), 20)


class NoFilesTest(Failing):
    FILES = {'.config/hypr/before.lua': '''
os.execute('mkdir -p "$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/workspace-screens" ~/.local/state/quickshell/user/workspace-screens')
'''}


class NoRuntimeFolderTest(Failing):
    FILES = {'.config/hypr/before.lua': '''
local getenv = os.getenv
os.getenv = function(name) return name ~= "XDG_RUNTIME_DIR" and getenv(name) or nil end
'''}


class HandlerErrorTest(Failing):
    FILES = {'.config/hypr/before.lua': 'hl.get_workspaces = function() error("broken") end'}


# The new files arrive in a session with one series: windows on 1 and 4 of one screen, 2, 3 and 5 of the other
class ArrivalTest(Nested):
    SCRIPT = '''
from pathlib import Path
file = Path.home() / ".config/hypr/custom/workspaces.lua"
text = file.read_text()
file.unlink()
h.ctl("reload")
h.plug("SECOND")
def fill(screen, ids):
    for id in ids:
        h.look(screen)
        h.do("hl.dsp.focus({ workspace = %d })" % id)
        h.window(str(id))
h.do("hl.dsp.focus({ workspace = 7 })")
fill("SECOND", [2, 3, 5])
fill(h.main, [1, 4])
note("before")
file.write_text(text)
h.ctl("reload")
note("after")
h.look("SECOND")
for n in (2, 3, 5):
    h.press("combo super+%d" % n)
    note("super+%d" % n)
'''

    def test_every_window_stays_on_its_screen_with_its_number(self):
        self.assertEqual(self.seen['before']['windows'], {str(id): id for id in range(1, 6)})
        self.assertEqual(self.seen['after']['windows'], {'1': 1, '4': 4, '2': 12, '3': 13, '5': 15})
        self.assertEqual(self.seen['after']['on'], self.seen['before']['on'])
        self.assertEqual(self.seen['after']['shown'], {self.main: 4, 'SECOND': 15})

    def test_the_keys_reach_each(self):
        for number in (2, 3, 5):
            self.assertEqual(self.seen[f'super+{number}']['shown'], {self.main: 4, 'SECOND': 10 + number})


# nwg-displays writes this file: the numbers are the user's
class OwnRulesTest(Nested):
    FILES = {'.config/hypr/workspaces.lua': 'for id = 1, 9 do\n    hl.workspace_rule({ workspace = tostring(id), '
                                            'monitor = id > 5 and "SECOND" or "WAYLAND-1" })\nend\n'}
    SCRIPT = '''
h.window("a")
h.plug("SECOND")
note("on")
h.press("combo super+7")
note("super+7")
'''

    def test_they_stay_as_the_user_bound_them(self):
        self.assertEqual(self.seen['on']['shown'], {self.main: 1, 'SECOND': 6})
        self.assertEqual(self.seen['super+7']['shown'], {self.main: 1, 'SECOND': 7})


del Nested, Failing

if __name__ == '__main__':
    unittest.main()
