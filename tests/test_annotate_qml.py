#!/usr/bin/env python3
"""A capture to annotate opens in Satty (ScreenshotAction.getCommand), in isolated, offscreen Quickshell: the command
is run here with stand-ins for ImageMagick and Satty. Satty gets the crop, copies through wl-copy, saves in the
captures' folder, and the capture's temporary file goes however Satty ends.
Run with: python3 tests/run.py annotate
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs.modules.common
import qs.modules.common.utils
import QtQuick
import Quickshell

ShellRoot {
    Timer {
        interval: 100
        running: Config.ready
        onTriggered: {
            const edit = folder => ScreenshotAction.getCommand(1, 2, 30, 40, "CAPTURE", ScreenshotAction.Action.Edit, folder);
            console.log("TEST commands: " + JSON.stringify({ kept: edit("FOLDER/it's 100%"), unset: edit(""), pictures: String(Directories.pictures).replace("file://", "") }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class AnnotateTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.commands = json.loads(self.run_harness()['commands'])

    def annotate(self, command, satty_exits=0):
        """What Satty was given, with COMMAND run in a folder of its own."""
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'capture.png').write_text('whole')
            for name, does in (('magick', 'printf "crop %s" "$3"'),
                               ('satty', f'cat > "{home}/in"; printf "%s\\n" "$@" > "{home}/args"; exit {satty_exits}')):
                (home / name).write_text(f'#!/bin/sh\n{does}\n')
                (home / name).chmod(0o755)
            words = [word.replace('CAPTURE', f'{home}/capture.png').replace('FOLDER', folder) for word in command]
            subprocess.run(words, env=os.environ | {'PATH': f'{home}:{os.environ["PATH"]}'}, timeout=10)
            self.assertFalse((home / 'capture.png').exists())
            return ((home / 'in').read_text(), (home / 'args').read_text().replace(folder, 'FOLDER').splitlines(),
                    (home / "it's 100%").is_dir())

    def test_satty_gets_the_crop_and_saves_with_the_captures(self):
        crop, args, made = self.annotate(self.commands['kept'])
        self.assertEqual(crop, 'crop 30x40+1+2')
        self.assertEqual(args[args.index('--copy-command') + 1], 'wl-copy')
        self.assertEqual(args[args.index('--output-filename') + 1], "FOLDER/it's 100%%/screenshot-%Y-%m-%d_%H.%M.%S.png")
        self.assertTrue(made)

    def test_with_no_folder_it_saves_in_pictures_and_a_failure_leaves_nothing_behind(self):
        _, args, _ = self.annotate(self.commands['unset'], satty_exits=1)
        self.assertTrue(args[args.index('--output-filename') + 1].startswith(self.commands['pictures'] + '/screenshot-'))

    @unittest.skipUnless(shutil.which('satty'), 'Satty is not installed')
    def test_satty_knows_every_option(self):
        _, args, _ = self.annotate(self.commands['kept'])
        known = subprocess.run(['satty', '--help'], capture_output=True, text=True, timeout=10).stdout
        self.assertEqual([arg for arg in args if arg.startswith('--') and arg not in known], [])


if __name__ == '__main__':
    unittest.main()
