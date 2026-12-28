#!/usr/bin/env python3
"""Services that wait on a program, in isolated, offscreen Quickshell against stand-ins for it (`ps`, `nmcli` and the
record script): the capture pill says a recording asked for until its recorder is there, a Wi-Fi scan that fails ends,
and the CPU's use is known within a couple of seconds of the shell starting.
Run with: python3 tests/run.py service_waits
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property int step: 0
    property var pill: [] // What the capture pill was told, each time it changed
    readonly property bool recording: Capture.recording
    onRecordingChanged: harness.pill.push(harness.recording)
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    Component.onCompleted: ResourceUsage.cpuUsage // Starts it
    StepTimer { // Some use to read: an idle machine's rounds to none
        interval: 50
        running: harness.step === 0
        onFired: { const end = Date.now() + 20; while (Date.now() < end); }
    }
    StepTimer {
        interval: 2200
        running: Config.ready && ForkConfig.ready
        onFired: {
            switch (harness.step++) {
            case 0:
                harness.say("cpu", ResourceUsage.cpuUsage);
                Network.rescanWifi();
                harness.say("scanning", Network.wifiScanning);
                Capture.recordScreen();
                break;
            case 1: break; // Its recorder is there after 1.5 s, past the first read
            case 2:
                harness.say("scan failed", Network.wifiScanning);
                harness.say("started", harness.pill);
                harness.pill = [];
                Capture.stop();
                break;
            case 3: break;
            default:
                harness.say("stopped", harness.pill);
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

PROGRAMS = {
    'ps': '[ -e "$RECORDER" ] && echo 1',
    'nmcli': 'case "$*" in *rescan*) echo "Error: no device" >&2; exit 1;; monitor) exec sleep 60;; esac',
}
RECORD_SCRIPT = 'sleep 1.5; if [ -e "$RECORDER" ]; then rm "$RECORDER"; else touch "$RECORDER"; fi'


class ServiceWaitsTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Capture.qml', 'Network.qml', 'network/WifiAccessPoint.qml',
                                                    'ResourceUsage.qml')

    def run_once(self):
        folder = self.home / 'bin'
        folder.mkdir()
        programs = {folder / name: text for name, text in PROGRAMS.items()}
        for path, text in {**programs, self.config / 'scripts/videos/record.sh': RECORD_SCRIPT}.items():
            path.write_text(f'#!/usr/bin/env bash\n{text}\n')
            path.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f'{folder}:{os.environ["PATH"]}', RECORDER=str(self.home / 'recorder')):
            values = self.run_harness()
        self.values = {key: json.loads(value) for key, value in values.items() if key != 'load ok'}

    def test_the_cpus_use_is_known_soon_after_the_shell_starts(self):
        self.assertGreater(self.values['cpu'], 0)

    def test_a_wifi_scan_that_fails_ends(self):
        self.assertEqual([self.values['scanning'], self.values['scan failed']], [True, False])

    def test_a_recording_asked_for_shows_until_its_recorder_is_there(self):
        self.assertEqual(self.values['started'], [True])

    def test_a_recording_stopped_does_not_come_back_while_its_recorder_ends(self):
        self.assertEqual(self.values['stopped'], [False])


if __name__ == '__main__':
    unittest.main()
