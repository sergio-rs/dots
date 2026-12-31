#!/usr/bin/env python3
"""How a screen recording ends (scripts/videos/record.sh): the run that started it says so once, in a notification,
whatever ended it. Saved, with the file's name, its length and the buttons Open and Show in folder; or not saved, and
why. A stand-in wf-recorder writes a real, small video, and the notifications, the process list and the bus are
stand-ins too: the screen isn't recorded, nothing is notified on the desktop, and no recorder of the user's is looked
for or stopped.
Run with: python3 tests/run.py recording_ends
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/videos/record.sh'

# Each in $AT, a folder of the test's own. The recorder writes its file and then runs until it is told to stop, or ends as
# $RECORDER says; a notification with buttons waits for the one in $PRESS, for ever with none.
STAND_INS = {
    'wf-recorder': '''while [ $# -gt 1 ]; do [ "$1" = -f ] && file=$2; shift; done
case "$RECORDER" in
    dashed) echo "-c: failed to open" >&2; exit 1 ;;
    refused) echo "Failed to create dmabuf" >&2; echo "[libx264] all done" >&2; exit 1 ;;
    full) echo "av_interleaved_write_frame(): No space left on device" >&2; : > "$file"; exit 1 ;;
    missing) exit 127 ;;
esac
cp "$AT/video.mp4" "$file"
[ "$RECORDER" = "cut off" ] && truncate -s 2000 "$file" && exit 137
[ "$RECORDER" = "by itself" ] && exit 1
trap 'rm "$AT/recording"; exit 0' TERM
echo $$ > "$AT/recording"
while :; do sleep 0.05; done''',
    'pgrep': '[ -e "$AT/recording" ]',
    'pkill': 'kill "$(cat "$AT/recording")"',
    'slurp': 'echo "10,10 200x100"',
    'hyprctl': '''echo '[{"name": "S", "focused": true}]' ''',
    'pactl': 'exit 1',
    'df': 'echo Avail; echo "${FREE:-9999999}"',
    'busctl': 'cat "$AT/server"',
    'timeout': 'shift; exec /usr/bin/timeout 0.5 "$@"',  # The hour the buttons work for
    'xdg-open': 'echo "open $1" >> "$AT/opened"',
    'gdbus': 'echo "select ${*: -2:1}" >> "$AT/opened"',
    # As the real one reads its arguments, options anywhere before a --: one it doesn't know, or a number that is none, is
    # an error, and nothing is shown
    'notify-send': '''given=("$@") said=()
while [ $# -gt 0 ]; do
    case "$1" in
        --) shift; said+=("$@"); break ;;
        -p) ;;
        -a | -A) shift ;;
        -r) [[ "$2" =~ ^[0-9]+$ ]] || exit 1; shift ;;
        -*) exit 1 ;;
        *) said+=("$1") ;;
    esac
    shift
done
[ ${#said[@]} = 2 ] || exit 1
jq -cn '[$ARGS.positional, $said]' --argjson said "$(jq -cn '$ARGS.positional' --args -- "${said[@]}")" --args -- "${given[@]}" >> "$AT/notified"
set -- "${given[@]}"
case "$*" in *" -A "*)
    [ -n "$NO_ID" ] || echo 7
    [ -n "$RESTARTS" ] && echo 's ":1.9"' > "$AT/server"
    [ -n "$PRESS" ] && echo "$PRESS" && exit
    exec sleep 60 ;;
esac''',
}


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('jq'), 'ffmpeg and jq are required')
class RecordingEndsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix='recording-')
        cls.addClassCleanup(folder.cleanup)
        cls.video = Path(folder.name) / 'video.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=size=64x64:rate=1:duration=154', str(cls.video)], check=True)

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='recording-')
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.folder = self.home / 'My videos'
        shutil.copy(self.video, self.home / 'video.mp4')
        (self.home / 'server').write_text('s ":1.2"\n')
        (self.home / 'bin').mkdir()
        for name, text in STAND_INS.items():
            (self.home / 'bin' / name).write_text(f'#!/usr/bin/env bash\n{text}\n')
            (self.home / 'bin' / name).chmod(0o755)
        config = self.home / '.config/illogical-impulse'
        config.mkdir(parents=True)
        (config / 'config.json').write_text(json.dumps({'screenRecord': {'savePath': str(self.folder)}}))

    def start(self, *args, cwd=None, **env):
        return subprocess.Popen(['bash', str(SCRIPT), *args], cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={
            'PATH': f'{self.home / "bin"}:{os.environ["PATH"]}', 'HOME': str(self.home), 'AT': str(self.home), **env})

    def record(self, *args, **env):
        """A recording, whole: stopped by another run of the script if it doesn't end by itself. How long the stop took."""
        run = self.start(*args, **env)
        if 'RECORDER' not in env:
            deadline = time.time() + 10
            while not (self.home / 'recording').exists() and time.time() < deadline:
                time.sleep(0.02)
            self.assertEqual(self.start('--sound', **env).wait(10), 0)
        run.wait(20)

    def notified(self):
        """Each notification but the one that says it starts: what it says, its buttons, and the number it replaces."""
        found = []
        for line in (self.home / 'notified').read_text().splitlines():
            options, (summary, body) = json.loads(line)
            pairs = list(zip(options, options[1:]))
            self.assertIn(('-a', 'Recorder'), pairs)  # The name the shell translates (Notifications.scripts)
            if summary != 'Starting recording':
                found.append((summary, body, [value for option, value in pairs if option == '-A'], dict(pairs).get('-r')))
        return found

    def saved(self):
        [video] = self.folder.glob('*.mp4')
        return video

    def opened(self):
        return (self.home / 'opened').read_text().splitlines() if (self.home / 'opened').exists() else []

    BUTTONS = ['open=Open', 'folder=Show in folder']

    def test_one_stopped_says_it_is_saved_with_its_name_and_length(self):
        for args in (['--fullscreen', '--sound'], ['--region', '10,10 200x100'], []):
            with self.subTest(args=args):
                self.record(*args, PRESS='open')
                self.assertEqual(self.notified(), [('Recording saved', f'{self.saved().name} · 2:34', self.BUTTONS, None)])
                self.saved().unlink()
                (self.home / 'notified').unlink()

    def test_one_that_ends_by_itself_says_the_same_even_with_an_error(self):
        self.record('--fullscreen', RECORDER='by itself', PRESS='open')
        self.assertEqual(self.notified(), [('Recording saved', f'{self.saved().name} · 2:34', self.BUTTONS, None)])

    def test_its_buttons_open_the_file_and_show_it_in_its_folder(self):
        self.record('--fullscreen', PRESS='open')
        self.assertEqual(self.opened(), [f'open {self.saved()}'])
        self.record('--fullscreen', PRESS='folder')
        self.assertIn(f"select ['file://{self.home}/My%20videos/recording_", self.opened()[1])

    def test_nothing_waits_for_ever_and_the_buttons_go_with_the_wait(self):
        self.record('--fullscreen')
        first, second = self.notified()
        self.assertEqual(second, (*first[:2], [], '7'))
        self.assertEqual(self.opened(), [])

    def test_with_no_number_to_replace_nothing_is_sent_again(self):
        self.record('--fullscreen', NO_ID='1')
        self.assertEqual(len(self.notified()), 1)

    def test_a_shell_started_again_meanwhile_has_no_other_notification_replaced(self):
        self.record('--fullscreen', RESTARTS='1')
        self.assertEqual(len(self.notified()), 1)

    def test_one_not_saved_says_so_and_why(self):
        for how, why in (('refused', 'Failed to create dmabuf'), ('dashed', '-c: failed to open'), ('full', 'The disk is full'), ('missing', "wf-recorder isn't installed")):
            with self.subTest(how):
                self.record('--fullscreen', RECORDER=how)
                self.assertEqual(self.notified(), [('Recording not saved', why, [], None)])
                (self.home / 'notified').unlink()

    def test_one_that_leaves_nothing_on_a_disk_with_no_room_says_the_disk_is_full(self):
        self.record('--fullscreen', RECORDER='refused', FREE='1023')
        self.assertEqual(self.notified(), [('Recording not saved', 'The disk is full', [], None)])
        (self.home / 'notified').unlink()
        self.record('--fullscreen', RECORDER='refused', FREE='1024')
        self.assertEqual(self.notified()[0][1], 'Failed to create dmabuf')

    def test_two_in_the_same_second_are_two_files(self):
        (self.home / 'bin/date').write_text('#!/bin/sh\necho 2026-01-01_10.00.00\n')
        (self.home / 'bin/date').chmod(0o755)
        for _ in range(2):
            self.record('--fullscreen', RECORDER='by itself', PRESS='open')
        names = ['recording_2026-01-01_10.00.00.mp4', 'recording_2026-01-01_10.00.00_2.mp4']
        self.assertEqual(sorted(video.name for video in self.folder.glob('*.mp4')), names)
        self.assertEqual([said[1] for said in self.notified()], [f'{name} · 2:34' for name in names])

    def test_a_folder_whose_name_starts_with_a_dash_is_a_folder(self):
        (self.home / '.config/illogical-impulse/config.json').write_text(json.dumps({'screenRecord': {'savePath': '-videos'}}))
        run = self.start('--fullscreen', cwd=self.home, RECORDER='by itself', PRESS='open')
        run.wait(20)
        self.assertEqual(len(list((self.home / '-videos').glob('*.mp4'))), 1)

    def test_one_cut_off_that_no_player_can_open_is_not_saved(self):
        self.record('--fullscreen', RECORDER='cut off')
        self.assertEqual(self.notified(), [('Recording not saved', f"It was cut off, and {self.saved().name} can't be played", [], None)])

    def test_a_folder_that_cannot_be_written_is_said_before_recording(self):
        self.folder.write_text('')  # A file where the folder should be
        self.record('--fullscreen', RECORDER='by itself')
        self.assertEqual(self.notified(), [('Recording not saved', f"Can't write in {self.folder}", [], None)])

    def test_a_stop_works_with_the_folder_gone(self):
        run = self.start('--fullscreen', PRESS='open')
        while not (self.home / 'recording').exists():
            time.sleep(0.02)
        shutil.rmtree(self.folder)
        self.folder.write_text('')
        self.assertEqual(self.start('--sound').wait(10), 0)
        run.wait(20)
        self.assertEqual([said[0] for said in self.notified()], ['Recording not saved'])


if __name__ == '__main__':
    unittest.main()
