"""The screen as the capture's selector and the screen translator freeze it, in a real Hyprland of the test's own: the
shell whole, in bin/dots demo's sandbox (demo/sandbox.sh), out of the session's reach. The picture they show is the screen
as it was, without themselves in it, also the first time after the shell starts: Quickshell's first copy of a screen waits
for a window to draw, which may be theirs (28 Dec 2026). A copy that never comes is waited for only a moment, and they
work without it. Escape closes them. An area being recorded has an outline, and the selector is gone from every screen; the
outline goes when the recorder does, whatever ended it, so the next capture opens (30 Dec 2026). Skipped where the demo can't run (CI) or
there is little memory.
Run with: python3 tests/run.py capture_nested
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli import demo
from cli.dev import Refusal

FROZEN = 'modules/common/utils/FrozenScreen.qml'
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

# An area dragged over in the selector, then the translator opened
WITHOUT_A_COPY = '''
grim "$out/before.png"
call region screenshot
sleep 2
grim "$out/selector.png"
echo "move 1300 500 ; down ; move 1400 600 ; move 1500 700 ; up" > "$pointer_in"
sleep 1.5
hyprctl layers | grep -c quickshell:regionSelector >> "$out/left" || true
call screenTranslator translate
sleep 2
grim "$out/translator.png"
echo "key escape" > "$pointer_in"
sleep 1
hyprctl layers | grep -c quickshell:regionSelector >> "$out/left" || true
'''

# With a second screen: an area recorded, a screenshot opened meanwhile, the recorder ended from outside the selector,
# then another recording, ended by its key
RECORDING = '''
layers() { echo "$1 $(hyprctl layers | grep -c quickshell:regionSelector)" >> "$out/left"; }
drag="move 1300 500 ; down ; move 1400 600 ; move 1500 700 ; up"
hyprctl output create headless SECOND > /dev/null
sleep 2
call region record
sleep 2
layers selecting
echo "$drag" > "$pointer_in"
sleep 2
pgrep -x wf-recorder > /dev/null && layers recording
call region screenshot
sleep 1
layers screenshot
echo "key escape" > "$pointer_in"
sleep 1
layers escaped
pkill -INT -x wf-recorder
sleep 1
layers stopped
call region record
sleep 2
layers again
echo "$drag" > "$pointer_in"
sleep 2
pgrep -x wf-recorder > /dev/null && layers recording
call region record
sleep 2
pgrep -x wf-recorder > /dev/null || layers key
'''


def light(shot):
    """How light the shot is, 0 to 1, over a piece of the wallpaper that nothing is drawn on."""
    return float(subprocess.run(['magick', str(shot), '-crop', '300x200+1300+500', '-colorspace', 'Gray', '-format', '%[fx:mean]', 'info:'],
                                capture_output=True, text=True, check=True).stdout)


class Captures(unittest.TestCase):
    """The STEPS in the sandbox, on a shell with CHANGED made to its FrozenScreen.qml."""
    STEPS = ''
    CHANGED = None

    @classmethod
    def setUpClass(cls):
        cls.run_once()

    @classmethod
    def run_once(cls):
        if demo.available() < demo.FREE_NEEDED:
            raise unittest.SkipTest('needs 2 GB of memory free')
        with tempfile.TemporaryDirectory(prefix='capture-', dir='/var/tmp') as folder, \
                mock.patch.object(demo, 'WORK', Path(folder) / 'demo'), mock.patch.object(demo, 'SHELL', Path(folder) / 'ii'):
            shell = shutil.copytree(cls.SHELL, demo.SHELL)
            source = (shell / FROZEN).read_text()
            assert source.count(cls.CHANGED[0]) == 1, cls.CHANGED
            (shell / FROZEN).write_text(source.replace(*cls.CHANGED))
            try:
                lock = demo.ready()
            except Refusal as why:
                raise unittest.SkipTest(str(why))
            with lock:
                out, _ = demo.sandbox(1920, 1080, 1, 3, cls.STEPS, None)
            cls.light = {shot.stem: light(shot) for shot in out.glob('*.png')}
            cls.left = (out / 'left').read_text().split()
            cls.calls = (out / 'calls.log').read_text().splitlines() if (out / 'calls.log').is_file() else []

    SHELL = demo.SHELL


class SelectorTest(Captures):
    STEPS = STEPS % 'region screenshot'
    CHANGED = ('interval: 500', 'interval: 600000')  # So one that shows has its copy, and didn't wait this out
    KEEPS = 0.4  # Of the light, through the selector's scrim

    def test_the_frozen_screen_is_as_it_was_the_first_time_and_the_next(self):
        self.assertGreater(self.light['before'], 0.05)
        for time in ('first', 'second'):
            self.assertAlmostEqual(self.light[time] / self.light['before'], self.KEEPS, delta=0.03, msg=time)

    def test_escape_closes_it(self):
        self.assertEqual(self.left, ['0', '0'])


class TranslatorTest(SelectorTest):
    STEPS = STEPS % 'screenTranslator translate'
    KEEPS = 0.27  # Its own scrim, over the picture while it reads it


class NoCopyTest(Captures):
    STEPS = WITHOUT_A_COPY
    CHANGED = ('    live: false\n', '    live: false\n    onCaptureSourceChanged: captureSource = null\n')

    def test_both_show_over_the_live_screen(self):
        self.assertAlmostEqual(self.light['selector'] / self.light['before'], SelectorTest.KEEPS, delta=0.03)
        self.assertAlmostEqual(self.light['translator'] / self.light['before'], TranslatorTest.KEEPS, delta=0.03)

    def test_an_area_dragged_over_is_copied_and_each_closes(self):
        self.assertTrue([call for call in self.calls if call.startswith('wl-copy')], self.calls)
        self.assertEqual(self.left, ['0', '0'])


class RecordingTest(Captures):
    STEPS = RECORDING
    CHANGED = SelectorTest.CHANGED

    def test_the_outline_is_all_there_is_while_it_records_and_goes_with_it(self):
        self.assertEqual(self.left, ['selecting', '2', 'recording', '1', 'screenshot', '3', 'escaped', '1', 'stopped', '0',
                                     'again', '2', 'recording', '1', 'key', '0'])


if __name__ == '__main__':
    unittest.main()
