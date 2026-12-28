"""Settings' display size (DisplaySizeSettings.qml, services/DisplaySize.qml) in isolated, offscreen Quickshell, clicked
as a person would. Its `hyprctl` is a stand-in that asks the desktop's own displaySizes.lua, which runs in plain Lua over
test_display_size.py's stand-in for Hyprland, so what the page asks and what is answered are the real ones: two screens,
a size tried and taken back by itself, by Escape or by the button, one kept, a screen that goes and comes, a screen
that another program holds, a trial found on opening, screens with places of their own, one that isn't touched, and no
Hyprland or an older one.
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
    // A choice of the screen of this row, by its text
    function click(row, text) {
        let at = -1;
        const button = harness.choices().find(choice => (at += choice.buttonText === "Automatic", at === row && choice.buttonText === text));
        pointer.mouseClick(button, button.width / 2, button.height / 2);
    }
    function press(name) {
        const button = harness.named(name)[0];
        pointer.mouseClick(button, button.width / 2, button.height / 2);
    }
    function look(title) {
        const question = harness.named("displaySizeQuestion")[0];
        const rows = [];
        for (const choice of harness.choices()) {
            if (choice.buttonText === "Automatic")
                rows.push([]);
            rows[rows.length - 1].push(choice.toggled ? `[${choice.buttonText}]` : choice.buttonText);
        }
        console.log(`TEST ${title}: ` + JSON.stringify({
            screens: harness.shownText("displaySizeNow"), choices: rows.map(row => row.join(" ")), notes: harness.shownText("displaySizeNote"),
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
    function at(name) { // Its size, for a step to wait for
        const screen = DisplaySize.screens.find(screen => screen.name === name);
        return screen ? DisplaySize.percent(screen.size) : 0;
    }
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
    SCREENS = ('plug("eDP-1", "Acme Panel", { widest = 2560, highest = 1600 })', 'dense("eDP-1", 1.6)',
               'plug("HDMI-A-1", "Acme Wide 27 S1", { serial = "S1", widest = 3840, highest = 2160 })')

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
                self.asked.append(words[0].removeprefix('displaySizes.'))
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
        module = lua / 'custom/displaySizes.lua'
        module.write_text(module.read_text().replace('TRIAL = 15', f'TRIAL = {self.TRIAL}'))
        self.kept = self.home / '.config/hypr/hyprland/shellOverrides/display-sizes'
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


class TwoScreensTest(DisplaySizeHarness):
    STEPS = '''
        [() => DisplaySize.loaded, () => { look("start"); click(0, "125%"); }],
        [() => trial && at("eDP-1") === 125, () => look("trial")],
        [() => !trial && at("eDP-1") === 160, () => { look("by itself"); click(0, "200%"); }],
        [() => trial && at("eDP-1") === 200, () => { look("again"); pointer.keyClick(Qt.Key_Escape); }],
        [() => !trial && at("eDP-1") === 160, () => { look("escaped"); click(1, "150%"); }],
        [() => trial && at("HDMI-A-1") === 150, () => press("displaySizeUndo")],
        [() => !trial && at("HDMI-A-1") === 100, () => click(1, "150%")],
        [() => trial?.sure && at("HDMI-A-1") === 150, () => press("displaySizeKeep")],
        [() => !trial, () => { look("kept"); tell("do", 'unplug("HDMI-A-1")', "monitorremoved>>HDMI-A-1"); }],
        [() => DisplaySize.screens.length === 1, () => { look("unplugged"); tell("do", 'plug("DP-3", "Acme Wide 27 S1", { serial = "S1", widest = 3840, highest = 2160 })', "monitoradded>>DP-3"); }],
        [() => DisplaySize.screens.length === 2, () => { look("on another connector"); click(1, "250%"); }],
        [() => trial, () => tell("do", 'unplug("DP-3")', "monitorremoved>>DP-3")],
        [() => DisplaySize.screens.length === 1, () => { look("gone in its trial"); }],
        [() => !trial, () => { tell("do", 'plug("DP-3", "Acme Wide 27 S1", { serial = "S1", widest = 3840, highest = 2160 })', "monitoradded>>DP-3"); }],
        [() => DisplaySize.screens.length === 2, () => look("back after it")]'''

    def test_each_screen_has_a_row_with_the_sizes_that_fit_it_and_its_own_marked(self):
        self.assertEqual(self.seen['start'], {
            'screens': ['eDP-1 · 2560 × 1600 · 160%', 'HDMI-A-1 · 3840 × 2160 · 100%'],
            'choices': ['[Automatic] 100% 125% 160% 200% 250%', '[Automatic] 100% 125% 150% 167% 200% 250% 300%'],
            'notes': [], 'problem': '', 'asks': '', 'safe': False, 'keeps': False})

    def test_a_size_is_tried_on_that_screen_and_goes_back_by_itself(self):
        trial = self.seen['trial']
        self.assertEqual(trial['screens'], ['eDP-1 · 2560 × 1600 · 125%', 'HDMI-A-1 · 3840 × 2160 · 100%'])
        self.assertRegex(trial['asks'], r'^Built-in screen is at 125%\. .* in [0-4] s$')
        self.assertTrue(trial['safe'])  # Enter there goes back
        self.assertEqual(self.seen['by itself'], self.seen['start'])

    def test_escape_and_the_button_take_it_back(self):
        self.assertTrue(self.seen['again']['asks'])
        self.assertEqual(self.seen['escaped'], self.seen['start'])
        self.assertEqual(self.said[:4], ['try("eDP-1", 150)', 'try("eDP-1", 240)', 'undo()', 'try("HDMI-A-1", 180)'])
        self.assertEqual(self.said[4], 'undo()')

    def test_a_size_kept_is_marked_and_saved_and_follows_its_screen(self):
        self.assertEqual(self.said[5:7], ['try("HDMI-A-1", 180)', 'keep()'])
        self.assertEqual(self.seen['kept']['choices'], ['[Automatic] 100% 125% 160% 200% 250%', 'Automatic 100% 125% [150%] 167% 200% 250% 300%'])
        self.assertEqual(self.seen['kept']['asks'], '')
        self.assertEqual(self.seen['unplugged']['screens'], ['eDP-1 · 2560 × 1600 · 160%'])
        self.assertEqual(self.seen['on another connector']['screens'][1], 'DP-3 · 3840 × 2160 · 150%')
        self.assertEqual(self.file, ['180\tHDMI-A-1\tAcme Wide 27 S1'])

    def test_a_screen_that_goes_during_its_trial_takes_the_question_with_it(self):
        self.assertEqual(self.seen['gone in its trial']['asks'], '')
        self.assertEqual(self.seen['back after it']['screens'][1], 'DP-3 · 3840 × 2160 · 150%')


class HeldTest(DisplaySizeHarness):
    """Another program (kanshi, say) holds the screen's scale."""
    TRIAL = 15
    STEPS = '''
        [() => DisplaySize.loaded, () => { tell("do", 'hold("eDP-1", 1.6)'); click(0, "200%"); }],
        [() => trial, () => { look("trial"); press("displaySizeKeep"); }],
        [() => DisplaySize.problem !== "" && !trial, () => look("refused")]'''

    def test_it_cant_be_kept_and_goes_back_saying_so(self):
        self.assertIn('at 160%', self.seen['trial']['asks'])  # As it is, not as it was asked to be
        self.assertFalse(self.seen['trial']['keeps'])
        self.assertIn("Hyprland didn't take that size", self.seen['refused']['problem'])
        self.assertEqual(self.seen['refused']['asks'], '')
        self.assertEqual(self.said, ['try("eDP-1", 240)'])
        self.assertIsNone(self.file)


class FoundTest(DisplaySizeHarness):
    """A trial that goes on when Settings opens (again)."""
    TRIAL = 15
    SCREENS = (*DisplaySizeHarness.SCREENS, 'hold("HDMI-A-1", 1)', 'displaySizes.try("HDMI-A-1", 240)')
    STEPS = '''
        [() => trial, () => { look("found"); press("displaySizeKeep"); }],
        [() => DisplaySize.problem !== "" && !trial, () => look("then")]'''

    def test_it_is_checked_as_one_begun_there(self):
        self.assertEqual([self.seen['found']['keeps'], self.said, self.file], [False, [], None])
        self.assertIn("Hyprland didn't take that size", self.seen['then']['problem'])


class LockedTest(DisplaySizeHarness):
    RULES = 'hl.monitor({ output = "desc:Acme Panel", icc = "/a.icc" })'
    STEPS = '[() => DisplaySize.loaded, () => look("then")]'

    def test_a_screen_whose_rules_let_no_size_be_tried_says_why(self):
        self.assertEqual(self.seen['then']['choices'], ['[Automatic] 100% 125% 150% 167% 200% 250% 300%'])
        self.assertEqual(len(self.seen['then']['screens']), 2)
        self.assertIn('color profile (icc)', self.seen['then']['notes'][0])
        self.assertIn('eDP-1', self.seen['then']['notes'][0])


class SlowTest(DisplaySizeHarness):
    """Each answer takes longer than the page's own clocks, as on a busy machine."""
    TRIAL = 15
    SLOW = 0.9
    STEPS = '''
        [() => DisplaySize.loaded, () => click(0, "200%")],
        [() => trial?.sure && at("eDP-1") === 200, () => { look("trial"); press("displaySizeKeep"); tell("pressed"); }],
        [() => !trial, () => look("kept")]'''

    def test_a_size_taken_isnt_called_refused(self):
        self.assertEqual(self.seen['trial']['problem'], '')
        self.assertTrue(self.seen['trial']['asks'])
        self.assertEqual(self.said, ['try("eDP-1", 240)', 'keep()'])
        self.assertEqual(self.file, ['240\teDP-1\tAcme Panel'])

    def test_the_press_doesnt_wait_behind_what_the_page_asks_by_itself(self):
        pressed = self.asked.index('PRESSED')
        self.assertLessEqual(self.asked.index('keep()') - pressed, 2)  # What was being asked, and no more


class PlacedTest(DisplaySizeHarness):
    """Each screen with a place by numbers, side by side, as nwg-displays leaves them."""
    TRIAL = 15
    RULES = ('hl.monitor({ output = "eDP-1", position = "0x0", scale = 1.6 }) hl.monitor({ output = "HDMI-A-1", position = "1600x0", scale = 1.5 })')
    SCREENS = (*DisplaySizeHarness.SCREENS, 'dense("eDP-1", 1)')
    STEPS = '''
        [() => DisplaySize.loaded, () => { look("start"); click(0, "Automatic"); }],
        [() => DisplaySize.problem !== "" && !trial && at("eDP-1") === 160, () => { look("over the other"); click(0, "200%"); }],
        [() => trial?.sure && at("eDP-1") === 200, () => press("displaySizeKeep")],
        [() => !trial, () => look("apart")]'''

    def test_a_size_that_would_put_it_over_the_other_isnt_offered(self):
        self.assertEqual(self.seen['start']['choices'], ['Automatic [160%] 200% 250%', 'Automatic 100% 125% [150%] 167% 200% 250% 300%'])
        self.assertEqual(len(self.seen['start']['notes']), 1)
        self.assertIn('lie over another', self.seen['start']['notes'][0])

    def test_automatic_goes_back_if_it_does(self):
        self.assertIn('lie over another', self.seen['over the other']['problem'])
        self.assertEqual(self.said[0], 'try("eDP-1", "auto")')
        self.assertEqual(self.seen['over the other']['choices'], self.seen['start']['choices'])

    def test_it_says_when_the_screens_no_longer_touch(self):
        self.assertEqual(self.seen['apart']['problem'], '')
        self.assertIn("the pointer can't leave it", self.seen['apart']['notes'][0])
        self.assertEqual(self.seen['apart']['screens'], ['eDP-1 · 2560 × 1600 · 200%', 'HDMI-A-1 · 3840 × 2160 · 150%'])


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
        self.assertEqual(self.seen['then']['choices'], [])


class OlderHyprlandFilesTest(NoHyprlandTest):
    SAYS = "error: [string]:1: attempt to index a nil value (global 'displaySizes')"
    TELLS = 'Run dots update'


if __name__ == '__main__':
    unittest.main()
