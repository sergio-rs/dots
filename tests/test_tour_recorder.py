#!/usr/bin/env python3
"""What demo/tour/record.py and bin/dots demo capture need before they start: the tour's invented data still fits the
shell's files, and the dock's apps are found where this user has them.
Run with: python3 tests/run.py tour_recorder
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from functools import partial
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cli import demo  # noqa: E402


class DataPatchTest(unittest.TestCase):
    def test_the_tour_s_data_applies_to_the_shell_s_files(self):
        # Merged as the recorder does, over the files as they are now, in an index of the test's own
        with tempfile.TemporaryDirectory() as folder:
            index = Path(folder) / 'index'
            git = partial(subprocess.run, cwd=ROOT, env={**os.environ, 'GIT_INDEX_FILE': str(index)}, capture_output=True, text=True)
            shutil.copy(ROOT / git(['git', 'rev-parse', '--git-dir']).stdout.strip() / 'index', index)
            git(['git', 'add', '-u', 'dots'], check=True)
            done = git(['git', 'apply', '--cached', '--3way', 'demo/tour/data.patch'])
        self.assertEqual(done.returncode, 0, f"{done.stderr}\nThis change moved lines demo/tour/data.patch edits. Commit it, then: git apply "
                         "--3way demo/tour/data.patch; fix the conflicts and `git add` them; git diff --cached HEAD > /tmp/data.patch; "
                         "git reset --hard; mv /tmp/data.patch demo/tour/")


class DockAppTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / 'data'
        self.system = Path(folder.name) / 'system'
        self.work = Path(folder.name) / 'work'
        (self.data / 'applications').mkdir(parents=True)
        self.system.mkdir()
        for patch in (mock.patch.dict('os.environ', XDG_DATA_HOME=str(self.data)), mock.patch.object(demo, 'SYSTEM_APPS', self.system),
                      mock.patch.object(demo, 'WORK', self.work)):
            patch.start()
            self.addCleanup(patch.stop)

    def install(self, icon):
        (self.data / 'applications/t3code.desktop').write_text(f'[Desktop Entry]\nName=T3\nExec=/home/someone/T3.AppImage\nIcon={icon}\n')

    def icon(self, size, text):
        path = self.data / f'icons/hicolor/{size}/apps/t3.png'
        path.parent.mkdir(parents=True)
        path.write_text(text)
        return path

    def test_its_icon_is_the_largest_of_its_name_or_the_file_it_gives(self):
        self.assertIsNone(demo.own_app('t3code'), 'not installed')
        self.install('t3')
        self.assertIsNone(demo.own_app('t3code'), 'installed, with no icon')
        self.icon('64x64', 'small')
        large = self.icon('512x512', 'large')
        self.assertEqual(demo.own_app('t3code'), large)
        self.install(self.data / 'icons/hicolor/64x64/apps/t3.png')
        self.assertEqual(demo.own_app('t3code').read_text(), 'small')
        self.install('/gone.png')
        self.assertIsNone(demo.own_app('t3code'))

    def test_an_icon_that_only_looks_like_its_own_is_passed_over(self):
        self.install('t3')
        icons = self.data / 'icons/hicolor'
        good = self.icon('256x256@2', 'good')
        self.icon('scalable', 'a folder with no size')
        self.icon('symbolic', 'one colour')
        (icons / 'scalable/apps/t3.nightly.svg').write_text('another app')
        (icons / '512x512/apps').mkdir(parents=True)
        (icons / '512x512/apps/t3.png').symlink_to('/gone.png')
        self.assertEqual(demo.own_app('t3code'), good)

    def test_a_one_colour_icon_does_where_it_is_the_only_one(self):
        self.install('t3')
        only = self.icon('symbolic', 'one colour')
        self.assertEqual(demo.own_app('t3code'), only)

    def entries(self):
        demo.prepare(1000, datetime(2026, 12, 10, 9, 12))
        return self.work / 'home/.local/share/applications'

    def test_the_sandbox_gets_an_entry_with_that_icon_and_none_of_the_user_s_paths(self):
        self.install('t3')
        self.icon('64x64', 'drawn')
        apps = self.entries()
        entry = (apps / 't3code.desktop').read_text()
        self.assertIn(f"Icon={Path.home()}/.local/share/applications/t3code.png\n", entry)
        self.assertNotIn('AppImage', entry)
        self.assertEqual((apps / 't3code.png').read_text(), 'drawn')

    def test_an_app_the_whole_machine_has_is_left_as_it_is(self):
        self.install('t3')
        self.icon('64x64', 'drawn')
        for app in json.loads((ROOT / 'demo/config.json').read_text())['dock']['pinnedApps']:
            (self.system / f'{app}.desktop').write_text('')
        self.assertFalse(self.entries().exists())


if __name__ == '__main__':
    unittest.main()
