#!/usr/bin/env python3
"""The shell's kept state (modules/common/Persistent.qml) in isolated, offscreen Quickshell: what changes as an earlier
change is being written stays, and is what the file ends up with. And with the two settings files, what changes just
before the shell reloads or is stopped is kept, and a settings file with a mistake in it is told, and left as it is.
Run with: python3 tests/run.py persistent
"""
import json
import os
import re
import unittest
from unittest.mock import patch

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


# A setting changed in each file, before a mistake in it is mended and after
MISTAKEN = '''//@ pragma UseQApplication
import qs.modules.common
import qs.modules.common.functions
import qs.services
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: root
    TOLD
    property int step: 0
    FileView {
        id: told
        path: Quickshell.env("HOME") + "/told"
        blockAllReads: true
        printErrors: false
    }
    function toldTimes(times) {
        told.reload();
        return told.text().trim().split("\\n").length === times;
    }
    component Editor: FileView {
        blockWrites: true
        printErrors: false
    }
    Editor { id: configEditor; path: Config.filePath }
    Editor { id: forkEditor; path: ForkConfig.filePath }
    function inHome(command) { Quickshell.execDetached(["sh", "-c", `cd "$HOME/config/illogical-impulse"; ${command}`]); }
    function keep(name) { root.inHome(`mkdir -p "$HOME/${name}"; cp config.json fork.json "$HOME/${name}"; ${name === "mistaken" ? 'cp "$HOME"/mended/* .' : ""}`); }
    readonly property var steps: [
        [() => Config.mistaken && ForkConfig.mistaken, () => { Config.options.bar.bottom = true; ForkConfig.options.modules.memory = false; }],
        [() => root.toldTimes(2), () => root.keep("mistaken")],
        [() => !Config.mistaken && !ForkConfig.mistaken, () => {
            console.log("TEST read: " + JSON.stringify([Config.options.bar.autoHide.enable, ForkConfig.options.modules.keepAwake]));
            Config.options.bar.bottom = false;
            ForkConfig.options.modules.memory = true;
        }],
        // Half written for a moment, as an editor does: not told again
        [() => root.waited > 4, () => root.inHome("cp fork.json whole; printf '{' > fork.json")],
        [() => ForkConfig.mistaken, () => root.inHome("cat whole > fork.json")],
        [() => !ForkConfig.mistaken && root.waited > 25, () => {
            // What JSON.parse or the text alone would let through, and Quickshell doesn't
            root.keep("after");
            console.log("TEST strict: " + JSON.stringify(['{}', '', ' \\n', '{"a": -1.5e+3, "b": "1. \\\\" .2", "c": [0, 10]}\\n', '[]', 'null', '\\u00a0{}', '{}\\u2028', '{"a": "\\ufffd"}', '{"a": 1,}', '{"a": 1.}', '{"a": .2}'].map(StringUtils.isJson)));
        }],
        // Saved with a mistake as a change waits to be written: Config's written at once, ForkConfig's in its time
        [() => root.waited > 4, () => {
            Config.options.bar.bottom = true;
            ForkConfig.options.modules.memory = false;
            configEditor.setText("{broken");
            forkEditor.setText("{broken");
            Config.save();
        }],
        [() => root.toldTimes(4), () => root.keep("again")],
        [() => root.waited > 4, () => { console.log("TEST load ok: true"); Qt.quit(); }]
    ]
    property int waited: 0
    StepTimer {
        interval: 100
        running: Config.ready && ForkConfig.ready
        onFired: {
            root.waited++;
            const [ready, act] = root.steps[root.step];
            if (!ready())
                return;
            root.waited = 0;
            root.step++;
            act();
        }
    }
}
'''.replace('TOLD', re.search(r'    Variants \{.*?\n    \}\n', (SOURCE / 'shell.qml').read_text(), re.S)[0])


class MistakenTest(ShellHarnessTest):
    SHELL = MISTAKEN
    LANGUAGE = 'es_ES'  # The session's: with a mistake in it, config.json doesn't say
    FILES = {'config.json': '{"bar": {"autoHide": {"enable": true}},}', 'fork.json': '{"modules": {"keepAwake": false} "keyboardLayout": "es"}'}

    def run_once(self):
        folder, bin_dir = self.home / 'config/illogical-impulse', self.home / 'bin'
        for path in (bin_dir, self.home / 'mended'):
            path.mkdir()
        (self.home / 'mended/config.json').write_text('{"bar": {"autoHide": {"enable": true}}}')
        (self.home / 'mended/fork.json').write_text('{"modules": {"keepAwake": false}}')
        for name, text in self.FILES.items():
            (folder / name).write_text(text)
        (bin_dir / 'gdbus').write_text('#!/bin/sh\n')
        (bin_dir / 'notify-send').write_text(f'#!/bin/sh\nprintf "%s\\n" "$5" >> {self.home}/told\n')
        for path in bin_dir.iterdir():
            path.chmod(0o755)
        with patch.dict(os.environ, PATH=f'{bin_dir}:{os.environ["PATH"]}', LC_ALL='es_ES.UTF-8'):
            values = self.run_harness()
        self.read, self.strict = json.loads(values['read']), json.loads(values['strict'])
        self.kept, self.again = ({name: (self.home / kept / name).read_text() for name in self.FILES} for kept in ('mistaken', 'again'))
        self.after = [json.loads((self.home / 'after' / name).read_text()) for name in self.FILES]
        self.told = sorted((self.home / 'told').read_text().splitlines())

    def test_it_is_left_as_it_is(self):
        self.assertEqual(self.kept, self.FILES)

    def test_one_saved_as_a_change_waits_is_left_too(self):
        self.assertEqual(self.again, dict.fromkeys(self.FILES, '{broken'))

    def test_what_quickshell_cannot_read_is_a_mistake(self):
        self.assertEqual(self.strict, [True] * 4 + [False] * 8)

    def test_each_mistake_is_told_once_in_the_language_shown(self):
        self.assertEqual(self.told, ['Hay un error en config.json'] * 2 + ['Hay un error en fork.json'] * 2)

    def test_once_mended_it_is_read_and_written_again(self):
        self.assertEqual(self.read, [True, False])
        config, fork = self.after
        self.assertEqual([config['bar']['autoHide']['enable'], config['bar']['bottom'], fork['modules']['keepAwake'], fork['modules']['memory']], [True, False, False, True])


if __name__ == '__main__':
    unittest.main()
