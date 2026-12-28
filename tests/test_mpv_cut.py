#!/usr/bin/env python3
"""Check mpv's cut.lua in a headless mpv: L marks a section's start and end, Shift+L takes the last
one back, Ctrl+L clears them all, and Ctrl+E joins the sections into one clip next to the video, or says why it couldn't.

Drives the script's key bindings over mpv's IPC socket on a generated 20 s video.
Run with: python3 -m unittest discover -s tests -p 'test_mpv_cut.py' -v
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/mpv/scripts/cut.lua'


def duration(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout)


class Cut(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.videos = self.dir / 'videos'
        self.videos.mkdir()
        self.video = self.videos / 'clip.mp4'
        # A keyframe every second, so cuts land within a second of the marks.
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=20:r=25:s=64x36',
                        '-c:v', 'libx264', '-g', '25', str(self.video)], check=True)
        self.sock_path = str(self.dir / 'sock')
        self.log = open(self.dir / 'mpv.log', 'w+')
        self.mpv = subprocess.Popen(
            ['mpv', '--no-config', f'--script={SCRIPT}', '--vo=null', '--ao=null', '--pause',
             f'--input-ipc-server={self.sock_path}', str(self.video)],
            stdout=self.log, stderr=subprocess.STDOUT)
        self.sock = None
        for _ in range(100):
            try:
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.connect(self.sock_path)
                break
            except OSError:
                time.sleep(0.1)
        self.replies = self.sock.makefile()
        # mpv refuses a seek until playback has started, which is after it knows the duration.
        self.wait_for(lambda: self.get('time-pos') is not None)

    def tearDown(self):
        self.mpv.kill()
        self.mpv.wait()
        self.sock.close()
        self.log.close()
        os.chmod(self.videos, 0o755)
        self.tmp.cleanup()

    def command(self, *cmd):
        self.sock.sendall((json.dumps({'command': list(cmd), 'request_id': 1}) + '\n').encode())
        while True:
            reply = json.loads(self.replies.readline())
            if reply.get('request_id') == 1:
                return reply.get('data')

    def get(self, name):
        return self.command('get_property', name)

    def wait_for(self, check, timeout=15):
        end = time.time() + timeout
        while time.time() < end:
            got = check()
            if got:
                return got
            time.sleep(0.1)
        self.fail('timed out; mpv said:\n' + self.output())

    def output(self):
        self.log.seek(0)
        return self.log.read()

    def press(self, binding):
        """Run a binding and wait for its seek-bar marks to change (bindings run async)."""
        before = self.get('chapter-list')
        self.command('script-binding', binding)
        self.wait_for(lambda: self.get('chapter-list') != before)

    def mark(self, *times):
        for t in times:
            self.command('seek', t, 'absolute+exact')
            self.wait_for(lambda: abs((self.get('time-pos') or -1) - t) < 0.05)
            self.press('cut-mark')

    def clips(self):
        return list(self.videos.glob('clip_cut_*.mp4'))

    def test_sections_are_joined_in_time_order(self):
        self.mark(10, 14, 2, 5)
        self.command('script-binding', 'cut-export')
        [clip] = self.wait_for(self.clips)
        self.wait_for(lambda: 'Saved' in self.output())
        self.assertAlmostEqual(duration(clip), 7, delta=1)

    def test_sections_show_on_the_seek_bar(self):
        self.mark(2, 5, 10)
        self.assertEqual([c['time'] for c in self.get('chapter-list')], [2, 5, 10])
        self.press('cut-undo')
        self.press('cut-undo')
        self.assertEqual(self.get('chapter-list'), [])

    def test_clear_drops_every_section(self):
        self.mark(2, 5, 10, 14, 16)
        self.press('cut-clear')
        self.assertEqual(self.get('chapter-list'), [])
        self.command('script-binding', 'cut-export')
        self.wait_for(lambda: 'No sections' in self.output())
        self.assertEqual(self.clips(), [])

    def test_undo_drops_the_unfinished_section(self):
        self.mark(2, 5, 16)
        self.press('cut-undo')
        self.command('script-binding', 'cut-export')
        [clip] = self.wait_for(self.clips)
        self.wait_for(lambda: 'Saved' in self.output())
        self.assertAlmostEqual(duration(clip), 3, delta=1)

    @unittest.skipIf(os.geteuid() == 0, 'root writes to read-only folders')
    def test_a_failed_export_says_why(self):
        self.mark(2, 5)
        os.chmod(self.videos, 0o555)
        self.command('script-binding', 'cut-export')
        self.wait_for(lambda: 'Export failed' in self.output())
        self.assertIn("Can't write to this folder", self.output())
        self.assertEqual(self.clips(), [])


if __name__ == '__main__':
    unittest.main()
