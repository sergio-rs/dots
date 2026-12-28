"""The size Settings keeps for the laptop's own screen (hypr/custom/displaySize.lua), in plain Lua against a stand-in for
Hyprland's `hl` that adds up and picks monitor rules as Hyprland 0.57 does (hlMonitor, CMonitorRuleManager::get): a rule
starts from the one with its `output`, the last that names a screen wins, and "" is for the rest. That only its scale is
another, that no rule for any other screen is written, that a trial goes back, and what is kept over a restart. With a
real Hyprland: test_display_size_nested_hyprland.py.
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
local screens, given, handlers, timers, held, now = {}, {}, {}, {}, {}, 0
local written = {} -- The outputs of the rules that the user's files didn't write
hl = {}
function hl.get_monitors() return screens end
function hl.get_active_window() end
function hl.on(event, handler) handlers[event] = handler end
function hl.timer(action, options)
    assert(options.type == "oneshot")
    table.insert(timers, { action = action, at = now + options.timeout / 1000 })
end
local function monitor(spec)
    local rule = { mode = "preferred", position = "auto", scale = "auto", transform = 0, rate = 60 }
    for i, other in ipairs(given) do
        if other.output == spec.output then rule = table.remove(given, i) break end
    end
    for field, value in pairs(spec) do rule[field] = value end
    local size, rate = tostring(spec.mode):match("^(%d+x%d+)@?([%d.]*)$")
    if size then rule.mode, rule.rate = size, tonumber(rate) or rule.rate end
    table.insert(given, rule)
    table.insert(written, spec.output)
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
        local width, height = rule.mode:match("^(%d+)x(%d+)")
        screen.width, screen.height = math.tointeger(width) or screen.widest, math.tointeger(height) or screen.highest
        screen.refresh_rate = width and rule.rate or 165
        screen.scale = held[screen.name] or tonumber(rule.scale) or screen.automatic
        local x, y = rule.position:match("^(%-?%d+)x(%-?%d+)$")
        screen.x, screen.y, screen.transform = math.tointeger(x) or right, math.tointeger(y) or 0, rule.transform
        right = screen.x + screen.width // screen.scale
    end
    handlers["monitor.layout_changed"]()
end

-- What a test does. HOME's file is read again, as when the session starts or the config reloads
function start(rules)
    given, handlers, timers, hl.monitor = {}, {}, {}, monitor
    package.loaded["custom.displaySize"] = nil
    require("custom.displaySize")
    rules()
    written = {}
    displaySize.apply()
    draw()
end
function run(lua) -- As `hyprctl eval` does
    lua()
    table.remove(written, 1)
    draw()
end
function hold(name, scale) held[name] = scale end -- By another program
function plug(name, description, more)
    local screen = { name = name, description = description or "", is_mirror = false, widest = 2560, highest = 1600, enabled = false, scale = 1, automatic = 1 }
    for field, value in pairs(more or {}) do screen[field] = value end
    table.insert(screens, screen)
    draw()
    draw()
end
function unplug(name)
    for i, screen in ipairs(screens) do
        if screen.name == name then table.remove(screens, i) end
    end
    draw()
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
function keep(size)
    displaySize.try(size)
    pass(1)
    local said = displaySize.keep()
    draw()
    return said
end
-- Each screen's rule, as Hyprland would apply it: a field that says the default is as none
function look(title)
    local each = {}
    for _, screen in ipairs(screens) do
        local fields = {}
        for field, value in pairs(rule_of(screen)) do
            if field ~= "output" and value ~= false then table.insert(fields, ('"%s": "%s"'):format(field, tostring(value):gsub("%.0+$", ""))) end
        end
        table.insert(each, ('"%s": {%s}'):format(screen.name, table.concat(fields, ", ")))
    end
    print(('["%s", {%s}]'):format(title, table.concat(each, ", ")))
end
function say(title, answer) print(('["%s", %s]'):format(title, answer)) end
function wrote(title) print(('["%s", ["%s"]]'):format(title, table.concat(written, '", "'))) end
'''
PLAIN = {'mode': 'preferred', 'position': 'auto', 'transform': '0', 'rate': '60'}
OWN = {**PLAIN, 'scale': 'auto'}
FULL = {'mode': '2560x1600', 'rate': '165', 'position': '1920x0', 'transform': '2', 'vrr': '1', 'cm': 'hdr', 'bitdepth': '10', 'icc': '/a.icc'}
FULL_LUA = 'mode = "2560x1600@165", position = "1920x0", transform = 2, vrr = 1, cm = "hdr", bitdepth = 10, icc = "/a.icc", scale = 1'
MODELINE = 'mode = "modeline 148.50 1920 2008 2052 2200 1080 1084 1089 1125 +hsync"'
LAPTOP = 'plug("eDP-1", "Acme Panel S1")'


def rule(output, fields=''):
    return f'hl.monitor({{ output = "{output}", {fields} }})'


def rules(*lines):
    return f'start(function() {rule("", "mode = [[preferred]], position = [[auto]], scale = [[auto]]")} {" ".join(lines)} end)'


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class DisplaySizeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='display-size-')
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.folder = self.home / '.config/hypr/hyprland/shellOverrides'
        self.folder.mkdir(parents=True)
        self.file = self.folder / 'display-size'

    def play(self, *steps):
        """What `look`, `say` and `wrote` said, by name, after STEPS (Lua). Each call is a session of its own."""
        script = self.home / 'script.lua'
        script.write_text(STAND_IN + '\n'.join(steps))
        said = subprocess.run(['lua', str(script)], capture_output=True, text=True, env={'HOME': str(self.home), 'PATH': '/usr/bin:/bin'})
        self.assertEqual(said.returncode, 0, said.stderr)
        return dict(json.loads(line) for line in said.stdout.splitlines())

    def keep(self, line):
        self.file.write_text(f'# A line of words\n{line}\n')

    def kept(self):
        return self.file.read_text().splitlines()[1:] if self.file.exists() else []

    def test_only_the_scale_changes_wherever_its_rule_is(self):
        for name, line, before in (
                ('by connector', rule('eDP-1', FULL_LUA), {**FULL, 'scale': '1'}),
                ('by description', rule('desc:Acme Panel', FULL_LUA), {**FULL, 'scale': '1'}),
                ('by both, the connector last', rule('desc:Acme', 'mode = "800x600@60", cm = "wide"') + rule('eDP-1', FULL_LUA), {**FULL, 'scale': '1'}),
                ('a modeline by connector', rule('eDP-1', MODELINE), {**OWN, 'mode': MODELINE.split('"')[1]}),
                ('by none', '', OWN)):
            with self.subTest(name):
                seen = self.play(rules(line), LAPTOP, 'look("before")', 'displaySize.try(150)', 'look("trial")', 'pass(15)', 'look("after")')
                self.assertEqual(seen['before'], {'eDP-1': before})
                self.assertEqual(seen['trial'], {'eDP-1': {**before, 'scale': '1.25'}})
                self.assertEqual(seen['after'], seen['before'])

    def test_no_other_screens_rule_is_ever_written(self):
        """A screen its rule has off never comes on, and one whose rate comes from a rule before keeps it."""
        self.keep('150\teDP-1')  # As an odd file would
        others = [rule('DP-1', 'disabled = true'), rule('DP-2', 'mode = "1920x1080@75"'), rule('DP-2', 'mode = "preferred"'), rule('DP-2', 'mode = "1920x1080"')]
        seen = self.play(rules(*others), LAPTOP, 'plug("DP-2", "Projector")', 'keep(192)', 'plug("DP-1", "Acme Panel S1")', 'displaySize.try(240)', 'pass(1)',
                         'unplug("DP-1")', 'plug("DP-1", "Other")', 'pass(20)', 'displaySize.set()', 'look("then")', 'wrote("wrote")')
        self.assertEqual(set(seen['wrote']), {'eDP-1'})
        self.assertEqual(seen['then']['DP-1'], {**OWN, 'disabled': 'true'})
        self.assertEqual(seen['then']['DP-2'], {**OWN, 'mode': '1920x1080', 'rate': '75'})

    def test_nothing_is_written_while_nothing_is_chosen(self):
        seen = self.play(rules(), LAPTOP, 'plug("DP-1", "Projector")', 'say("said", displaySize.list())', 'unplug("DP-1")', 'wrote("wrote")')
        self.assertEqual(seen['wrote'], [''])
        self.assertEqual(seen['said'], {'screen': {'name': 'eDP-1', 'width': 2560, 'height': 1600, 'size': 120, 'own': 120, 'chosen': None, 'kept': None,
                                                   'offered': [120, 150, 192, 240, 300], 'cramped': False, 'fixed': False}, 'trial': None, 'problem': None})

    def test_a_rate_left_out_is_the_rules_last_one(self):
        lines = [rule('', 'mode = "2560x1600@120"'), rule('', 'mode = "preferred"'), rule('', 'mode = "2560x1600"')]
        seen = self.play(rules(*lines), LAPTOP, 'look("before")', 'keep(150)', 'look("kept")', 'displaySize.set()', 'look("after")')
        self.assertEqual([seen[moment]['eDP-1']['rate'] for moment in ('before', 'kept', 'after')], ['120'] * 3)

    def test_a_rate_taken_out_of_the_config_goes_at_the_reload(self):
        seen = self.play(rules(rule('', 'mode = "2560x1600@120"')), LAPTOP, 'keep(150)', 'look("kept")',
                         rules(rule('', 'mode = "2560x1600"')), 'look("reloaded")')
        self.assertEqual([seen[moment]['eDP-1']['rate'] for moment in ('kept', 'reloaded')], ['120', '60'])

    def test_a_kept_size_that_would_put_it_over_another_waits_until_that_one_leaves(self):
        lines = [rule('eDP-1', 'mode = "1920x1080@60", position = "0x0", scale = 1.5'), rule('DP-1', 'position = "1280x0", scale = 1')]
        seen = self.play(rules(*lines), LAPTOP, 'keep(120)', 'look("alone")', 'plug("DP-1", "Projector")', 'look("docked")', 'say("said", displaySize.list())',
                         rules(*lines), 'look("reloaded")', 'unplug("DP-1")', 'look("alone again")')
        self.assertEqual([seen[moment]['eDP-1']['scale'] for moment in ('alone', 'docked', 'reloaded', 'alone again')], ['1', '1.5', '1.5', '1'])
        self.assertEqual({key: seen['said']['screen'][key] for key in ('chosen', 'kept', 'offered', 'cramped')},
                         {'chosen': None, 'kept': 120, 'offered': [192], 'cramped': True})
        self.assertEqual(self.kept(), ['eDP-1\t120'])

    def test_a_screen_with_no_place_of_its_own_is_in_nobodys_way(self):
        """Hyprland puts it beside the rest."""
        for lines in ([rule('eDP-1', 'position = "0x0", scale = 2')], [rule('DP-1', 'position = "1280x0"')]):
            seen = self.play(rules(*lines), LAPTOP, 'plug("DP-1", "Projector")', 'keep(120)', 'look("then")')
            self.assertEqual(seen['then']['eDP-1']['scale'], '1')

    def test_a_trial_ends_when_a_screen_comes_that_it_would_lie_over(self):
        lines = [rule('eDP-1', 'position = "0x0", scale = 2'), rule('DP-1', 'position = "1280x0"')]
        seen = self.play(rules(*lines), LAPTOP, 'displaySize.try(150)', 'pass(1)', 'plug("DP-1", "Projector")', 'say("said", displaySize.keep())', 'look("then")')
        self.assertEqual([seen['said']['trial'], seen['said']['problem'], seen['then']['eDP-1']['scale']], [None, 'overlap', '2'])
        self.assertEqual(self.kept(), [])

    def test_a_trial_goes_back_by_itself(self):
        seen = self.play(rules(), LAPTOP, 'keep(150)', 'say("asked", displaySize.try(240))', 'pass(14)', 'look("before the end")', 'pass(1)',
                         'look("at the end")', 'say("too late", displaySize.keep())')
        self.assertIn(seen['asked']['trial']['left'], (14, 15))
        self.assertEqual([seen[moment]['eDP-1']['scale'] for moment in ('before the end', 'at the end')], ['2', '1.25'])
        self.assertEqual([seen['too late']['trial'], seen['too late']['screen']['chosen'], self.kept()], [None, 150, ['eDP-1\t150']])

    def test_the_first_trials_clock_doesnt_end_the_next_or_what_was_kept(self):
        seen = self.play(rules(), LAPTOP, 'displaySize.try(150)', 'pass(14)', 'displaySize.undo()', 'displaySize.try(240)', 'pass(2)', 'look("second")',
                         'displaySize.keep()', 'pass(60)', 'look("kept")')
        self.assertEqual([seen[moment]['eDP-1']['scale'] for moment in ('second', 'kept')], ['2', '2'])

    def test_a_size_is_kept_only_while_the_screen_has_it(self):
        seen = self.play(rules(), LAPTOP, 'hold("eDP-1", 1.25)', 'say("asked", displaySize.try(240))', 'pass(1)', 'say("held", displaySize.keep())', 'pass(1)',
                         'say("refused", displaySize.list())', 'look("then")')
        self.assertEqual([seen[moment]['trial']['sure'] for moment in ('asked', 'held')], [False, False])
        self.assertEqual([seen['refused']['problem'], seen['refused']['trial'], seen['then']['eDP-1']['scale']], ['refused', None, 'auto'])
        self.assertEqual(self.kept(), [])

    def test_a_kept_size_is_there_after_a_restart_and_as_configured_removes_it(self):
        """Also where the configured one is none of those offered."""
        mine = rule('eDP-1', 'mode = "3840x2160@60", scale = 1.5')
        self.play(rules(mine), LAPTOP, 'keep(240)')
        self.assertEqual([path.name for path in self.folder.iterdir()], ['display-size'])  # The one file written
        self.assertEqual(self.kept(), ['eDP-1\t240'])
        seen = self.play(rules(mine), LAPTOP, 'say("said", displaySize.list())', 'look("restarted")', 'say("reset", displaySize.set())', 'look("reset look")')
        self.assertEqual([seen['said']['screen'][key] for key in ('own', 'chosen', 'offered')], [180, 240, [120, 150, 192, 240, 300, 384]])
        self.assertEqual([seen[moment]['eDP-1']['scale'] for moment in ('restarted', 'reset look')], ['2', '1.5'])
        self.assertEqual([seen['reset']['screen']['chosen'], self.kept()], [None, []])

    def test_a_screen_that_only_the_config_can_change_isnt_touched(self):
        self.keep('eDP-1\t240')
        for name, lines in (('off', [rule('eDP-1', 'disabled = true')]), ('a mirror', [rule('eDP-1', 'mirror = "DP-1"')]),
                            ('its connector\'s rule lost', [rule('eDP-1', 'icc = "/a.icc"'), rule('desc:Acme Panel', 'scale = 1')]),
                            ('a modeline by another name', [rule('desc:Acme Panel', MODELINE)])):
            with self.subTest(name):
                seen = self.play(rules(*lines), LAPTOP, 'say("said", displaySize.try(150))', 'pass(3)', 'wrote("wrote")')
                self.assertEqual([seen['said']['screen']['fixed'], seen['said']['trial'], seen['wrote']], [True, None, ['']])

    def test_the_screen_off_and_on_again_has_its_size_and_a_trial_of_it_ends(self):
        """As closing the lid may do."""
        seen = self.play(rules(), LAPTOP, 'keep(150)', 'displaySize.try(240)', 'run(function() hl.monitor({ output = "eDP-1", disabled = true }) end)',
                         'say("off", displaySize.list())', 'run(function() hl.monitor({ output = "eDP-1", disabled = false }) end)', 'look("on")')
        self.assertIsNone(seen['off']['trial'])
        self.assertEqual(seen['on']['eDP-1'], {**PLAIN, 'scale': '1.25'})

    def test_a_size_that_cant_be_saved_goes_back(self):
        shutil.rmtree(self.folder)
        seen = self.play(rules(), LAPTOP, 'say("said", keep(240))', 'look("then")')
        self.assertEqual([seen['said']['problem'], seen['said']['trial'], seen['then']['eDP-1']], ['unsaved', None, OWN])

    def test_a_damaged_file_gives_no_size_the_page_wouldnt(self):
        for line in ('', 'nonsense', 'eDP-1\t1200', 'eDP-1\t12', 'eDP-1\t130', 'eDP-1\t999', 'eDP-1\t1.25', 'eDP-1\tauto', 'DP-1\t150', '\t150', 'eDP-1\t150\textra'):
            with self.subTest(line):
                self.keep(line)
                seen = self.play(rules(), LAPTOP, 'plug("DP-1", "Projector")', 'look("then")', 'say("said", displaySize.list())', 'wrote("wrote")')
                self.assertEqual([seen['then'], seen['wrote']], [{'eDP-1': OWN, 'DP-1': OWN}, ['']])

    def test_with_no_built_in_screen_there_is_nothing_to_choose(self):
        self.keep('eDP-1\t150')
        for name in ('DP-1', 'HDMI-A-1', 'DVI-I-1', 'eDPlus-1'):
            seen = self.play(rules(), f'plug("{name}", "Projector")', 'say("said", displaySize.try(150))', 'pass(3)', 'wrote("wrote")')
            self.assertEqual([seen['said'], seen['wrote']], [{'screen': None, 'trial': None, 'problem': None}, ['']])


if __name__ == '__main__':
    unittest.main()
