"""The size Settings keeps for each screen (hypr/custom/displaySizes.lua), in plain Lua against a stand-in for
Hyprland's `hl` that adds up and picks monitor rules as Hyprland 0.57 does (hlMonitor, CMonitorRuleManager::get): a
rule starts from the one with its `output`, the last that names a screen wins, "" is for the rest, and nothing is said
of a screen that comes with its rule off. What each screen has afterwards, that only the scale is another, that a trial
goes back, and what is kept over a restart. With a real Hyprland: test_display_size_nested_hyprland.py.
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
local screens, given, handlers, timers, held, automatic, now = {}, {}, {}, {}, {}, {}, 0
hl = {}
function hl.get_monitors() return screens end
function hl.get_active_window() end
function hl.on(event, handler) handlers[event] = handler end
function hl.timer(action, options)
    assert(options.type == "oneshot")
    table.insert(timers, { action = action, at = now + options.timeout / 1000 })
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
-- Each screen as its rule says, as Hyprland leaves it a moment after
local function draw()
    local right = 0
    for _, screen in ipairs(screens) do
        local rule = rule_of(screen)
        screen.enabled = not rule.disabled
        screen.width, screen.height = tostring(rule.mode):match("^(%d+)x(%d+)")
        screen.width, screen.height = math.tointeger(screen.width) or screen.widest, math.tointeger(screen.height) or screen.highest
        screen.scale = held[screen.name] or tonumber(rule.scale) or automatic[screen.name] or 1
        local x, y = tostring(rule.position):match("^(%-?%d+)x(%-?%d+)$")
        screen.x, screen.y, screen.transform = math.tointeger(x) or right, math.tointeger(y) or 0, rule.transform
        right = screen.x + screen.width // screen.scale
    end
    handlers["monitor.layout_changed"]()
end

-- What a test does. HOME's files are read again, as when the session starts or the config reloads
function start(rules)
    given, handlers, timers, hl.monitor = {}, {}, {}, monitor
    package.loaded["custom.displaySizes"] = nil
    require("custom.displaySizes")
    rules()
    displaySizes.apply()
    draw()
end
function hold(name, scale) held[name] = scale end -- By another program
function dense(name, scale) automatic[name] = scale end -- What "auto" comes to
function plug(name, description, more)
    local screen = { name = name, description = description or "", serial = "", is_mirror = false, widest = 2560, highest = 1600, enabled = false, scale = 1 }
    for field, value in pairs(more or {}) do screen[field] = value end
    table.insert(screens, screen)
    look(name .. " as it comes")
    draw()
end
function unplug(name)
    for i, screen in ipairs(screens) do
        if screen.name == name then
            handlers["monitor.removed"](screen) -- It's still among them
            table.remove(screens, i)
        end
    end
    draw()
end
function reach(time) -- What is due by then
    draw()
    while true do
        table.sort(timers, function(a, b) return a.at < b.at end)
        if not timers[1] or timers[1].at > time then break end
        now = timers[1].at
        table.remove(timers, 1).action()
        draw()
    end
    now = time
end
function pass(seconds) reach(now + seconds) end
function keep(name, size)
    displaySizes.try(name, size)
    pass(2)
    local said = displaySizes.keep()
    draw()
    return said
end
-- Each screen's rule, as Hyprland would apply it: a field that says the default is as none
local nothing = { disabled = false, vrr = -1, reserved = 0, cm = "srgb", bitdepth = 8, sdrbrightness = 1, max_luminance = -1 }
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
OWN = {**PLAIN, 'scale': 'auto'}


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

    def kept(self):
        return self.file.read_text().splitlines()[1:] if self.file.exists() else []

    def test_only_the_scale_of_only_that_screen_changes(self):
        """Wherever its rule is, and however it names the screen; and all is as before when the trial is over."""
        for name, rule, before in (
                ('by connector', f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})', FULL),
                ('by description', f'hl.monitor({{ output = "desc:Acme Wide", {FULL_LUA} }})', FULL),
                ('by both, the description last', 'hl.monitor({ output = "DP-1", mode = "800x600@60", cm = "wide", reserved_area = 40, max_luminance = 300 }) '
                                                  f'hl.monitor({{ output = "desc:Acme Wide", {FULL_LUA} }})', FULL),
                ('by both, the connector last', f'hl.monitor({{ output = "desc:Acme Wide S1", mode = "800x600@60" }}) '
                                                f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})', FULL),
                ('a rate from an earlier rule', 'hl.monitor({ output = "DP-1", mode = "2560x1600@165" }) hl.monitor({ output = "DP-1", mode = "2560x1440" })',
                 {**PLAIN, 'mode': '2560x1440@165'}),
                ('by none', '', PLAIN)):
            with self.subTest(name):
                seen = self.play(rules(rule, 'hl.monitor({ output = "eDP-1", mode = "1920x1200@60", position = "0x0", scale = 1.5 })'),
                                 'plug("eDP-1", "Acme Panel")', 'plug("DP-1", "Acme Wide S1")', 'look("before")',
                                 'displaySizes.try("DP-1", 150)', 'look("trial")', 'pass(15)', 'look("after")')
                self.assertEqual(seen['trial']['DP-1'], {**before, 'scale': '1.25'})
                self.assertEqual(seen['trial']['eDP-1'], seen['before']['eDP-1'])
                self.assertEqual(seen['after'], {**seen['before'], 'DP-1': {**before, 'scale': seen['before']['DP-1']['scale']}})

    def test_a_trial_goes_back_by_itself_and_leaves_nothing(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'say("asked", displaySizes.try("DP-1", 240))', 'pass(14)', 'look("before the end")',
                         'pass(1)', 'look("at the end")', 'say("then", displaySizes.keep())')
        self.assertEqual(seen['asked']['trial']['name'], 'DP-1')
        self.assertIn(seen['asked']['trial']['left'], (14, 15))
        self.assertEqual(seen['before the end']['DP-1']['scale'], '2.0')
        self.assertEqual(seen['at the end']['DP-1'], OWN)
        self.assertIsNone(seen['then']['trial'])
        self.assertIsNone(seen['then']['screens'][0]['chosen'])  # Too late to keep it
        self.assertFalse(self.file.exists())

    def test_a_trial_goes_back_to_the_size_kept_before(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'keep("DP-1", 150)', 'displaySizes.try("DP-1", 240)', 'displaySizes.try("DP-1", 300)',
                         'look("trial")', 'displaySizes.undo()', 'look("undone")')
        self.assertEqual(seen['trial']['DP-1']['scale'], '2.5')
        self.assertEqual(seen['undone']['DP-1']['scale'], '1.25')

    def test_the_first_trials_clock_doesnt_end_the_next_or_what_was_kept(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 150)', 'pass(14)', 'displaySizes.undo()',
                         'displaySizes.try("DP-1", 240)', 'pass(2)', 'look("second")', 'displaySizes.keep()', 'pass(60)', 'look("kept")')
        self.assertEqual([seen[moment]['DP-1']['scale'] for moment in ('second', 'kept')], ['2.0', '2.0'])

    def test_a_size_is_kept_only_once_the_screen_has_it(self):
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'displaySizes.try("DP-1", 240)', 'say("too soon", displaySizes.keep())', 'pass(1)',
                         'say("sure", displaySizes.list())', 'hold("DP-1", 1)', 'pass(1)', 'say("held", displaySizes.keep())',
                         'displaySizes.try("DP-1", 240)', 'pass(1)', 'say("waiting", displaySizes.list())', 'pass(1)', 'say("refused", displaySizes.list())')
        self.assertFalse(seen['too soon']['trial']['sure'])
        self.assertTrue(seen['sure']['trial']['sure'])
        self.assertEqual(seen['waiting']['trial']['sure'], False)
        for moment in ('held', 'refused'):  # Another program took it back after, or never let it be
            self.assertEqual([seen[moment]['problem'], seen[moment]['trial'], seen[moment]['screens'][0]['chosen']], ['refused', None, None])
        self.assertEqual(self.kept(), [])

    def test_a_size_that_puts_the_screen_over_another_goes_back(self):
        both = ['hl.monitor({ output = "DP-1", position = "0x0", scale = 1.6 })', 'hl.monitor({ output = "DP-2", position = "1600x0", scale = 1 })']
        seen = self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'plug("DP-2", "Projector")', 'say("start", displaySizes.list())',
                         'displaySizes.try("DP-1", "auto")', 'say("too soon", displaySizes.keep())', 'pass(2)', 'say("said", displaySizes.list())', 'look("then")')
        self.assertEqual([seen['start']['screens'][0][key] for key in ('offered', 'cramped')], [[192, 240, 300], True])
        self.assertIsNotNone(seen['too soon']['trial'])
        self.assertEqual([seen['said']['problem'], seen['said']['trial'], seen['then']['DP-1']['scale']], ['overlap', None, '1.6'])
        self.assertEqual(self.kept(), [])

    def test_a_kept_size_is_there_from_the_start_of_the_next_session(self):
        yours = f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})'
        self.play(rules(yours), 'plug("DP-1", "Acme Wide S1", { serial = "S1" })', 'keep("DP-1", 192)')
        self.assertEqual([path.name for path in self.folder.iterdir()], ['display-sizes'])  # The one file written
        self.assertEqual(self.kept(), ['192\tDP-1\tAcme Wide S1'])
        seen = self.play(rules(yours), 'plug("eDP-1", "Acme Panel")', 'plug("DP-1", "Acme Wide S1", { serial = "S1" })', 'say("said", displaySizes.list())')
        self.assertEqual(seen['DP-1 as it comes']['DP-1'], {**FULL, 'scale': '1.6'})  # No first moment at another size
        self.assertEqual({key: seen['said']['screens'][1][key] for key in ('chosen', 'own', 'model')}, {'chosen': 192, 'own': 120, 'model': 'Acme Wide'})

    def test_when_the_screen_leaves_its_connector_has_the_users_rules_again(self):
        """In their order: one by description still wins over the connector's."""
        theirs = ['hl.monitor({ output = "DP-1", transform = 1, scale = 1 })', 'hl.monitor({ output = "desc:Projector", mode = "1920x1080@60", scale = 1 })']
        projector = {**PLAIN, 'mode': '1920x1080@60', 'scale': '1'}
        self.play(rules(*theirs), 'plug("DP-1", "Acme Wide")', 'keep("DP-1", 240)')
        for name, before in (('after it', ['plug("DP-1", "Acme Wide")', 'unplug("DP-1")']), ('at the start', [])):
            with self.subTest(name):
                seen = self.play(rules(*theirs), *before, 'plug("DP-1", "Projector")', 'look("projector")', 'unplug("DP-1")', 'plug("DP-1", "Other")',
                                 'unplug("DP-1")', 'plug("DP-1", "Acme Wide")', 'look("back")')
                self.assertEqual(seen['projector']['DP-1'], projector)
                self.assertEqual(seen['DP-1 as it comes']['DP-1'], {**PLAIN, 'transform': '1', 'scale': '1'})
                self.assertEqual(seen['back']['DP-1'], {**PLAIN, 'transform': '1', 'scale': '2.0'})

    def test_a_screen_that_moves_to_another_connector_has_that_ones_rule_with_its_size(self):
        both = ['hl.monitor({ output = "DP-1", mode = "2560x1600@165", position = "0x0", transform = 1, scale = 1 })',
                'hl.monitor({ output = "DP-2", position = "1600x0", scale = 1 })']
        self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'keep("DP-1", 240)')
        seen = self.play(rules(*both), 'plug("DP-2", "Acme Wide")', 'look("there")', rules(*both), 'look("reloaded")', 'keep("DP-2", 120)', 'look("its own")')
        for moment, scale in (('there', '2.0'), ('reloaded', '2.0'), ('its own', '1.0')):  # The rule's own is kept, or the other's would come
            self.assertEqual(seen[moment]['DP-2'], {**PLAIN, 'position': '1600x0', 'scale': scale})

    def test_a_screen_that_its_rule_has_off_stays_so_and_comes_on_wherever_it_is_on(self):
        """Hyprland says nothing of one that comes off, so a rule from here with it off could not be put right."""
        self.play(rules(), 'plug("DP-1", "Acme Wide")', 'keep("DP-1", 240)')
        off = 'hl.monitor({ output = "DP-1", disabled = true })'
        seen = self.play(rules(off), 'plug("DP-2", "Acme Wide")', 'look("on another")', 'unplug("DP-2")', 'plug("DP-1", "Acme Wide")', 'look("there")',
                         'say("said", displaySizes.list())', 'hl.monitor({ output = "DP-1", disabled = false })', 'look("on")')
        self.assertEqual(seen['DP-2 as it comes']['DP-2'], OWN)
        self.assertEqual(seen['on another']['DP-2'], {**PLAIN, 'scale': '2.0'})
        self.assertEqual(seen['there']['DP-1'], {**OWN, 'disabled': 'true'})
        self.assertEqual(seen['said']['screens'], [])  # One that's off has no row
        self.assertEqual(seen['on']['DP-1'], {**PLAIN, 'scale': '2.0'})

    def test_equal_screens_have_a_size_each_and_their_own_rules(self):
        both = [f'hl.monitor({{ output = "DP-1", {FULL_LUA} }})', 'hl.monitor({ output = "DP-2", mode = "1920x1080@60", position = "0x0", scale = 1 })']
        second = {**PLAIN, 'mode': '1920x1080@60', 'position': '0x0'}
        for other in ('Acme Wide', 'Acme Wide S2', ''):  # The same, one that starts like it, and one with nothing to go by
            with self.subTest(other):
                self.file.unlink(missing_ok=True)
                seen = self.play(rules(*both), 'plug("DP-1", "Acme Wide")', 'keep("DP-1", 150)', f'plug("DP-2", "{other}")', 'look("second comes")',
                                 'unplug("DP-2")', 'keep("DP-1", 240)', f'plug("DP-2", "{other}")', 'look("second is back")', 'keep("DP-2", 150)', 'look("both")')
                self.assertEqual(seen['second comes'], {'DP-1': {**FULL, 'scale': '1.25'}, 'DP-2': {**second, 'scale': '1'}})
                self.assertEqual(seen['second is back'], {'DP-1': {**FULL, 'scale': '2.0'}, 'DP-2': {**second, 'scale': '1'}})
                self.assertEqual(seen['both'], {'DP-1': {**FULL, 'scale': '2.0'}, 'DP-2': {**second, 'scale': '1.25'}})

    def test_changing_one_of_two_equal_screens_alone_keeps_the_others_size(self):
        self.play(rules(), 'plug("DP-1", "Acme Wide")', 'keep("DP-1", 150)', 'plug("DP-2", "Acme Wide")', 'keep("DP-2", 192)', 'unplug("DP-1")', 'keep("DP-2", 240)')
        self.assertEqual(self.kept(), ['150\tDP-1\tAcme Wide', '240\tDP-2\tAcme Wide'])
        seen = self.play(rules(), 'plug("DP-2", "Acme Wide")', 'look("one")', 'plug("DP-1", "Acme Wide")', 'look("both")', 'plug("DP-3", "Acme Wide")', 'look("a third")')
        self.assertEqual(seen['one']['DP-2']['scale'], '2.0')
        self.assertEqual([screen['scale'] for screen in seen['a third'].values()], ['2.0', '1.25', 'auto'])

    def test_a_trial_ends_when_its_screen_leaves_and_not_with_another(self):
        for next_one, where in (('Projector', 'DP-3'), ('Acme Wide', 'DP-4')):
            with self.subTest(next_one):
                seen = self.play(rules(), 'plug("DP-3", "Acme Wide")', 'plug("DP-5", "Panel")', 'displaySizes.try("DP-3", 240)', 'pass(1)', 'unplug("DP-5")',
                                 'say("another", displaySizes.list())', 'unplug("DP-3")', f'plug("{where}", "{next_one}")',
                                 'say("said", displaySizes.keep())', 'look("then")')
                self.assertEqual(seen['another']['trial']['name'], 'DP-3')
                self.assertIsNone(seen['said']['trial'])
                self.assertEqual(seen['then'][where], OWN)
                self.assertEqual(self.kept(), [])

    def test_a_screen_with_a_profile_or_modeline_that_would_stay_isnt_touched(self):
        line = 'modeline 148.50 1920 2008 2052 2200 1080 1084 1089 1125 +hsync'
        plain = 'hl.monitor({{ output = "{}", mode = "2560x1600@60", scale = 1 }})'
        self.file.write_text('240\tDP-1\tAcme Wide\n')
        for name, lines, locked in (
                ('icc in the connector\'s, which lost', ['hl.monitor({ output = "DP-1", icc = "/a.icc" })', plain.format('desc:Acme Wide')], True),
                ('modeline in it', [f'hl.monitor({{ output = "DP-1", mode = "{line}" }})', plain.format('desc:Acme Wide')], True),
                ('icc in the description\'s alone', ['hl.monitor({ output = "desc:Acme Wide", icc = "/a.icc" })'], True),
                ('icc in the one there is', ['hl.monitor({ output = "DP-1", icc = "/a.icc" })'], False)):
            with self.subTest(name):
                seen = self.play(rules(*lines), 'plug("DP-1", "Acme Wide")', 'say("said", displaySizes.try("DP-1", 150))', 'look("tried")', 'displaySizes.undo()',
                                 'look("undone")')
                self.assertEqual([seen['said']['screens'][0]['locked'], seen['said']['trial'] is None], [locked, locked])
                self.assertEqual([seen[moment]['DP-1'].get('scale') for moment in ('tried', 'undone')],
                                 [seen['DP-1 as it comes']['DP-1']['scale']] * 2 if locked else ['1.25', '2.0'])
                self.assertEqual({key: value for key, value in seen['undone']['DP-1'].items() if key != 'scale'},
                                 {key: value for key, value in seen['DP-1 as it comes']['DP-1'].items() if key != 'scale'})

    def test_automatic_wins_over_a_scale_in_a_rule_and_the_rules_own_is_nothing_to_keep(self):
        yours = 'hl.monitor({ output = "DP-1", scale = 1.6 })'
        seen = self.play(rules(yours), 'plug("DP-1", "Acme Wide")', 'keep("DP-1", "auto")', 'look("automatic")', rules(yours), 'look("reloaded")',
                         'say("own", keep("DP-1", 192))')
        self.assertEqual([seen[moment]['DP-1']['scale'] for moment in ('automatic', 'reloaded')], ['auto', 'auto'])
        self.assertEqual([seen['own']['screens'][0][key] for key in ('chosen', 'own')], [None, 192])
        self.assertEqual(self.kept(), [])

    def test_a_size_that_cant_be_saved_goes_back(self):
        shutil.rmtree(self.folder)
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'say("said", keep("DP-1", 240))', 'look("then")')
        self.assertEqual([seen['said']['problem'], seen['said']['trial'], seen['then']['DP-1']], ['unsaved', None, OWN])

    def test_a_damaged_file_gives_no_size_the_page_wouldnt(self):
        for line in ('nonsense', '1200\tDP-1\tAcme Wide', '12\tDP-1\tAcme Wide', '130\tDP-1\tAcme Wide', '1.25\tDP-1\tAcme Wide', '0x96\tDP-1\tAcme Wide',
                     '150\t\tAcme Wide', '150\tDP-1\t', '150\tDP-1', '150\tDP-1\tone\tAcme Wide', 'automatic\tDP-1\tAcme Wide', '\t\t\t', 'os.exit()'):
            with self.subTest(line):
                self.file.write_text(line + '\n')
                seen = self.play(rules(), 'plug("DP-1", "Acme Wide")', 'look("then")')
                self.assertEqual(seen['then']['DP-1'], OWN)
                if line not in ('130\tDP-1\tAcme Wide', '150\tDP-1\t'):  # A size, and a screen, that there could be: known once it's there
                    self.assertEqual(seen['DP-1 as it comes']['DP-1'], OWN)

    def test_a_size_that_doesnt_fit_the_mode_the_screen_has_waits_for_one_it_does(self):
        self.file.write_text('360\tDP-1\tAcme Wide\n')  # 853 by 533 points in the first, and 1280 by 720 in the other
        seen = self.play(rules(), 'plug("DP-1", "Acme Wide", { widest = 1920, highest = 1080 })', 'look("small")',
                         rules('hl.monitor({ output = "DP-1", mode = "3840x2160@60" })'), 'look("large")')
        self.assertEqual([seen[moment]['DP-1']['scale'] for moment in ('small', 'large')], ['auto', '3.0'])

    def test_a_screen_that_has_gone_a_size_that_isnt_offered_or_an_odd_name_is_no_error(self):
        seen = self.play(rules(), r'plug("DP-1", "Acme \"Wide\" \\ 27")', 'say("gone", displaySizes.try("DP-9", 240))', 'say("odd", displaySizes.try("DP-1", 1200))')
        self.assertEqual([seen['gone']['trial'], seen['odd']['trial']], [None, None])
        self.assertEqual(seen['gone']['screens'][0]['model'], 'Acme "Wide" \\ 27')


if __name__ == '__main__':
    unittest.main()
