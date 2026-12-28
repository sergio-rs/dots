"""Workspaces per screen (hypr/custom/workspaces.lua), in plain Lua against a stand-in for Hyprland's `hl` that keeps
screens and workspaces and moves an unplugged screen's to another, as Hyprland does. Which screen gets which numbers,
that an unplugged screen's windows are all within the keys' reach and go back to their numbers, that the user's own
rules win, and that running it again changes nothing. With a real Hyprland: test_workspaces_nested_hyprland.py.
Run with: python3 tests/run.py workspaces_per_screen
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HYPR = Path(__file__).resolve().parents[1] / 'dots/.config/hypr'
STAND_IN = f'package.path = "{HYPR}/?.lua;{HYPR}/?/init.lua;" .. package.path\n' + r'''
local screens, spaces, handlers, rules, changes = {}, {}, {}, {}, 0
hl = { dsp = { workspace = {} } }
function hl.get_monitors() return screens end
function hl.get_workspaces()
    local copies = {}
    for i, space in ipairs(spaces) do
        copies[i] = setmetatable({}, { __index = space })
    end
    return copies
end
function hl.on(event, handler)
    handlers[event] = handlers[event] or {}
    table.insert(handlers[event], handler)
end
function hl.workspace_rule(spec) rules[spec.workspace] = spec.monitor end
function hl.dispatch(action) action() end
local function find(id)
    for _, space in ipairs(spaces) do
        if space.id == id then return space end
    end
end
function hl.dsp.workspace.change_id(change)
    return function()
        assert(not find(change.id), "ID is taken: " .. change.id)
        if left == 0 then left = nil error("execution timed out") end
        if left then left = left - 1 end
        find(tonumber(change.workspace)).id = change.id
        changes = changes + 1
    end
end
local timers = {}
function hl.timer(action, options)
    assert(options.type == "oneshot" and options.timeout > 0)
    table.insert(timers, action)
end
local function tell(event, ...)
    for _, handler in ipairs(handlers[event] or {}) do pcall(handler, ...) end
end
local function screen(name)
    for i, candidate in ipairs(screens) do
        if candidate.name == name then return candidate, i end
    end
end

-- What a test does
function open(id, on, windows)
    local space = { id = id, monitor = screen(on), windows = windows or 1, special = false, opened = id }
    table.insert(spaces, space)
    tell("workspace.created", space)
end
function close(id)
    for i, space in ipairs(spaces) do
        if space.id == id then table.remove(spaces, i) end
    end
end
function plug(name, description, quiet)
    local new = { id = #screens + 10, name = name, description = description or name, enabled = true, is_mirror = false }
    table.insert(screens, new)
    if quiet then return end
    tell("monitor.added", new)
    for _, space in ipairs(spaces) do -- Then each to the screen its rule names
        space.monitor = screen(rules[tostring(space.id)]) or space.monitor
    end
end
function unplug(name)
    local gone, i = screen(name)
    table.remove(screens, i)
    for _, space in ipairs(spaces) do
        if space.monitor == gone then space.monitor = screens[1] end
    end
    tell("monitor.removed", gone)
end
function start() tell("hyprland.start") end
-- The files read again, as Hyprland does when they change: the Lua state and the rules are new
function reload()
    handlers, rules, timers, left = {}, {}, {}, nil
    hl.workspace_rule = function(spec) rules[spec.workspace] = spec.monitor end
    package.loaded["custom.workspaces"] = nil
    require("custom.workspaces")
    if own then own() end
    tell("config.reloaded")
end
-- Each screen's workspaces with windows, by id; `opened`, the ids they were opened with, in the order they have now
function look(title, opened)
    local parts = {}
    for _, each in ipairs(screens) do
        local ids = {}
        for _, space in ipairs(spaces) do
            if space.monitor == each and space.windows > 0 then table.insert(ids, space) end
        end
        table.sort(ids, function(a, b) return a.id < b.id end)
        for i, space in ipairs(ids) do ids[i] = opened and space.opened or space.id end
        table.insert(parts, ('"%s": [%s]'):format(each.name, table.concat(ids, ", ")))
    end
    print(('["%s", {%s}]'):format(title, table.concat(parts, ", ")))
end
function bound(id) print(('["bound %d", "%s"]'):format(id, rules[tostring(id)] or "")) end
function cut(after) left = after end -- The handler ends in place of its next change but AFTER
function later() -- Its timers
    local due = timers
    timers = {}
    for _, action in ipairs(due) do action() end
end
function changed() print(('["changes", %d]'):format(changes)) changes = 0 end

workspaceGroupSize = 10
reload() -- As Hyprland starts: no screen yet
'''
LAPTOP, SCREEN, THIRD = 'plug("eDP-1", "Panel")', 'plug("HDMI-A-1", "Big one")', 'plug("DP-1", "Third")'


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class WorkspacesPerScreenTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='workspaces-')
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        (self.home / 'run/hypr/mine').mkdir(parents=True)

    def play(self, *steps, session='mine'):
        """What `look`, `bound` and `changed` said, by name, after STEPS (Lua)."""
        script = self.home / 'script.lua'
        script.write_text(STAND_IN + '\n'.join(steps))
        said = subprocess.run(['lua', str(script)], capture_output=True, text=True,
                              env={'HOME': str(self.home), 'PATH': '/usr/bin:/bin', **({
                                  'XDG_RUNTIME_DIR': str(self.home / 'run'), 'HYPRLAND_INSTANCE_SIGNATURE': session} if session else {})})
        self.assertEqual(said.returncode, 0, said.stderr)
        return dict(json.loads(line) for line in said.stdout.splitlines())

    def session(self):
        return sorted((self.home / 'run/hypr/mine/workspace-screens').read_text().splitlines())

    # The change from one shared series: what the user has open when the new files arrive
    def test_windows_open_already_stay_on_their_screen_with_their_number(self):
        said = self.play('plug("eDP-1", "Panel", true) plug("HDMI-A-1", "Big one", true)',
                         'open(1, "eDP-1") open(4, "eDP-1") open(2, "HDMI-A-1") open(3, "HDMI-A-1") open(5, "HDMI-A-1")',
                         'reload() look("after") bound(4) bound(10) bound(11) bound(20) bound(21) changed()',
                         'reload() look("again") changed()')
        self.assertEqual(said['after'], {'eDP-1': [1, 4], 'HDMI-A-1': [12, 13, 15]})
        self.assertEqual([said[f'bound {id}'] for id in (4, 10, 11, 20, 21)], ['eDP-1', 'eDP-1', 'HDMI-A-1', 'HDMI-A-1', ''])
        self.assertEqual(said['again'], said['after'])
        self.assertEqual(said['changes'], 0)  # Run again, nothing moves
        self.assertEqual(self.session(), ['on\t1\t10\teDP-1\tPanel', 'on\t11\t20\tHDMI-A-1\tBig one'])

    def test_an_empty_one_a_screen_starts_on_is_its_first(self):
        said = self.play('reload() plug("HDMI-A-1", "Big one") open(1, "HDMI-A-1", 0) plug("eDP-1", "Panel") open(2, "eDP-1", 0)',
                         'start() close(1) open(1, "eDP-1") close(11) open(11, "HDMI-A-1") look("on")')
        self.assertEqual(said['on'], {'HDMI-A-1': [11], 'eDP-1': [1]})  # Each was there to close; the laptop's own first

    def test_an_unplugged_screens_go_after_the_laptops_and_back(self):
        said = self.play(LAPTOP, SCREEN, 'start()',
                         'open(1, "eDP-1") open(3, "eDP-1") open(11, "HDMI-A-1") open(12, "HDMI-A-1") open(15, "HDMI-A-1")',
                         'unplug("HDMI-A-1") look("alone")', 'reload() look("reloaded")', SCREEN, 'look("back")')
        self.assertEqual(said['alone'], {'eDP-1': [1, 3, 4, 5, 6]})
        self.assertEqual(said['reloaded'], said['alone'])
        self.assertEqual(said['back'], {'eDP-1': [1, 3], 'HDMI-A-1': [11, 12, 15]})

    def test_it_is_the_same_screen_on_another_port(self):
        said = self.play(LAPTOP, SCREEN, 'start() open(1, "eDP-1") open(12, "HDMI-A-1") unplug("HDMI-A-1")',
                         'plug("DP-3", "Big one") look("back")')
        self.assertEqual(said['back'], {'eDP-1': [1], 'DP-3': [12]})

    def test_the_screen_left_alone_has_plain_numbers(self):
        said = self.play(LAPTOP, SCREEN, 'start() open(1, "eDP-1") open(2, "eDP-1") open(11, "HDMI-A-1") open(12, "HDMI-A-1")',
                         'unplug("eDP-1") look("alone")', LAPTOP, 'look("back")')
        self.assertEqual(said['alone'], {'HDMI-A-1': [1, 2, 3, 4]})  # Its own first, as they were
        self.assertEqual(said['back'], {'HDMI-A-1': [11, 12], 'eDP-1': [1, 2]})

    # A sleep or a switched-off dock: Hyprland keeps them on a screen of its own meanwhile
    def test_with_every_screen_gone_and_back_in_another_order(self):
        said = self.play(LAPTOP, SCREEN, 'start() open(1, "eDP-1") open(2, "eDP-1") open(11, "HDMI-A-1")',
                         'unplug("HDMI-A-1") plug("FALLBACK", "", true) unplug("eDP-1")',
                         SCREEN, 'unplug("FALLBACK") look("one")', LAPTOP, 'look("both")')
        self.assertEqual(said['one'], {'HDMI-A-1': [1, 2, 3]})
        self.assertEqual(said['both'], {'HDMI-A-1': [11], 'eDP-1': [1, 2]})

    def test_one_opened_anew_is_no_longer_the_other_screens(self):
        said = self.play(LAPTOP, SCREEN, 'start() open(1, "eDP-1") open(11, "HDMI-A-1") unplug("HDMI-A-1")',
                         'close(2) open(2, "eDP-1")', SCREEN, 'look("back")')
        self.assertEqual(said['back'], {'eDP-1': [1, 2], 'HDMI-A-1': []})

    def test_the_order_is_kept_across_restarts(self):
        self.play(SCREEN, 'start()', LAPTOP)
        self.assertEqual((self.home / '.local/state/quickshell/user/workspace-screens').read_text(), 'Big one\nPanel\n')
        (self.home / 'run/hypr/next').mkdir()
        said = self.play(LAPTOP, THIRD, SCREEN, 'start() bound(1) bound(11) bound(21)', session='next')
        self.assertEqual([said['bound 1'], said['bound 11'], said['bound 21']], ['HDMI-A-1', 'eDP-1', 'DP-1'])

    def test_two_screens_alike_are_told_apart(self):
        said = self.play('plug("DP-1", "Same") plug("DP-2", "Same") start() bound(1) bound(11)')
        self.assertEqual([said['bound 1'], said['bound 11']], ['DP-1', 'DP-2'])

    # Hyprland gives a screen's eleventh the first number past every group, whichever screen it is on
    def test_those_past_the_tenth_come_back_in_their_order(self):
        fill = 'start() open(1, "eDP-1") ' + ' '.join(f'open({id}, "HDMI-A-1")' for id in range(11, 21)) + \
            ' open(21, "HDMI-A-1") open(22, "eDP-1") open(23, "HDMI-A-1")'
        before = {'eDP-1': [1, 22], 'HDMI-A-1': [*range(11, 22), 23]}
        for gone, back in (('HDMI-A-1', SCREEN), ('eDP-1', LAPTOP)):
            with self.subTest(gone=gone):
                said = self.play(LAPTOP, SCREEN, fill, f'unplug("{gone}") look("alone") reload()', back,
                                 'reload() look("opened", true) look("ids")')
                self.assertEqual(said['opened'], before)
                self.assertEqual([sorted(ids) for ids in said['alone'].values()], [[*range(1, 15)]])
                self.assertEqual(sorted(sum(said['ids'].values(), [])), [1, *range(11, 24)])

    # Two alike take the same name in the order's file but for their connector's: it's kept while the other is away
    def test_the_one_of_two_alike_left_alone_stays_itself(self):
        one, two = 'plug("DP-1", "Same")', 'plug("DP-2", "Same")'
        fill = 'start() open(1, "DP-1") open(11, "DP-2") open(12, "DP-2")'
        before = {'DP-1': [1], 'DP-2': [11, 12]}
        for gone, back in (('DP-1', one), ('DP-2', two)):
            with self.subTest(gone=gone):
                said = self.play(one, two, fill, f'unplug("{gone}") look("alone") reload()', back, 'look("both")')
                self.assertEqual(sum(map(len, said['alone'].values())), 3)
                self.assertEqual(said['both'], before)
        for first, then in ((one, two), (two, one)):
            with self.subTest(first=first):
                said = self.play(one, two, fill, 'unplug("DP-1") plug("FALLBACK", "", true) unplug("DP-2")', first,
                                 'unplug("FALLBACK")', then, 'look("both")')
                self.assertEqual(said['both'], before)

    # Hyprland ends a handler after 50 ms, wherever it is; what it left half done goes on in the next one
    def test_a_renumbering_cut_short_is_finished(self):
        fill = 'start() open(1, "eDP-1") open(11, "HDMI-A-1") open(12, "HDMI-A-1")'
        for changes in range(4):
            with self.subTest(changes=changes):
                said = self.play(LAPTOP, SCREEN, fill, f'cut({changes}) unplug("HDMI-A-1") later() look("alone")', SCREEN, 'look("both")')
                self.assertEqual(said['alone'], {'eDP-1': [1, 2, 3]})
                self.assertEqual(said['both'], {'eDP-1': [1], 'HDMI-A-1': [11, 12]})
                said = self.play(LAPTOP, SCREEN, fill, f'cut({changes}) unplug("HDMI-A-1") reload() look("alone")')
                self.assertEqual(said['alone'], {'eDP-1': [1, 2, 3]})

    # A folder where each file goes: neither can be read or written
    def test_without_its_files_the_numbers_are_still_shared_out(self):
        known = self.home / '.local/state/quickshell/user/workspace-screens'
        (self.home / 'run/hypr/mine/workspace-screens').mkdir()
        known.mkdir(parents=True)
        fill = 'start() open(1, "eDP-1") open(12, "HDMI-A-1") reload() look("on") unplug("HDMI-A-1") look("alone")'
        for session in ('mine', None):
            with self.subTest(session=session):
                said = self.play(LAPTOP, SCREEN, fill, SCREEN, 'look("both")', session=session)
                self.assertEqual(said['on'], {'eDP-1': [1], 'HDMI-A-1': [12]})
                self.assertEqual(said['alone'], {'eDP-1': [1, 2]})
                self.assertEqual(said['both'], said['on'])

    def test_a_third_screen_going_leaves_the_others_theirs(self):
        said = self.play(LAPTOP, SCREEN, THIRD, 'start() open(1, "eDP-1") open(11, "HDMI-A-1") open(12, "HDMI-A-1") open(22, "DP-1")',
                         'unplug("HDMI-A-1") look("two")', SCREEN, 'look("three")')
        self.assertEqual(said['two'], {'eDP-1': [1, 2, 3], 'DP-1': [12]})
        self.assertEqual(said['three'], {'eDP-1': [1], 'DP-1': [22], 'HDMI-A-1': [11, 12]})

    # More than ten on one: none is dropped, and none takes another screen's number
    def test_more_than_a_group_holds(self):
        fill = ' '.join(f'open({id}, "eDP-1")' for id in range(1, 11))
        said = self.play(LAPTOP, SCREEN, THIRD, 'start()', fill, 'open(11, "HDMI-A-1") open(21, "DP-1") unplug("HDMI-A-1") look("two")',
                         'reload() look("again")', SCREEN, 'look("three")')
        self.assertEqual(said['two'], {'eDP-1': [*range(1, 11), 31], 'DP-1': [11]})
        self.assertEqual(said['three'], {'eDP-1': [*range(1, 11)], 'DP-1': [21], 'HDMI-A-1': [11]})
        self.assertEqual(sum(map(len, said['again'].values())), 12)

    def test_one_screen_is_left_as_it_is(self):
        said = self.play(LAPTOP, 'start() open(1, "eDP-1") open(12, "eDP-1") reload() look("on") changed() bound(1) bound(11)')
        self.assertEqual(said['on'], {'eDP-1': [1, 12]})
        self.assertEqual([said['changes'], said['bound 1'], said['bound 11']], [0, '', ''])

    # Each screen of the user's own scheme keeps the numbers they gave it
    def test_the_users_own_rules_win(self):
        for own in ('{ workspace = "6", monitor = "HDMI-A-1" }', '{ workspace = 1, persistent = true }'):
            with self.subTest(own=own):
                said = self.play(f'function own() hl.workspace_rule({own}) end', LAPTOP, SCREEN, 'open(1, "eDP-1") open(6, "HDMI-A-1")',
                                 'reload() look("on") bound(11)')
                self.assertEqual(said['on'], {'eDP-1': [1], 'HDMI-A-1': [6]})
                self.assertEqual(said['bound 11'], '')
                self.assertEqual(self.session(), [])

    def test_so_do_those_in_their_local_folder(self):
        own = self.home / '.config/hypr/local/workspaces.lua'
        own.parent.mkdir(parents=True)
        own.write_text('hl.workspace_rule({ workspace = "1", monitor = "eDP-1" })\n')
        said = self.play(LAPTOP, SCREEN, 'reload() bound(1) bound(11)')
        self.assertEqual([said['bound 1'], said['bound 11']], ['eDP-1', ''])

    def test_a_rule_on_the_scratchpad_or_a_look_is_not_a_scheme(self):
        said = self.play('function own() hl.workspace_rule({ workspace = "special:dev", monitor = "eDP-1" })',
                         'hl.workspace_rule({ workspace = "3", gaps_in = 0 }) end', LAPTOP, SCREEN, 'reload() bound(11)')
        self.assertEqual(said['bound 11'], 'HDMI-A-1')

    def test_the_lock_screens_own_are_left_alone(self):
        said = self.play(LAPTOP, SCREEN, 'start() open(2147483646, "eDP-1") open(2147483636, "HDMI-A-1") unplug("HDMI-A-1") look("locked")')
        self.assertEqual(said['locked'], {'eDP-1': [2147483636, 2147483646]})


if __name__ == '__main__':
    unittest.main()
