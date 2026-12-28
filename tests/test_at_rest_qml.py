#!/usr/bin/env python3
"""What the shell starts while nothing happens, in isolated, offscreen Quickshell against a fake Hyprland (its two
sockets) and stand-ins for hyprctl and ps that write down each call: at rest, no program runs again and again; a
recording is noticed when Hyprland says something reads the screen, and followed until it ends; an event asks hyprctl
for the windows and the monitors, and a screenshot's or a layer's asks for nothing.
Run with: python3 tests/run.py at_rest
"""
import shutil
import socket
import threading
import time
import unittest

from shell_harness import ShellHarnessTest, SOURCE

# The test drives it over the fake Hyprland's events: `audit>>name` logs what the shell shows now, `audit>>end` quits
HARNESS = '''//@ pragma UseQApplication
import qs.services
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Hyprland

ShellRoot {
    readonly property var windows: HyprlandData.windowList
    readonly property bool recording: Capture.recording
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            if (event.name !== "audit")
                return;
            console.log("TEST " + event.data + ": " + Capture.recording);
            if (event.data !== "end")
                return;
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''
STAND_IN = '''#!/bin/sh
echo "$(basename "$0") $*" >> '{log}'
{answer}
'''
SIGNATURE = 'fake'


class AtRestTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        for name in ('Capture.qml', 'HyprlandData.qml'):
            shutil.copy(SOURCE / 'services' / name, self.config / 'services' / name)

    def listen(self, folder, name):
        server = socket.socket(socket.AF_UNIX)
        server.bind(str(folder / name))
        server.listen()
        self.addCleanup(server.close)
        return server

    @staticmethod
    def answer(server):  # Quickshell's own questions: nothing open anywhere
        while True:
            try:
                client, _ = server.accept()
            except OSError:
                return
            with client:
                client.recv(4096)
                client.sendall(b'[]')

    def calls(self, program):
        return [line for line in self.log.read_text().splitlines() if line.startswith(program + ' ')]

    def until(self, true, seconds=15):
        end = time.monotonic() + seconds
        while not true() and time.monotonic() < end:
            time.sleep(0.05)

    def drive(self, server):
        self.client, _ = server.accept()
        send = lambda *events: self.client.sendall(''.join(event + '\n' for event in events).encode())
        self.until(lambda: self.calls('ps') and len(self.calls('hyprctl')) >= 3)
        time.sleep(0.5)
        self.start = len(self.log.read_text().splitlines())
        time.sleep(2.5)
        self.rest = self.log.read_text().splitlines()[self.start:]

        before = len(self.calls('ps'))
        send('screencast>>1,0', 'screencastv2>>1,monitor,S', 'openlayer>>a')
        self.until(lambda: len(self.calls('ps')) > before)
        time.sleep(0.5)
        self.screenshot = self.log.read_text().splitlines()[self.start:]
        before = len(self.calls('hyprctl'))
        send('submap>>x')
        self.until(lambda: len(self.calls('hyprctl')) >= before + 2)
        time.sleep(0.5)
        self.event = sorted(self.calls('hyprctl')[before:])

        self.wf_recorder.touch()
        send('screencast>>1,1')
        before = len(self.calls('ps'))
        self.until(lambda: len(self.calls('ps')) >= before + 3)
        send('audit>>recording')
        self.wf_recorder.unlink()
        before = len(self.calls('ps'))
        self.until(lambda: len(self.calls('ps')) > before)
        time.sleep(0.5)
        send('audit>>ended')
        before = len(self.calls('ps'))
        time.sleep(1.5)
        self.after = self.calls('ps')[before:]
        send('audit>>end')

    def run_once(self):
        self.log, self.wf_recorder = self.home / 'calls.log', self.home / 'wf-recorder'
        self.log.touch()
        programs = self.home / 'bin'
        programs.mkdir()
        for name, answer in (('hyprctl', 'echo "[]"'), ('ps', f"[ -e '{self.wf_recorder}' ] && echo 5")):
            (programs / name).write_text(STAND_IN.format(log=self.log, answer=answer))
            (programs / name).chmod(0o755)
        folder = self.runtime_dir() / 'hypr' / SIGNATURE
        folder.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, folder)
        threading.Thread(target=self.answer, args=[self.listen(folder, '.socket.sock')], daemon=True).start()
        driver = threading.Thread(target=self.drive, args=[self.listen(folder, '.socket2.sock')], daemon=True)
        driver.start()
        self.COMMAND_PREFIX = ('env', f'HYPRLAND_INSTANCE_SIGNATURE={SIGNATURE}', f'PATH={programs}:/usr/local/bin:/usr/bin:/bin')
        self.values = self.run_harness()
        driver.join(5)
        del self.client

    def test_nothing_is_started_at_rest(self):
        self.assertEqual(self.rest, [])

    def test_a_screenshot_asks_only_whether_it_is_a_recording(self):
        self.assertEqual([call.split()[0] for call in self.screenshot], ['ps'], self.screenshot)

    def test_an_event_asks_for_the_windows_and_the_monitors(self):
        self.assertEqual(self.event, ['hyprctl clients -j', 'hyprctl monitors -j'])

    def test_a_recording_is_followed_until_it_ends(self):
        self.assertEqual((self.values['recording'], self.values['ended'], self.after), ('true', 'false', []), self.values)


if __name__ == '__main__':
    unittest.main()
