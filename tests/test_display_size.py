"""The size Settings keeps for each screen (hypr/custom/displaySizes.lua), in plain Lua against a stand-in for
Hyprland's `hl` that adds up and picks monitor rules as Hyprland 0.57 does (hlMonitor, CMonitorRuleManager::get): a
rule starts from the one with its `output`, the last that names a screen wins, and "" is for the rest. What each screen
has afterwards, that only the scale is another, that a trial goes back, and what is kept over a restart. With a real
Hyprland: test_display_size_nested_hyprland.py.
Run with: python3 tests/run.py display_size
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HYPR = Path(__file__).resolve().parents[1] / 'dots/.config/hypr'
STAND_IN = f'package.path = "{HYPR}/?.lua;" .. package.path\n' + r'''
local screens, given, handlers, timers = {}, {}, {}, {}
hl = {}
function hl.get_monitors() return screens end
function hl.get_active_window() end
function hl.on(event, handler) handlers[event] = handler end
function hl.timer(action, options)
    assert(options.type == "oneshot")
    table.insert(timers, { action = action, after = options.timeout })
end
local function monitor(spec)
    local rule = { mode = "preferred", position = "auto", scale = "auto", transform = 0 }
    for i, other in ipairs(given) do
        if other.output == spec.output then rule = table.remove(given, i) break end
    end
    for field, value in pairs(spec) do rule[field == "reserved_area" and "reserved" or field] = value end
    table.insert(given, rule)
end
local function rule_of(screen)
    for i = #given, 1, -1 do
        local wanted = given[i].output:match("^desc:%s*(.-)%s*$")
        if given[i].output == screen.name or wanted and screen.description:sub(1, #wanted) == wanted then return given[i] end
    end
    for _, rule in ipairs(given) do
        if rule.output == "" then return rule end
    end
end

-- What a test does. HOME's files are read again, as when the session starts or the config reloads
function start(rules)
    given, handlers, timers, hl.monitor = {}, {}, {}, monitor
    package.loaded["custom.displaySizes"] = nil
    require("custom.displaySizes")
    rules()
    displaySizes.apply()
end
function plug(name, description, more)
    local screen = { name = name, description = description or "", serial = "", enabled = true, is_mirror = false, width = 2560, height = 1600,
        x = 0, y = 0, scale = 1, transform = 0 }
    for field, value in pairs(more or {}) do screen[field] = value end
    table.insert(screens, screen)
    look(name .. " as it comes")
    if handlers["monitor.added"] then handlers["monitor.added"](screen) end
end
function unplug(name)
    for i, screen in ipairs(screens) do
        if screen.name == name then
            table.remove(screens, i)
            if handlers["monitor.removed"] then handlers["monitor.removed"](screen) end
        end
    end
end
function pass(seconds) -- Time goes by
    local due = timers
    timers = {}
    for _, timer in ipairs(due) do
        if timer.after <= seconds * 1000 then timer.action() else table.insert(timers, timer) end
    end
end
-- Each screen's rule, as Hyprland would apply it: a field that says the default is as none
local nothing = { disabled = false, vrr = -1, reserved = 0, cm = "srgb", bitdepth = 8, sdrbrightness = 1 }
function look(title)
    local each = {}
    for _, screen in ipairs(screens) do
        local fields = {}
        for field, value in pairs(rule_of(screen)) do
            if field ~= "output" and value ~= nothing[field] then table.insert(fields, ('"%s": "%s"'):format(field, value)) end
        end
        table.insert(each, ('"%s": {%s}'):format(screen.name, table.concat(fields, ", ")))
    end
    print(('["%s", {%s}]'):format(title, table.concat(each, ", ")))
end
function say(title, answer) print(('["%s", %s]'):format(title, answer)) end
'''
FULL = {'mode': '2560x1600@165', 'position': '1920x0', 'transform': '2', 'vrr': '1', 'cm': 'hdr', 'bitdepth': '10', 'sdrbrightness': '1.2'}
FULL_LUA = 'mode = "2560x1600@165", position = "1920x0", transform = 2, vrr = 1, cm = "hdr", bitdepth = 10, sdrbrightness = 1.2, scale = 1'
DESKTOP = 'hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })'
PLAIN = {'mode': 'preferred', 'position': 'auto', 'transform': '0'}


def rules(*lines):
    return f'start(function() {DESKTOP} {" ".join(lines)} end)'


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class DisplaySizeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='display-size-')
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.folder = self.home / '.config/hypr/hyprland/shellOverrides'
        self.folder.mkdir(parents=True)
        self.file = self.folder / 'display-sizes'

    def play(self, *steps):
        """What `look` and `say` said, by name, after STEPS (Lua). Each call is a session of its own."""
        script = self.home / 'script.lua'
        script.write_text(STAND_IN + '\n'.join(steps))
        said = subprocess.run(['lua', str(script)], capture_output=True, text=True, env={'HOME': str(self.home), 'PATH': '/usr/bin:/bin'})
        self.assertEqual(said.returncode, 0, said.stderr)
        return dict(json.loads(line) for line in said.stdout.splitlines())

    def test_only_the_scale_of_only_that_screen_changes(self):
        """Wherever its rule is, and however it names the screen."""
        for name, rule, before in (
                ('by connector', f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})', FULL),
                ('by description', f'hl.monitor({{ output = "desc:Acme Wide", {FULL_LUA} }})', FULL),
                ('by both, the description last', f'hl.monitor({{ output = "DP-1", mode = "800x600@60", cm = "wide", icc = "/a.icc" }}) '
                                                  f'hl.monitor({{ output = "desc:Acme Wide", {FULL_LUA} }})', FULL),
                ('by both, the connector last', f'hl.monitor({{ output = "desc:Acme Wide S1", mode = "800x600@60", icc = "/a.icc" }}) '
                                                f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})', FULL),
                ('a rate from an earlier rule', 'hl.monitor({ output = "DP-1", mode = "2560x1600@165" }) hl.monitor({ output = "DP-1", mode = "1280x800" })',
                 {**PLAIN, 'mode': '1280x800@165'}),
                ('by none', '', PLAIN)):
            with self.subTest(name):
                seen = self.play(rules(rule, 'hl.monitor({ output = "eDP-1", mode = "1920x1200@60", position = "0x0", scale = 1.5 })'),
                                 'plug("eDP-1", "Acme Panel")', 'plug("DP-1", "Acme Wide S1")', 'look("before")',
                                 'displaySizes.try("DP-1", 1.25)', 'look("trial")', 'pass(15)', 'look("after")')
                self.assertEqual(seen['trial']['DP-1'], {**before, 'scale': '1.25'})
                self.assertEqual(seen['trial']['eDP-1'], seen['before']['eDP-1'])
                self.assertEqual({**seen['after']['DP-1'], 'scale': None}, {**before, 'scale': None})
                self.assertEqual(seen['after']['DP-1']['scale'], seen['before']['DP-1']['scale'])

    def test_a_trial_goes_back_by_itself_and_leaves_nothing(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'say("asked", displaySizes.try("DP-1", 2))', 'pass(14)', 'look("before the end")',
                         'pass(15)', 'look("at the end")', 'say("then", displaySizes.keep())')
        self.assertEqual(seen['asked']['trial']['name'], 'DP-1')
        self.assertIn(seen['asked']['trial']['left'], (14, 15))
        self.assertEqual(seen['before the end']['DP-1']['scale'], '2')
        self.assertEqual(seen['at the end']['DP-1'], {**PLAIN, 'scale': 'auto'})
        self.assertIsNone(seen['then']['trial'])
        self.assertIsNone(seen['then']['screens'][0]['chosen'])  # Too late to keep it
        self.assertFalse(self.file.exists())

    def test_a_trial_goes_back_to_the_size_kept_before(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 1.25)', 'displaySizes.keep()', 'displaySizes.try("DP-1", 2)',
                         'displaySizes.try("DP-1", 2.5)', 'look("trial")', 'say("undone", displaySizes.undo())', 'look("undone")')
        self.assertEqual(seen['trial']['DP-1']['scale'], '2.5')
        self.assertEqual(seen['undone']['DP-1']['scale'], '1.25')

    def test_the_first_trials_clock_doesnt_end_the_next_or_what_was_kept(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 1.25)', 'displaySizes.undo()', 'local clock = pass',
                         'displaySizes.try("DP-1", 2)', 'displaySizes.keep()', 'pass(60)', 'look("kept")')
        self.assertEqual(seen['kept']['DP-1']['scale'], '2')

    def test_a_kept_size_is_there_from_the_start_of_the_next_session(self):
        yours = f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})'
        self.play(rules(yours), 'plug("DP-1", "Acme Wide S1", { serial = "S1" })', 'displaySizes.try("DP-1", 1.6)', 'displaySizes.keep()')
        self.assertEqual([path.name for path in self.folder.iterdir()], ['display-sizes'])  # The one file written
        seen = self.play(rules(yours), 'plug("DP-1", "Acme Wide S1", { serial = "S1" })', 'say("said", displaySizes.list())')
        self.assertEqual(seen['DP-1 as it comes']['DP-1'], {**FULL, 'scale': '1.6'})  # No first moment at another size
        self.assertEqual({key: seen['said']['screens'][0][key] for key in ('chosen', 'own', 'model', 'placed')},
                         {'chosen': 1.6, 'own': 1, 'model': 'Acme Wide', 'placed': True})

    def test_a_screen_that_goes_and_comes_keeps_its_size_and_another_there_doesnt_take_it(self):
        self.play(rules(), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 2)', 'displaySizes.keep()')
        seen = self.play(rules(), 'plug("eDP-1", "Acme Panel")', 'plug("DP-1", "Projector")', 'look("another")', 'unplug("DP-1")',
                         'plug("DP-1", "Acme Wide")', 'unplug("DP-1")', 'plug("DP-1", "Projector")')
        for moment in ('another', 'DP-1 as it comes'):
            self.assertEqual(seen[moment]['DP-1'], {**PLAIN, 'scale': 'auto'})
            self.assertEqual(seen[moment]['eDP-1'], {**PLAIN, 'scale': 'auto'})

    def test_on_another_connector_it_has_that_ones_rule_with_its_size(self):
        both = ['hl.monitor({ output = "DP-1", mode = "2560x1600@165", position = "0x0", transform = 1, scale = 1 })',
                'hl.monitor({ output = "DP-2", position = "1600x0", scale = 1 })']
        self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 2)', 'displaySizes.keep()')
        seen = self.play(rules(*both), 'plug("DP-2", "Acme Wide")', 'look("there")', rules(*both), 'look("reloaded")')
        for moment in ('there', 'reloaded'):
            self.assertEqual(seen[moment]['DP-2'], {**PLAIN, 'position': '1600x0', 'scale': '2'})

    def test_two_alike_have_a_size_each_and_their_own_places(self):
        both = ['hl.monitor({ output = "DP-1", position = "0x0", scale = 1 })', 'hl.monitor({ output = "DP-2", position = "2560x0", scale = 1 })']
        self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'plug("DP-2", "Acme Wide")', 'displaySizes.try("DP-2", 1.25)', 'displaySizes.keep()')
        seen = self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'plug("DP-2", "Acme Wide")', 'look("both")')
        self.assertEqual(seen['both'], {'DP-1': {**PLAIN, 'position': '0x0', 'scale': '1'}, 'DP-2': {**PLAIN, 'position': '2560x0', 'scale': '1.25'}})

    def test_one_alike_that_comes_later_keeps_its_own_rule(self):
        """Off by its rule, say: the first one's size reaches it by the description, and must not turn it on."""
        both = ['hl.monitor({ output = "DP-1", position = "0x0", scale = 1 })', 'hl.monitor({ output = "DP-2", disabled = true })']
        for later in ('Acme Wide', 'Acme Wide S2'):
            with self.subTest(later):
                seen = self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 1.25)', 'displaySizes.keep()',
                                 f'plug("DP-2", "{later}", {{ enabled = false }})', 'look("both")', 'say("said", displaySizes.list())')
                self.assertEqual(seen['both'], {'DP-1': {**PLAIN, 'position': '0x0', 'scale': '1.25'},
                                                'DP-2': {**PLAIN, 'scale': 'auto', 'disabled': 'true'}})
                self.assertEqual([screen['name'] for screen in seen['said']['screens']], ['DP-1'])  # One that's off has no row

    def test_one_alike_that_comes_back_has_its_own_rule_whatever_the_other_was_given(self):
        both = [f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})', 'hl.monitor({ output = "DP-2", mode = "1920x1080@60", position = "0x0", scale = 1 })']
        for other in ('Acme Wide', 'Acme Wide S2'):
            with self.subTest(other):
                self.file.unlink(missing_ok=True)
                seen = self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 1.25)', 'displaySizes.keep()', f'plug("DP-2", "{other}")',
                                 'look("before")', 'unplug("DP-2")', 'displaySizes.try("DP-1", 2)', 'displaySizes.keep()', f'plug("DP-2", "{other}")', 'look("back")')
                self.assertEqual(seen['back']['DP-2'], seen['before']['DP-2'])
                self.assertEqual(seen['back']['DP-1']['scale'], '2')

    def test_fields_of_a_rule_that_lost_dont_come_back(self):
        """Hyprland adds a rule to the one there is with its `output`: this screen has no description, so it's named by its connector."""
        lost = 'hl.monitor({ output = "DP-1", mode = "800x600@75", position = "50x50", transform = 2, vrr = 1, reserved_area = 40, scale = 1.5 })'
        seen = self.play(rules(lost, 'hl.monitor({ output = "desc:", mode = "1280x720", scale = 1 })'), 'plug("DP-1")', 'displaySizes.try("DP-1", 1.25)',
                         'look("trial")', 'displaySizes.undo()', 'look("undone")')
        plain = {**PLAIN, 'mode': '1280x720@60'}
        self.assertEqual(seen['trial']['DP-1'], {**plain, 'scale': '1.25'})
        self.assertEqual(seen['undone']['DP-1'], {**plain, 'scale': '1'})

    def test_a_trial_ends_when_its_screen_leaves(self):
        for next_one, where in (('Projector', 'DP-3'), ('Acme Wide', 'DP-4')):
            with self.subTest(next_one):
                seen = self.play(rules(), 'plug("DP-3", "Acme Wide")', 'displaySizes.try("DP-3", 2)', 'unplug("DP-3")', f'plug("{where}", "{next_one}")',
                                 'say("said", displaySizes.list())', 'look("then")', 'say("late", displaySizes.keep())')
                self.assertIsNone(seen['said']['trial'])
                self.assertEqual(seen['then'][where]['scale'], 'auto')
                self.assertEqual(seen['late']['problem'], 'over')
                self.assertFalse(self.file.exists())

    def test_a_trial_goes_on_when_another_screen_leaves(self):
        seen = self.play(rules(), 'plug("DP-3", "Acme Wide")', 'plug("DP-4", "Projector")', 'displaySizes.try("DP-3", 2)', 'unplug("DP-4")',
                         'say("said", displaySizes.list())')
        self.assertEqual(seen['said']['trial']['name'], 'DP-3')

    def test_a_size_kept_for_the_connector_wins_over_one_for_the_description(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 1.5)', 'displaySizes.keep()', 'plug("DP-2", "Acme Wide")',
                         'displaySizes.try("DP-2", 1.25)', 'displaySizes.keep()', 'unplug("DP-1")', 'say("alone", displaySizes.undo())', 'look("then")')
        self.assertEqual(seen['alone']['screens'][0]['chosen'], 1.25)
        self.assertEqual(seen['then']['DP-2']['scale'], '1.25')

    def test_automatic_wins_over_a_scale_in_a_rule_and_the_rules_own_is_nothing_to_keep(self):
        yours = 'hl.monitor({ output = "DP-1", scale = 1.33 })'
        seen = self.play(rules(yours), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", "auto")', 'displaySizes.keep()', 'look("automatic")',
                         rules(yours), 'look("reloaded")', 'displaySizes.try("DP-1", 1.3333333)', 'say("own", displaySizes.keep())', 'look("own rule")')
        self.assertEqual(seen['automatic']['DP-1']['scale'], 'auto')
        self.assertEqual(seen['reloaded']['DP-1']['scale'], 'auto')
        self.assertIsNone(seen['own']['screens'][0]['chosen'])
        self.assertEqual(seen['own']['screens'][0]['own'], 1.33)

    def test_a_size_that_cant_be_saved_goes_back(self):
        shutil.rmtree(self.folder)
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 2)', 'say("said", displaySizes.keep())', 'pass(15)', 'look("then")')
        self.assertEqual(seen['said']['problem'], 'unsaved')
        self.assertEqual(seen['then']['DP-1']['scale'], 'auto')

    def test_a_file_that_makes_no_sense_changes_nothing(self):
        self.file.write_text('nonsense\n1.2.3\tDP-1\tone\tAcme Wide\n\t\t\t\nos.exit()\n')
        self.assertEqual(self.play(rules(), 'plug("DP-1", "Acme Wide")', 'look("then")')['then']['DP-1'], {**PLAIN, 'scale': 'auto'})

    def test_a_screen_that_has_gone_or_an_odd_name_is_no_error(self):
        seen = self.play(rules(), r'plug("DP-1", "Acme \"Wide\" \\ 27")', 'say("gone", displaySizes.try("DP-9", 2))')
        self.assertEqual(seen['gone']['problem'], 'gone')
        self.assertIsNone(seen['gone']['trial'])
        self.assertEqual(seen['gone']['screens'][0]['model'], 'Acme "Wide" \\ 27')


if __name__ == '__main__':
    unittest.main()
