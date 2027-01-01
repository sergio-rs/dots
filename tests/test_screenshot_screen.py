#!/usr/bin/env python3
"""A capture of the whole screen (scripts/images/screenshot-screen.sh: Super+Shift+S, Print and the bar's card): copied, and
saved where an area's goes, or only copied with no folder set. It says which, and a folder it can't write in doesn't lose
the copy. grim, the clipboard and the notifications are stand-ins: no real screen is captured.
Run with: python3 tests/run.py screenshot_screen
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/images/screenshot-screen.sh'
STAND_INS = {
    'hyprctl': '''echo '[{"name": "A", "focused": false}, {"name": "B", "focused": true}]' ''',
    'grim': '[ -z "$NO_GRIM" ] && echo "screen $2" > "$3"',
    'wl-copy': 'cat > "$HOME/copied"',
    'notify-send': 'while [ "$1" != -- ]; do shift; done; shift; printf "%s\\n" "$@" > "$HOME/said"',
}


class ScreenshotTest(unittest.TestCase):
    def capture(self, folder, *args, **env):
        """(what was copied, what was said, what each saved file has), with FOLDER in the home as the setting."""
        with tempfile.TemporaryDirectory(prefix='screenshot-') as home:
            home = Path(home)
            (home / 'bin').mkdir()
            for name, does in STAND_INS.items():
                (home / 'bin' / name).write_text(f'#!/bin/bash\n{does}\n')
                (home / 'bin' / name).chmod(0o755)
            (home / 'a file').write_text('')
            config = home / '.config/illogical-impulse/config.json'
            config.parent.mkdir(parents=True)
            config.write_text(json.dumps({'screenSnip': {'savePath': folder and f'{home}/{folder}'}}))
            subprocess.run([str(SCRIPT), *args], env={**os.environ, 'HOME': str(home), 'TMPDIR': str(home), 'PATH': f'{home}/bin:/usr/bin:/bin', **env},
                           timeout=10, stderr=subprocess.DEVNULL)
            copied = home / 'copied'
            self.assertEqual(list(home.glob('tmp.*')), [])
            return (copied.read_text().strip() if copied.exists() else None, (home / 'said').read_text().splitlines()[0],
                    [shot.read_text().strip() for shot in home.glob('My shots/new/screenshot-*.png')])

    def test_the_screen_in_use_is_copied_and_saved(self):
        self.assertEqual(self.capture('My shots/new'), ('screen B', 'Screenshot saved', ['screen B']))

    def test_the_bars_card_names_its_own(self):
        self.assertEqual(self.capture('My shots/new', 'A'), ('screen A', 'Screenshot saved', ['screen A']))

    def test_with_no_folder_it_is_only_copied(self):
        self.assertEqual(self.capture(''), ('screen B', 'Screenshot copied to clipboard', []))

    def test_a_folder_it_cant_write_in_keeps_the_copy(self):
        self.assertEqual(self.capture('a file/new'), ('screen B', 'Screenshot copied, but not saved', []))

    def test_a_failed_capture_says_so_and_leaves_the_clipboard(self):
        self.assertEqual(self.capture('My shots/new', NO_GRIM='1'), (None, "Couldn't capture the screen", []))


if __name__ == '__main__':
    unittest.main()
