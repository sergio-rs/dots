"""Settings' display size (DisplaySizeSettings.qml, services/DisplaySize.qml) in isolated, offscreen Quickshell, clicked
as a person would. Its `hyprctl` is a stand-in that asks the desktop's own displaySize.lua, which runs in plain Lua over
test_display_size.py's stand-in for Hyprland, so what the page asks and what is answered are the real ones: a size tried
and taken back by itself, by Escape or by the button, one kept and one removed, another screen that comes in its way, a
size that another program holds, a trial found on opening, a screen that only the config can change, a computer without
one of its own, and no Hyprland or an older one.
Run with: python3 tests/run.py display_size
"""
import json
import shutil
import socket
import subprocess
import threading
import time
import unittest

from shell_harness import ShellHarnessTest
from test_display_size import HYPR, STAND_IN

SERVER = STAND_IN + r'''
print = function() end
now = os.time()
for line in io.lines() do
    if given[1] then reach(os.time()) end -- Not before its rules
    local said = assert(load("return " .. line))()
    draw()
    io.write(tostring(said), "\n")
    io.flush()
end
'''

# What a test plugs in and out goes by here too: anything but `repl`
HYPRCTL = '''#!/usr/bin/env python3
import socket, sys
with socket.socket(socket.AF_UNIX) as ask:
    ask.connect({path!r})
    ask.sendall("\\t".join(sys.argv[1:]).encode() + b"\\n")
    print(ask.makefile().read(), end="")
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell

ShellRoot {
    id: harness

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function named(name) {
        return harness.all(stage.Window.contentItem, item => item.objectName === name);
    }
    function shownText(name) {
        return harness.named(name).filter(item => item.visible).map(item => item.text);
    }
    function choices() {
        return harness.all(stage, item => item.toggled !== undefined && item.buttonText !== undefined && item.visible);
    }
    function click(text) {
        const button = harness.choices().find(choice => choice.buttonText === text);
        pointer.mouseClick(button, button.width / 2, button.height / 2);
    }
    function press(name) {
        const button = harness.named(name)[0];
        pointer.mouseClick(button, button.width / 2, button.height / 2);
    }
    function look(title) {
        const question = harness.named("displaySizeQuestion")[0];
        console.log(`TEST ${title}: ` + JSON.stringify({
            screens: harness.shownText("displaySizeNow"), choices: harness.choices().map(choice => choice.toggled ? `[${choice.buttonText}]` : choice.buttonText).join(" "), notes: harness.shownText("displaySizeNote"),
            problem: harness.named("displaySizeProblem").filter(item => item.visible).map(item => item.text)[0] ?? "",
            asks: question.show ? harness.all(question, item => item.text !== undefined && item.text.includes(" in ")).map(item => item.text)[0] : "",
            safe: harness.named("displaySizeUndo")[0].activeFocus, keeps: harness.named("displaySizeKeep")[0].enabled
        }));
    }
    function tell(...words) {
        Quickshell.execDetached(["hyprctl", ...words]);
    }

    FloatingWindow {
        implicitWidth: 700
        implicitHeight: 900
        Item {
            id: stage
            width: 700
            height: 900
            DisplaySizeSettings {
                width: 600
            }
        }
    }
    TestCase { id: pointer; when: false }

    readonly property var trial: DisplaySize.trial
    readonly property int at: DisplaySize.screen ? DisplaySize.percent(DisplaySize.screen.size) : 0
    // Each: what to wait for, then what to do
    readonly property var steps: [
STEPS
    ]
    property int step: 0
    property int still: 0 // Steps' ticks since what it waits for came: the rows are laid out and the dialog's fade is over
    StepTimer {
        interval: 100
        running: Config.ready && ForkConfig.ready
        onFired: {
            const [ready, act] = harness.steps[harness.step];
            harness.still = ready() ? harness.still + 1 : 0;
            if (harness.still < 3)
                return;
            harness.still = 0;
            harness.step++;
            act();
            if (harness.step === harness.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class DisplaySizeHarness(ShellHarnessTest):
    KEPT_SERVICES = (*ShellHarnessTest.KEPT_SERVICES, 'DisplaySize.qml')
    STEPS = ''
    TRIAL = 4  # Seconds
    TIMEOUT = 30
    SLOW = 0  # Seconds that Hyprland takes to answer
    # Lua, before the shell starts: the rules there are, then the screens
    RULES = ''
    SCREENS = ('plug("eDP-1", "Acme Panel", { automatic = 1.6 })',)

    def listen(self, path):
        server = socket.socket(socket.AF_UNIX)
        self.addCleanup(server.close)
        server.bind(str(path))
        server.listen()
        return server

    def serve(self, server, answer):
        def run():
            while True:
                try:
                    client, _ = server.accept()
                except OSError:
                    return
                answer(client)
        threading.Thread(target=run, daemon=True).start()

    def lua(self, line):
        self.hyprland.stdin.write(line + '\n')
        self.hyprland.stdin.flush()
        return self.hyprland.stdout.readline()

    def answer(self, client):
        with client:
            kind, *words = client.makefile().readline().rstrip('\n').split('\t')
            if kind == 'repl':
                time.sleep(self.SLOW)
                self.asked.append(words[0].removeprefix('displaySize.'))
                client.sendall(self.lua(words[0]).encode())
            elif kind == 'pressed':
                self.asked.append('PRESSED')
            else:  # A test's: Lua, then the event Hyprland would send
                self.lua(words[0])
                if len(words) > 1:
                    self.events.sendall(words[1].encode() + b'\n')

    def quickshells(self, client):
        self.events = client

    def run_once(self):
        lua = self.home / 'hypr'
        shutil.copytree(HYPR / 'custom', lua / 'custom')
        module = lua / 'custom/displaySize.lua'
        module.write_text(module.read_text().replace('TRIAL = 15', f'TRIAL = {self.TRIAL}'))
        self.kept = self.home / '.config/hypr/hyprland/shellOverrides/display-size'
        self.kept.parent.mkdir(parents=True)
        script = self.home / 'hyprland.lua'
        script.write_text(SERVER.replace(str(HYPR), str(lua)))
        self.hyprland = subprocess.Popen(['lua', str(script)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                         env={'HOME': str(self.home), 'PATH': '/usr/bin:/bin'})
        self.addCleanup(self.hyprland.wait)
        self.addCleanup(self.hyprland.stdin.close)
        self.addCleanup(self.hyprland.stdout.close)
        rule = 'hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })'
        self.lua(f'start(function() {rule} {self.RULES} end)')
        for step in self.SCREENS:
            self.lua(step)

        self.asked = []
        signature = type(self).__name__  # Several run at once, in one runtime folder
        folder = self.runtime_dir() / 'hypr' / signature
        folder.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, folder)
        self.serve(self.listen(folder / 'ask'), self.answer)
        self.serve(self.listen(folder / '.socket2.sock'), self.quickshells)
        self.serve(self.listen(folder / '.socket.sock'), lambda client: (client.recv(4096), client.sendall(b'[]'), client.close()))
        programs = self.home / 'bin'
        programs.mkdir()
        (programs / 'hyprctl').write_text(self.program(folder / 'ask'))
        (programs / 'hyprctl').chmod(0o755)
        self.COMMAND_PREFIX = ('env', f'HYPRLAND_INSTANCE_SIGNATURE={signature}', f'PATH={programs}:/usr/local/bin:/usr/bin:/bin')
        (self.config / 'shell.qml').write_text(HARNESS.replace('STEPS', self.STEPS))
        self.seen = {key: json.loads(value) if value[:1] in '{["' else value for key, value in self.run_harness().items()}
        self.said = [call for call in self.asked if call not in ('list()', 'PRESSED')]
        self.file = self.kept.read_text().splitlines()[1:] if self.kept.exists() else None
        del self.hyprland, self.events

    def program(self, path):
        return HYPRCTL.format(path=str(path))


class SizesTest(DisplaySizeHarness):
    STEPS = '''
        [() => DisplaySize.loaded, () => { look("start"); click("125%"); }],
        [() => trial && at === 125, () => look("trial")],
        [() => !trial && at === 160, () => { look("by itself"); click("200%"); }],
        [() => trial && at === 200, () => pointer.keyClick(Qt.Key_Escape)],
        [() => !trial && at === 160, () => { look("escaped"); click("200%"); }],
        [() => trial && at === 200, () => press("displaySizeUndo")],
        [() => !trial && at === 160, () => click("125%")],
        [() => trial?.sure && at === 125, () => press("displaySizeKeep")],
        [() => !trial, () => { look("kept"); click(harness.choices()[0].buttonText); }],
        [() => !trial && at === 160, () => look("as configured")]'''

    def test_the_screen_has_a_row_with_the_sizes_that_fit_it(self):
        start = self.seen['start']
        self.assertEqual([start[key] for key in ('screens', 'choices', 'problem', 'asks')],
                         [['eDP-1 · 2560 × 1600 · 160%'], '[As configured (160%)] 100% 125% 200% 250%', '', ''])
        self.assertEqual(len(start['notes']), 1)
        self.assertIn("An external screen's size", start['notes'][0])

    def test_a_size_is_tried_and_goes_back_by_itself(self):
        self.assertEqual(self.seen['trial']['screens'], ['eDP-1 · 2560 × 1600 · 125%'])
        self.assertRegex(self.seen['trial']['asks'], r'^The screen is at 125%\. .* in [0-4] s$')
        self.assertTrue(self.seen['trial']['safe'])  # Enter there goes back
        self.assertEqual(self.seen['by itself'], self.seen['start'])

    def test_escape_and_the_button_take_it_back(self):
        self.assertEqual(self.seen['escaped'], self.seen['start'])
        self.assertEqual(self.said[:5], ['try(150)', 'try(240)', 'undo()', 'try(240)', 'undo()'])

    def test_a_size_kept_is_marked_and_as_configured_removes_it_and_asks_nothing(self):
        self.assertEqual(self.said[5:], ['try(150)', 'keep()', 'set()'])
        self.assertEqual(self.seen['kept']['choices'], 'As configured (160%) 100% [125%] 200% 250%')
        self.assertEqual([self.seen['kept']['asks'], self.seen['as configured']['asks'], self.file], ['', '', []])
        self.assertEqual(self.seen['as configured'], self.seen['start'])


class DockedTest(DisplaySizeHarness):
    """Another screen comes, placed by numbers beside the configured size, and leaves."""
    TRIAL = 15
    RULES = 'hl.monitor({ output = "eDP-1", position = "0x0", scale = 2 }) hl.monitor({ output = "DP-1", position = "1280x0", scale = 1 })'
    STEPS = '''
        [() => DisplaySize.loaded, () => click("125%")],
        [() => trial?.sure && at === 125, () => press("displaySizeKeep")],
        [() => !trial, () => tell("do", 'plug("DP-1", "Projector")', "monitoradded>>DP-1")],
        [() => at === 200, () => { look("docked"); tell("do", 'unplug("DP-1")', "monitorremoved>>DP-1"); }],
        [() => at === 125, () => { look("alone"); click("160%"); }],
        [() => trial?.sure && at === 160, () => tell("do", 'plug("DP-1", "Projector")', "monitoradded>>DP-1")],
        [() => !trial && at === 200, () => look("docked in a trial")]'''

    def test_the_choice_waits_and_the_page_says_so(self):
        self.assertEqual(self.seen['docked']['screens'], ['eDP-1 · 2560 × 1600 · 200%'])  # And no row for the other
        self.assertEqual(self.seen['docked']['choices'], '[As configured (200%)] 250%')
        self.assertIn("125% doesn't fit with the screens as they are now", self.seen['docked']['notes'][0])
        self.assertEqual(self.seen['alone']['choices'], 'As configured (200%) 100% [125%] 160% 250%')

    def test_a_trial_ends_and_the_page_says_why(self):
        self.assertEqual(self.seen['docked in a trial']['asks'], '')
        self.assertIn('lie over another', self.seen['docked in a trial']['problem'])


class HeldTest(DisplaySizeHarness):
    """Another program (kanshi, say) holds the screen's scale."""
    TRIAL = 15
    STEPS = '''
        [() => DisplaySize.loaded, () => { tell("do", 'hold("eDP-1", 1.6)'); click("200%"); }],
        [() => trial, () => { look("trial"); press("displaySizeKeep"); }],
        [() => DisplaySize.problem !== "" && !trial, () => look("refused")]'''

    def test_it_cant_be_kept_and_goes_back_saying_so(self):
        self.assertIn('at 160%', self.seen['trial']['asks'])  # As it is, not as it was asked to be
        self.assertFalse(self.seen['trial']['keeps'])
        self.assertIn("Hyprland didn't take that size", self.seen['refused']['problem'])
        self.assertEqual([self.seen['refused']['asks'], self.said, self.file], ['', ['try(240)'], None])


class FoundTest(DisplaySizeHarness):
    """A trial that goes on when Settings opens (again)."""
    TRIAL = 15
    SCREENS = (*DisplaySizeHarness.SCREENS, 'hold("eDP-1", 1)', 'displaySize.try(240)')
    STEPS = '''
        [() => trial, () => { look("found"); press("displaySizeKeep"); }],
        [() => DisplaySize.problem !== "" && !trial, () => look("then")]'''

    def test_it_is_checked_as_one_begun_there(self):
        self.assertEqual([self.seen['found']['keeps'], self.said, self.file], [False, [], None])
        self.assertIn("Hyprland didn't take that size", self.seen['then']['problem'])


class FixedTest(DisplaySizeHarness):
    RULES = 'hl.monitor({ output = "eDP-1", icc = "/a.icc" }) hl.monitor({ output = "desc:Acme Panel", scale = 1 })'
    STEPS = '[() => DisplaySize.loaded, () => look("then")]'

    def test_a_screen_that_only_the_config_can_change_says_so(self):
        self.assertEqual([self.seen['then']['screens'], self.seen['then']['choices']], [['eDP-1 · 2560 × 1600 · 100%'], ''])
        self.assertIn("set in Hyprland's config", self.seen['then']['notes'][0])


class NoBuiltInTest(DisplaySizeHarness):
    SCREENS = ('plug("DP-1", "Acme Wide")',)
    STEPS = '[() => DisplaySize.loaded, () => look("then")]'

    def test_it_only_says_where_the_others_are_set(self):
        self.assertEqual([self.seen['then'][key] for key in ('screens', 'choices', 'problem')], [[], '', ''])
        self.assertEqual(len(self.seen['then']['notes']), 1)


class SlowTest(DisplaySizeHarness):
    """Each answer takes longer than the page's own clocks, as on a busy machine."""
    TRIAL = 15
    SLOW = 0.9
    STEPS = '''
        [() => DisplaySize.loaded, () => click("200%")],
        [() => trial?.sure && at === 200, () => { look("trial"); press("displaySizeKeep"); tell("pressed"); }],
        [() => !trial, () => look("kept")]'''

    def test_a_size_taken_isnt_called_refused(self):
        self.assertEqual(self.seen['trial']['problem'], '')
        self.assertEqual([self.said, self.file], [['try(240)', 'keep()'], ['eDP-1\t240']])

    def test_the_press_doesnt_wait_behind_what_the_page_asks_by_itself(self):
        pressed = self.asked.index('PRESSED')
        self.assertLessEqual(self.asked.index('keep()') - pressed, 2)  # What was being asked, and no more


class NoHyprlandTest(DisplaySizeHarness):
    SAYS = 'HYPRLAND_INSTANCE_SIGNATURE not set! (is hyprland running?)'
    TELLS = "Hyprland doesn't answer"
    STEPS = '[() => DisplaySize.loaded, () => look("then")]'

    def program(self, path):
        return f'#!/bin/sh\necho "{self.SAYS}"\nexit 1\n'

    def run_once(self):
        self.events = None
        super().run_once()

    def test_it_says_so_and_offers_nothing(self):
        self.assertIn(self.TELLS, self.seen['then']['problem'])
        self.assertEqual([self.seen['then']['choices'], self.seen['then']['notes']], ['', []])


class OlderHyprlandFilesTest(NoHyprlandTest):
    SAYS = "error: [string]:1: attempt to index a nil value (global 'displaySize')"
    TELLS = 'Run dots update'


if __name__ == '__main__':
    unittest.main()
