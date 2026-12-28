#!/usr/bin/env python3
"""Where the welcome window and Settings' About send help and bugs (SystemInfo.repoUrl), in isolated, offscreen
Quickshell (tests/shell_harness.py): the origin of the clone `dots` runs from, as a browser opens it, with no token of
its own shown, and nothing for an origin that isn't on the web.
Run with: python3 tests/run.py repo_address
"""
import json
import os
import subprocess
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

ORIGINS = {
    'git@github.com:someone/desk.git': 'https://github.com/someone/desk',
    'https://github.com/someone/desk': 'https://github.com/someone/desk',
    'https://user:token@github.com/someone/desk.git': 'https://github.com/someone/desk',
    'ssh://git@git.example.com:2222/someone/desk.git': 'https://git.example.com/someone/desk',
    'https://some.one:pa@ss@github.com/someone/desk.git': 'https://github.com/someone/desk',
    'https://some.one:pa/ss@github.com/someone/desk.git': '',  # Not a token's piece shown as an address
    'http://192.168.1.5:3000/someone/desk.git': 'http://192.168.1.5:3000/someone/desk',
    'ssh://git@ssh.github.com:443/someone/desk.git': 'https://github.com/someone/desk',
    '/srv/git/desk.git': '',
    'file:///srv/git/desk.git': '',
    'work:someone/desk.git': '',  # A host of ssh's own config
    'git@github.com-work:someone/desk.git': '',
    '': '',
}
HARNESS = '''import qs.services
import QtQuick
import Quickshell

ShellRoot {
    StepTimer {
        interval: 1000
        running: SystemInfo.distroName.length > 0
        onFired: {
            console.log("TEST seen: " + JSON.stringify({
                url: SystemInfo.repoUrl, name: SystemInfo.repoName, addresses: ORIGINS.map(o => SystemInfo.webAddress(o))
            }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''.replace('ORIGINS', json.dumps(list(ORIGINS)))


class RepoAddressTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemInfo.qml',)

    def run_once(self):
        clone = self.home / 'clone'
        (clone / 'bin').mkdir(parents=True)
        (clone / 'bin/dots').touch()
        subprocess.run(['git', 'init', '-q', str(clone)], check=True)
        subprocess.run(['git', '-C', str(clone), 'remote', 'add', 'origin', 'git@github.com:someone/desk.git'], check=True)
        command = self.home / '.local/bin/dots'
        command.parent.mkdir(parents=True)
        command.symlink_to(clone / 'bin/dots')
        with mock.patch.dict(os.environ):
            os.environ.pop('XDG_BIN_HOME', None)
            self.seen = json.loads(self.run_harness()['seen'])

    def test_it_is_the_origin_of_the_clone_dots_runs_from(self):
        self.assertEqual((self.seen['url'], self.seen['name']), ('https://github.com/someone/desk', 'desk'))

    def test_an_origin_is_written_as_a_browser_opens_it(self):
        self.assertEqual(dict(zip(ORIGINS, self.seen['addresses'])), ORIGINS)


if __name__ == '__main__':
    unittest.main()
