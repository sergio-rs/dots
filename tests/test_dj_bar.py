#!/usr/bin/env python3
"""The DJ folders and sets: scripts/music/dj.py over a made-up music folder, then the DjMusic
service in isolated, offscreen Quickshell (tests/shell_harness.py), with an mpv that only writes
down how it was started.
Run with: python3 tests/run.py dj
"""
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
import wave

from shell_harness import ShellHarnessTest, SOURCE

SCRIPT = SOURCE / 'scripts/music/dj.py'


def music(root):
    """Two playlists, one empty, a stray file, and three sets of which the newest is listed first."""
    for folder, files in {'Schranz': ['a.aiff', 'b.mp3', 'cover.jpg'], 'Hard Groove': ['x.flac', 'y.wav', 'sub/z.AIFF'],
                          'Empty': ['notes.txt']}.items():
        for name in files:
            path = root / 'Dj Music' / folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'')
    (root / 'Dj Music' / 'loose.mp3').write_bytes(b'')
    sets = root / 'sets'
    sets.mkdir()
    for age, name in enumerate(['REC-3.wav', 'REC-2.wav', 'REC-1.wav']):
        (sets / name).write_bytes(b'')
        os.utime(sets / name, (time.time() - age * 100, time.time() - age * 100))
    (sets / 'REC-3.cue').write_text('')


class DjScriptTest(unittest.TestCase):
    def test_lists_playlists_by_size_and_the_newest_sets(self):
        root = Path(tempfile.mkdtemp(prefix='dj-'))
        music(root)
        found = json.loads(subprocess.run(['python3', str(SCRIPT), str(root / 'Dj Music'), str(root / 'sets')],
                                          capture_output=True, text=True, check=True).stdout)
        self.assertEqual([(f['name'], f['count']) for f in found['folders']], [('Hard Groove', 3), ('Schranz', 2)])
        self.assertEqual([s['name'] for s in found['sets']], ['REC-3', 'REC-2', 'REC-1'])

    def test_sets_carry_when_they_were_recorded_and_how_long_they_are(self):
        sets = Path(tempfile.mkdtemp(prefix='dj-sets-'))
        with wave.open(str(sets / 'REC-2026-11-11.wav'), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(1000)
            audio.writeframes(b'\0\0' * 90_000)
        # Copied here after the newer one: the date in the name orders them, not the mtime.
        (sets / 'REC-2026-10-28.wav').write_bytes(b'')
        found = json.loads(subprocess.run(['python3', str(SCRIPT), '', str(sets)], capture_output=True, text=True,
                                          check=True).stdout)
        self.assertEqual([(s['name'], time.strftime('%Y-%m-%d', time.localtime(s['recorded'])), s['seconds'])
                          for s in found['sets']],
                         [('REC-2026-11-11', '2026-11-11', 90), ('REC-2026-10-28', '2026-10-28', None)])

    def test_missing_folders_list_nothing(self):
        found = json.loads(subprocess.run(['python3', str(SCRIPT), '/nowhere', ''], capture_output=True, text=True,
                                          check=True).stdout)
        self.assertEqual(found, {'folders': [], 'sets': []})


HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    readonly property bool started: DjMusic.enabled || true
    property int step: 0

    StepTimer {
        interval: 100
        running: true
        onFired: {
            if (harnessRoot.step === 0 && DjMusic.folders.length > 0) {
                console.log("TEST folders: " + DjMusic.folders.map(f => f.name).join(", "));
                console.log("TEST sets: " + DjMusic.sets.map(s => s.name).join(", "));
                DjMusic.play("Schranz", DjMusic.folders.find(f => f.name === "Schranz").path, true);
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1) {
                console.log("TEST playing: " + DjMusic.playing + (DjMusic.shuffled ? ", shuffled" : ""));
                DjMusic.play("REC-3", DjMusic.sets[0].path, false);
                harnessRoot.step = 2;
            } else if (harnessRoot.step === 2) {
                console.log("TEST then: " + DjMusic.playing + (DjMusic.shuffled ? ", shuffled" : ""));
                DjMusic.stop();
                harnessRoot.step = 3;
            } else if (harnessRoot.step === 3 && DjMusic.playing === "") {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

FAKE_MPV = '''#!/bin/sh
printf '%s|' "$@" >> "{log}"
echo >> "{log}"
exec sleep 60
'''


class DjMusicTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='dj-'))
        music(self.root)
        bin_dir = self.root / 'bin'
        bin_dir.mkdir()
        self.log = self.root / 'mpv.log'
        (bin_dir / 'mpv').write_text(FAKE_MPV.replace('{log}', str(self.log)))
        (bin_dir / 'mpv').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{bin_dir}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.CONFIG = {'bar': {'dj': {'enable': True, 'folder': str(self.root / 'Dj Music'), 'setsFolder': str(self.root / 'sets')}}}
        super().setUp()

    def test_lists_the_folders_and_plays_one_thing_at_a_time(self):
        values = self.run_harness()
        self.assertEqual(values['folders'], 'Hard Groove, Schranz')
        self.assertEqual(values['sets'], 'REC-3, REC-2, REC-1')
        self.assertEqual(values['playing'], 'Schranz, shuffled')
        self.assertEqual(values['then'], 'REC-3')
        runs = self.log.read_text().splitlines()
        self.assertEqual(runs, [
            f'--no-video|--force-window=no|--directory-mode=recursive|--shuffle|--loop-playlist=inf|--title=Schranz|--|{self.root}/Dj Music/Schranz|',
            f'--no-video|--force-window=no|--directory-mode=recursive|--title=REC-3|--|{self.root}/sets/REC-3.wav|',
        ])


if __name__ == '__main__':
    unittest.main()
