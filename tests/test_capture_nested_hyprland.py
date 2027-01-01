"""The screen as the capture's selector and the screen translator freeze it, in a real Hyprland of the test's own: the
shell whole, in bin/dots demo's sandbox (demo/sandbox.sh), out of the session's reach. The picture they show is the screen
as it was, without themselves in it, also the first time after the shell starts: Quickshell's first copy of a screen waits
for a window to draw, which may be theirs (28 Dec 2026). A copy that never comes is waited for only a moment, and they
work without it. Escape closes them. An area being recorded has an outline, and the selector is gone from every screen; the
outline goes when the recorder does, whatever ended it, so the next capture opens (30 Dec 2026).

And what a capture saves (1 Jan 2027): the area dragged to the pixel, from the moment the selector is on the screen, on any
screen and past its edge, or the window or area clicked on though the hand trembled; never an empty file or a few pixels;
two in a row both, and a word when one fails. Skipped where the demo can't run (CI) or there is little memory.
Run with: python3 tests/run.py capture_nested
"""
import os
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
# `layers NAME COUNT`: how many selectors there are once there are COUNT, or after 15 s, as a loaded computer takes seconds.
# `shown NAME`: a shot of one, once it's there and has had its time to draw
LAYERS = r'''
set +e
count() { hyprctl layers | grep -c quickshell:regionSelector; }
reach() { for _ in {1..150}; do [ "$(count)" = "$1" ] && return; sleep 0.1; done; }
layers() { reach "$2"; echo "$1 $(count)" >> "$out/left"; }
shown() { reach 1; sleep 2; grim "$out/$1.png"; }
'''
STEPS = LAYERS + '''
grim "$out/before.png"
for time in first second; do
    call %s
    shown $time
    echo "key escape" > "$pointer_in"
    layers $time 0
done
'''

# An area dragged over in the selector, then the translator opened
WITHOUT_A_COPY = LAYERS + '''
grim "$out/before.png"
call region screenshot
shown selector
echo "move 1300 500 ; down ; move 1400 600 ; move 1500 700 ; up" > "$pointer_in"
layers selector 0
for _ in {1..100}; do grep -q wl-copy "$out/calls.log" && break; sleep 0.1; done
call screenTranslator translate
shown translator
echo "key escape" > "$pointer_in"
layers translator 0
'''

# With a second screen: an area recorded, a screenshot opened meanwhile, the recorder ended from outside the selector,
# then another recording, ended by its key
RECORDING = LAYERS + '''
recorder() { for _ in {1..50}; do pgrep -x wf-recorder > /dev/null && return; sleep 0.1; done; return 1; }
drag="move 1300 500 ; down ; move 1400 600 ; move 1500 700 ; up"
hyprctl output create headless SECOND > /dev/null
sleep 2
call region record
layers selecting 2
echo "$drag" > "$pointer_in"
recorder && layers recording 1
call region screenshot
layers screenshot 3
echo "key escape" > "$pointer_in"
layers escaped 1
pkill -INT -x wf-recorder
layers stopped 0
call region record
layers again 2
echo "$drag" > "$pointer_in"
recorder && layers recording 1
call region record
layers key 0
pgrep -x wf-recorder > /dev/null && echo "recorder still" >> "$out/left"
'''

# What the steps below share, all by what they wait for, as a loaded computer takes seconds. `key NAME`: a capture's shortcut,
# once the last selector is gone, back when this one is on the screen (on each of SCREENS). `drag X Y X Y`: an area, begun at
# once. `got NAME`: what was saved since the last time, by that name, and whether the selector is still open; `got_none` where
# nothing should be. The stand-ins say what they were given: the clipboard, the notifications
SAVING = r'''
set +e
bin="$XDG_RUNTIME_DIR/bin" saved="$out/saved" temporary=/tmp/quickshell/media/screenshot screens=1
mkdir -p "$saved" "$out/taken" "$out/clipboard"
stand_in() { printf '#!/bin/bash\n%s\n' "$2" > "$bin/$1.new"; chmod +x "$bin/$1.new"; mv "$bin/$1.new" "$bin/$1"; }
stand_in wl-copy "cat > $out/clipboard/\$(date +%s%N).png"
stand_in notify-send "echo \"\$*\" >> $out/said"
showing() { hyprctl layers | grep -c quickshell:regionSelector; }
wait_for() { local end=$((SECONDS + 20)); while [ $SECONDS -lt $end ]; do eval "$1" && return; sleep 0.005; done; echo "waited in vain: $1" >> "$out/vain"; }
press() { hyprctl dispatch "hl.dsp.global('quickshell:$1')" > /dev/null; }
key() { wait_for '[ $(showing) = 0 ]'; press "$1"; wait_for '[ $(showing) = $screens ]'; }
pointer() { echo "$*" > "$pointer_in"; }
drag() { pointer "move $1 $2 ; down ; wait 20 ; move $((($1 + $3) / 2)) $((($2 + $4) / 2)) ; wait 20 ; move $3 $4 ; wait 20 ; up"; }
escape() { wait_for '[ $(showing) = 0 ] || { pointer "key escape"; sleep 0.2; false; }'; } # The first may come before it has the keys
got() {
    wait_for '[ -n "$(find "$saved" -type f -size +0)" ] && [ $(showing) = 0 ]'
    mv "$saved"/* "$out/taken/$1.png"
}
got_none() {
    sleep 1.5
    echo "$1 $([ -n "$(ls "$saved")" ] && echo saved || echo nothing) $([ $(showing) = 0 ] && echo closed || echo open)" >> "$out/got"
    rm -f "$saved"/*
    escape
}
grim "$out/before.png"
'''

# The copy of the screen never comes in this one (CHANGED), so the selector shows nothing yet all along
AT_ONCE = SAVING + r'''
key regionScreenshot; drag 700 400 1000 600; got first
key regionScreenshot; drag 1500 700 1200 300; got second
'''

CLICKS = SAVING + r'''
click() { pointer "move $1 $2 ; wait 30 ; down ; wait 30 ; move $3 $4 ; wait 30 ; up"; }
key regionScreenshot; sleep 0.5; click 800 400 800 400; got_none nothing-there
key regionScreenshot; sleep 0.5; click 800 400 800 400; sleep 0.5; drag 300 200 316 216; got small-after-it
kitty --title below sleep 1000 &
sleep 3
grim "$out/before.png"
key regionScreenshot; sleep 0.5; click 800 400 800 400; got still
key regionScreenshot; sleep 0.5; click 800 400 801 402; got tremor
key regionScreenshot; sleep 0.5; click 800 400 806 410; got large-tremor
key regionScreenshot; sleep 0.5; pointer "down ; wait 30 ; up"; got pointer-there-before
key regionScreenshot; sleep 0.5; click 800 400 1100 400; got_none flat
key regionScreenshot; sleep 0.5; pointer "move 800 400 ; down ; wait 30 ; move 1000 600 ; wait 30 ; move 803 402 ; wait 30 ; up"; got_none back-where-it-began
'''

# Cropping takes longer the larger the area: on a 4K screen, a window's takes two seconds more than a small area's
IN_A_ROW = SAVING + r'''
stand_in magick 'for word; do case $word in 400x300*) sleep 1.5 ;; esac; done; exec /usr/bin/magick "$@"'
key regionScreenshot; drag 700 400 1100 700
key regionScreenshot; drag 300 200 500 350
wait_for '[ $(find "$saved" "$out/clipboard" -type f -size +0 | wc -l) = 4 ]'
i=0; for file in $(ls -tr "$saved"); do mv "$saved/$file" "$out/taken/$((++i)).png"; done
key regionScreenshot; escape
sleep 1
ls "$temporary"/image-* > "$out/left" 2> /dev/null
stand_in magick 'exit 1'
key regionScreenshot; drag 300 200 500 350; wait_for '[ -s "$out/said" ]'; got_none failed
'''

# Another screen at the right, at 1.5, put there while the shell runs, and a pointer over both. The recognition answers in
# the picture's pixels: an area that is 200,300 200x160 on that screen. Then the picture of the screen in use never comes
SCREENS = SAVING + r'''
hyprctl output create headless SECOND > /dev/null
sleep 0.5
hyprctl eval 'hl.monitor({ output = "SECOND", mode = "1920x1080@60", position = "1920x0", scale = 1.5 })' > /dev/null
pointer_in="$XDG_RUNTIME_DIR/pointer.both" screens=2
mkfifo "$pointer_in"
python3 "$XDG_RUNTIME_DIR/pointer.py" "$pointer_in" 3200 1080 > /dev/null &
# The new screen has its wallpaper and has stopped changing
wait_for 'sleep 0.5; mv "$out/second.png" "$out/second-last.png"; grim -o SECOND "$out/second.png"
    [ "$(magick "$out/second.png" -crop 300x225+150+150 -format %k info:)" -gt 1000 ] && cmp -s "$out/second.png" "$out/second-last.png"' 2> /dev/null
key regionScreenshot; drag 2020 100 2220 250; got second
key regionScreenshot; drag 1800 300 2000 500; got past-the-edge
key regionScreenshot # A click before the recognition answers takes nothing, and it stays open
wait_for '[ -n "$(ls "$saved")" ] || { pointer "move 2200 350 ; wait 30 ; down ; wait 30 ; up"; sleep 0.3; false; }'; got recognised
stand_in wf-recorder "echo \"\$*\" >> $out/recorded"
key regionRecord; drag 2020 100 2220 250; wait_for '[ -s "$out/recorded" ]'
wait_for '[ $(showing) = 0 ]'
stand_in grim 'case "$*" in *WAYLAND-1*) exec sleep 1000 ;; esac; exec /usr/bin/grim "$@"'
pointer "move 900 500"; sleep 0.3; screens=1
key regionScreenshot; drag 2020 100 2220 250; got other-not-copied
'''

# What each of the other uses is given, by its program. Google Lens takes a circle here, ended where it began
USES = SAVING + r'''
stand_in tesseract "[ \$1 = --list-langs ] || { cp \$1 $out/taken/text.png; echo words; }"
stand_in satty "cat > $out/taken/edit.png"
stand_in xdg-open "cp \$1 $out/lens.html"
lens() { wait_for '[ -s "$out/lens.html" ]'; grep -o 'b64 = "[^"]*' "$out/lens.html" | cut -d '"' -f 2 | base64 -d > "$out/taken/$1.png"; rm "$out/lens.html"; }
key regionOcr; drag 700 400 1000 600; wait_for '[ -s "$out/taken/text.png" ]'
key regionSearch; pointer "move 700 400 ; down ; wait 20 ; move 1000 400 ; wait 20 ; move 1000 600 ; wait 20 ; move 700 600 ; wait 20 ; move 702 402 ; wait 20 ; up"; lens lens
key regionScreenshot; pointer "move 700 400 ; down right ; wait 20 ; move 850 500 ; wait 20 ; move 1000 600 ; wait 20 ; up right"; wait_for '[ -s "$out/taken/edit.png" ]'
# Small circles over a window, all of them less than 10 points from where they began
kitty --title below sleep 1000 &
wait_for 'hyprctl clients | grep -q "title: below"'; sleep 1
grim "$out/window.png"
key regionSearch; pointer "move 800 400 ; down ; wait 20 ; move 809 405 ; wait 20 ; move 800 410 ; wait 20 ; move 791 405 ; wait 20 ; move 800 400 ; wait 20 ; up"; lens small-circle
key regionSearch; pointer "move 800 400 ; down ; wait 20 ; move 802 401 ; wait 20 ; up"; got_none circle-clicked
[ -e "$out/lens.html" ] && echo searched >> "$out/got"
stand_in tesseract '[ $1 = --list-langs ] || exit 1'
stand_in satty 'exit 1'
key regionOcr; drag 700 400 1000 600; wait_for '[ "$(wc -l < "$out/said")" = 1 ]'
key regionScreenshot; pointer "move 700 400 ; down right ; wait 20 ; move 1000 600 ; wait 20 ; up right"; wait_for '[ "$(wc -l < "$out/said")" = 2 ]'
sleep 0.5
ls "$temporary"/image-* > "$out/left" 2> /dev/null
'''


def light(shot):
    """How light the shot is, 0 to 1, over a piece of the wallpaper that nothing is drawn on."""
    return float(subprocess.run(['magick', str(shot), '-crop', '300x200+1300+500', '-colorspace', 'Gray', '-format', '%[fx:mean]', 'info:'],
                                capture_output=True, text=True, check=True).stdout)


def size(picture):
    return subprocess.run(['magick', 'identify', '-format', '%wx%h', f'png:{picture}'], capture_output=True, text=True).stdout


def same(picture, screen, area):
    """Whether PICTURE is this AREA (WxH+X+Y) of the SCREEN's shot, to the pixel."""
    if size(picture) != area.split('+')[0]:
        return False
    return not subprocess.run(['magick', 'compare', '-metric', 'AE', f'png:{picture}', '(', str(screen), '-crop', area, '+repage', ')', 'null:'],
                              capture_output=True).returncode


class Captures(unittest.TestCase):
    """The STEPS in the sandbox, on a shell with CHANGED made to its FrozenScreen.qml."""
    STEPS = ''
    CHANGED = None
    CONFIG = None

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
            cls.prepare(shell)
            try:
                lock = demo.ready()
            except Refusal as why:
                raise unittest.SkipTest(str(why))
            with lock:
                out, _ = demo.sandbox(1920, 1080, 1, 3, cls.STEPS, None, config=cls.CONFIG)
            cls.read(out)

    @classmethod
    def prepare(cls, shell):
        """Anything else the SHELL's copy needs."""

    @classmethod
    def read(cls, out):
        """What the tests need of what the steps left in OUT."""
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
        self.assertEqual(self.left, ['first', '0', 'second', '0'])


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
        self.assertEqual(self.left, ['selector', '0', 'translator', '0'])


class RecordingTest(Captures):
    STEPS = RECORDING
    CHANGED = SelectorTest.CHANGED

    def test_the_outline_is_all_there_is_while_it_records_and_goes_with_it(self):
        self.assertEqual(self.left, ['selecting', '2', 'recording', '1', 'screenshot', '3', 'escaped', '1', 'stopped', '0',
                                     'again', '2', 'recording', '1', 'key', '0'])


class SavingTest(Captures):
    """Over a wallpaper that no two areas have the same of."""
    CHANGED = SelectorTest.CHANGED
    CONFIG = {'background': {'wallpaperPath': str(Path.home() / '.config/quickshell/ii/wallpaper.png')},
              'screenSnip': {'savePath': f'/run/user/{os.getuid()}/out/saved'}}
    AREAS = {}  # What each picture taken is: an area of the screen whose shot is named, or of `before`

    @classmethod
    def prepare(cls, shell):
        subprocess.run(['magick', '-seed', '1', '-size', '1920x1080', 'plasma:fractal', '-depth', '8', str(shell / 'wallpaper.png')], check=True)

    @classmethod
    def read(cls, out):
        def lines(name):
            return (out / name).read_text().splitlines() if (out / name).is_file() else []
        cls.got = {line.split()[0]: line.split()[1:] for line in lines('got')}
        assert not lines('vain'), lines('vain')
        cls.said, cls.left, cls.recorded = lines('said'), lines('left'), lines('recorded')
        cls.sizes = {picture.stem: size(picture) for picture in sorted((out / 'taken').iterdir())}
        cls.clipboard = [size(picture) for picture in sorted((out / 'clipboard').iterdir())]
        cls.exact = {name: same(out / f'taken/{name}.png', out / f'{screen}.png', area) for name, (screen, area) in cls.AREAS.items()}

    def check_areas(self):
        for name, (_, area) in self.AREAS.items():
            with self.subTest(name):
                self.assertTrue(self.exact[name], f'{area} dragged, {self.sizes.get(name)} saved')


class AtOnceTest(SavingTest):
    """A drag begun the moment the selector is on the screen, before it has its frozen copy to show."""
    STEPS = AT_ONCE
    CHANGED = ('    live: false\n', '    live: false\n    onCaptureSourceChanged: captureSource = null\n')
    AREAS = {'first': ('before', '300x200+700+400'), 'second': ('before', '300x400+1200+300')}

    @classmethod
    def prepare(cls, shell):
        super().prepare(shell)
        frozen = (shell / FROZEN).read_text()
        (shell / FROZEN).write_text(frozen.replace(*SelectorTest.CHANGED))

    def test_the_area_is_saved_as_dragged(self):
        self.check_areas()


class ClickTest(SavingTest):
    STEPS = CLICKS

    def test_a_click_takes_the_window_under_the_pointer_though_the_hand_trembled(self):
        self.assertRegex(self.sizes.get('still', ''), '^19..x10..$')
        for name in ('tremor', 'large-tremor', 'pointer-there-before'):
            self.assertEqual(self.sizes.get(name), self.sizes['still'], name)

    def test_what_has_nothing_to_save_leaves_the_selector_open_for_another_try(self):
        for name in ('nothing-there', 'flat', 'back-where-it-began'):
            self.assertEqual(self.got[name], ['nothing', 'open'], name)

    def test_a_small_area_dragged_on_purpose_is_saved(self):
        self.assertEqual(self.sizes.get('small-after-it'), '16x16')


class InARowTest(SavingTest):
    STEPS = IN_A_ROW
    AREAS = {'1': ('before', '400x300+700+400'), '2': ('before', '200x150+300+200')}

    def test_both_are_saved_and_the_last_is_what_the_clipboard_has(self):
        self.check_areas()
        self.assertEqual(self.clipboard[:2], ['400x300', '200x150'])

    def test_one_that_fails_says_so_and_saves_nothing(self):
        self.assertEqual(self.got['failed'], ['nothing', 'closed'])
        self.assertEqual(len(self.said), 1, self.said)

    def test_no_picture_of_the_screen_is_left_behind(self):
        self.assertEqual(self.left, [])


class ScreensTest(SavingTest):
    STEPS = SCREENS
    AREAS = {'second': ('second', '300x225+150+150'), 'past-the-edge': ('before', '120x200+1800+300'),
             'other-not-copied': ('second', '300x225+150+150')}

    @classmethod
    def prepare(cls, shell):
        super().prepare(shell)
        (shell / 'scripts/images/find-regions-venv.sh').write_text('#!/bin/sh\necho \'[{"at": [300, 450], "size": [300, 240]}]\'\n')

    def test_the_area_is_saved_as_dragged(self):
        self.check_areas()

    def test_a_click_takes_the_area_recognised_there(self):
        self.assertEqual(self.sizes.get('recognised'), '315x255')  # With the 5 points around it a click adds

    def test_the_area_recorded_is_on_the_screen_it_was_dragged_on(self):
        self.assertEqual(len(self.recorded), 1)
        self.assertIn('--geometry 2020,100 200x150 ', self.recorded[0])


class UsesTest(SavingTest):
    """Text, Google Lens and the editor, through the same code."""
    STEPS = USES
    CONFIG = {**SavingTest.CONFIG, 'search': {'imageSearch': {'useCircleSelection': True}}}
    AREAS = {'text': ('before', '300x200+700+400'), 'edit': ('before', '300x200+700+400'),
             'lens': ('before', '326x226+687+387'), 'small-circle': ('window', '44x36+778+387')}  # With the 13 points a circle adds

    def test_each_is_given_the_area_dragged(self):
        self.check_areas()

    def test_a_click_where_a_circle_is_drawn_never_takes_the_window(self):
        self.assertEqual(self.got, {'circle-clicked': ['nothing', 'open']})

    def test_one_that_fails_says_so(self):
        self.assertEqual(len(self.said), 2, self.said)

    def test_no_picture_of_the_screen_is_left_behind(self):
        self.assertEqual(self.left, [])


if __name__ == '__main__':
    unittest.main()
