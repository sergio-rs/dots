#!/usr/bin/env python3
"""The shell's kept state (modules/common/Persistent.qml) in isolated, offscreen Quickshell: what changes as an earlier
change is being written stays, and is what the file ends up with. And with the two settings files, what changes just
before the shell reloads or is stopped is kept.
Run with: python3 tests/run.py persistent
"""
import json
import re
import unittest

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property var kept: Persistent.states.sidebar.bottomGroup
    property var shown: []
    property bool changed: false
    Timer { // As long as Persistent waits before it writes, and started just after its wait: it fires with the write begun
        id: during
        interval: 100
        onTriggered: harness.kept.tab = 0
    }
    StepTimer {
        interval: 700
        running: Config.ready && Persistent.ready
        onFired: {
            harness.changed = !harness.changed;
            if (harness.changed) {
                harness.kept.tab = 1;
                return during.restart();
            }
            harness.shown.push(harness.kept.tab);
            if (harness.shown.length < 5)
                return;
            console.log("TEST shown: " + JSON.stringify(harness.shown));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

# A change to each file, and the shell reloaded or stopped at once, before the wait to write it is over. What it does as
# it goes is shell.qml's own line
ENDING = '''//@ pragma UseQApplication
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    GOING
    FileView { // There once the change is made: a hard reload keeps nothing else
        id: past
        path: Quickshell.env("HOME") + "/changed"
        blockAllReads: true
        blockWrites: true
        printErrors: false
    }
    function values() { return [Persistent.states.sidebar.bottomGroup.tab, Config.options.bar.bottom, ForkConfig.options.modules.memory]; }
    property int looks: 0
    StepTimer {
        interval: 100
        running: Config.ready && ForkConfig.ready && Persistent.ready
        onFired: {
            if (past.text()) {
                if (++harness.looks < 300 && JSON.stringify(harness.values()) !== "[2,true,false]")
                    return; // The new shell began with the file from before
                console.log("TEST after: " + JSON.stringify(harness.values()));
                return Qt.quit();
            }
            console.log("TEST before: " + JSON.stringify(harness.values()));
            console.log("TEST load ok: true");
            past.setText("yes");
            Persistent.states.sidebar.bottomGroup.tab = 2;
            Config.options.bar.bottom = true;
            ForkConfig.options.modules.memory = false;
            END;
        }
    }
}
'''.replace('GOING', ''.join(re.findall(r'Component\.onDestruction: .*', (SOURCE / 'shell.qml').read_text())))


class PersistentTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.shown = json.loads(self.run_harness()['shown'])
        self.files = [json.loads(path.read_text()) for path in self.home.rglob('states.json')]

    def test_a_change_during_a_write_stays(self):
        self.assertEqual(self.shown, [0] * 5)
        self.assertEqual([file['sidebar']['bottomGroup']['tab'] for file in self.files], [0])


class Ending:
    CHANGED = [2, True, False]

    def run_once(self):
        self.values = self.run_harness()
        read = lambda name: json.loads(next(self.home.rglob(name)).read_text())  # noqa: E731
        self.files = [read('states.json')['sidebar']['bottomGroup']['tab'], read('config.json')['bar'].get('bottom'),
                      read('fork.json').get('modules', {}).get('memory')]

    def test_what_changed_just_before_is_on_disk(self):
        self.assertEqual(json.loads(self.values['before']), [0, False, True])
        self.assertEqual(self.files, self.CHANGED)


class ReloadTest(Ending, ShellHarnessTest):
    SHELL = ENDING.replace('END', 'Quickshell.reload(false)')

    def test_what_changed_just_before_is_shown_after(self):
        self.assertEqual(json.loads(self.values['after']), self.CHANGED)


class HardReloadTest(ReloadTest):
    """As the right sidebar's reload button does it."""
    SHELL = ENDING.replace('END', 'Quickshell.reload(true)')


class ReloadAtStartTest(ReloadTest):
    """In a new Hyprland session, whose name each shell writes as it starts: the new one's is to be written as the old one's
    last change comes."""
    SHELL = ReloadTest.SHELL.replace('interval: 100', 'interval: 10').replace('    id: harness\n', '    id: harness\n    Component.onCompleted: Persistent.readNow()\n')

    def make_home(self):
        super().make_home()
        states = self.home / 'state/quickshell/states.json'
        states.parent.mkdir(parents=True)
        states.write_text(json.dumps({'hyprlandInstanceSignature': 'the last one'}))
        # Read by the new shell before the old one goes, as it can be: whichever came first was the machine's to say
        kept = self.config / 'modules/common/Persistent.qml'
        kept.write_text(kept.read_text().replace('    id: root\n', '    id: root\n    function readNow() { persistentStatesFileView.waitForJob(); }\n', 1))


class StoppedTest(Ending, ShellHarnessTest):
    """As bin/dots stops it to start another."""
    SHELL = ENDING.replace('END', 'Quickshell.execDetached(["qs", "kill", "--pid", `${Quickshell.processId}`])')


if __name__ == '__main__':
    unittest.main()
