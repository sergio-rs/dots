"""The screen as the capture's selector and the screen translator freeze it, in a real Hyprland of the test's own: the
shell whole, in bin/dots demo's sandbox (demo/sandbox.sh), out of the session's reach. The picture they show is the screen
as it was, without themselves in it, also the first time after the shell starts: Quickshell's first copy of a screen waits
for a window to draw, which may be theirs (28 Dec 2026). Escape closes them. Skipped where the demo can't run (CI) or
there is little memory.
Run with: python3 tests/run.py capture_nested
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli import demo
from cli.dev import Refusal

STEPS = '''
grim "$out/before.png"
for time in first second; do
    call %s
    sleep 2
    grim "$out/$time.png"
    echo "key escape" > "$pointer_in"
    sleep 1
    hyprctl layers | grep -c quickshell:regionSelector >> "$out/left" || true
done
'''


def light(shot):
    """How light the shot is, 0 to 1, over a piece of the wallpaper that nothing is drawn on."""
    return float(subprocess.run(['magick', str(shot), '-crop', '300x200+1300+500', '-colorspace', 'Gray', '-format', '%[fx:mean]', 'info:'],
                                capture_output=True, text=True, check=True).stdout)


class SelectorTest(unittest.TestCase):
    OPENS = 'region screenshot'
    KEEPS = 0.4  # Of the light, through the selector's scrim

    @classmethod
    def setUpClass(cls):
        cls.run_once()

    @classmethod
    def run_once(cls):
        if demo.available() < demo.FREE_NEEDED:
            raise unittest.SkipTest('needs 2 GB of memory free')
        with tempfile.TemporaryDirectory(prefix='capture-', dir='/var/tmp') as folder, mock.patch.object(demo, 'WORK', Path(folder) / 'demo'):
            try:
                lock = demo.ready()
            except Refusal as why:
                raise unittest.SkipTest(str(why))
            with lock:
                out, _ = demo.sandbox(1920, 1080, 1, 3, STEPS % cls.OPENS, None)
            cls.light = {shot: light(out / f'{shot}.png') for shot in ('before', 'first', 'second')}
            cls.left = (out / 'left').read_text().split()

    def test_the_frozen_screen_is_as_it_was_the_first_time_and_the_next(self):
        self.assertGreater(self.light['before'], 0.05)
        for time in ('first', 'second'):
            self.assertAlmostEqual(self.light[time] / self.light['before'], self.KEEPS, delta=0.03, msg=time)

    def test_escape_closes_it(self):
        self.assertEqual(self.left, ['0', '0'])


class TranslatorTest(SelectorTest):
    OPENS = 'screenTranslator translate'
    KEEPS = 0.27  # Its own scrim, over the picture while it reads it


if __name__ == '__main__':
    unittest.main()
