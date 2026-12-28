#!/usr/bin/env python3
"""Check mpv's images.lua in a headless mpv: while an image shows, Right and Left go to the next and
previous file of the playlist; on a video they still seek.

Run with: python3 tests/run.py mpv_images
"""
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/mpv/scripts/images.lua'


@unittest.skipUnless(shutil.which('mpv') and shutil.which('ffmpeg'), 'needs mpv and ffmpeg')
class ImageArrows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for name, color in (('a.png', 'red'), ('b.png', 'blue')):
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', f'color={color}:s=64x36',
                            '-frames:v', '1', str(self.dir / name)], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=30:s=64x36',
                        str(self.dir / 'c.mp4')], check=True)
        sock_path = str(self.dir / 'sock')
        self.log = open(self.dir / 'mpv.log', 'w+')
        self.mpv = subprocess.Popen(
            ['mpv', '--no-config', f'--script={SCRIPT}', '--vo=null', '--ao=null', '--pause',
             '--idle=yes', '--image-display-duration=inf', f'--input-ipc-server={sock_path}',
             *(str(self.dir / n) for n in ('a.png', 'b.png', 'c.mp4'))],
            stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.connect(sock_path)
                break
            except OSError:
                time.sleep(0.1)
        self.replies = self.sock.makefile()

    def tearDown(self):
        self.mpv.kill()
        self.mpv.wait()
        self.sock.close()
        self.log.close()
        self.tmp.cleanup()

    def command(self, *cmd):
        self.sock.sendall(json.dumps({'command': list(cmd), 'request_id': 1}).encode() + b'\n')
        while True:
            msg = json.loads(self.replies.readline())
            if msg.get('request_id') == 1:
                return msg.get('data')

    # The file is loaded (it has a time) and the script has seen it: Right is the script's on an image and mpv's own on
    # a video. The script hears of a file a moment after mpv has it, on a thread of its own, and a key sent in that
    # moment (CI's two cores) went to whatever the last file had. The name and the time are read first: read after
    # the track, the next file's name was paired with the last file's track, one run in four.
    def showing(self, name):
        for _ in range(50):
            loaded = self.command('get_property', 'filename') == name and self.command('get_property', 'time-pos') is not None
            track = self.command('get_property', 'current-tracks/video') or {}
            scripted = any(binding['key'] == 'RIGHT' and 'script-binding' in binding['cmd']
                           for binding in self.command('get_property', 'input-bindings'))
            if loaded and 'image' in track and scripted == track['image']:
                return True
            time.sleep(0.1)
        self.log.seek(0)
        self.fail(f'not showing {name}: {self.command("get_property", "filename")}\n{self.log.read()}')

    def test_arrows_step_through_images_and_seek_in_a_video(self):
        self.showing('a.png')
        self.command('keypress', 'RIGHT')
        self.showing('b.png')
        self.command('keypress', 'LEFT')
        self.showing('a.png')
        self.command('keypress', 'RIGHT')
        self.showing('b.png')
        self.command('keypress', 'RIGHT')
        self.showing('c.mp4')
        self.command('keypress', 'RIGHT')  # mpv's own: seek 5s
        for _ in range(50):
            if (self.command('get_property', 'time-pos') or 0) >= 4:
                break
            time.sleep(0.1)
        self.assertGreaterEqual(self.command('get_property', 'time-pos'), 4)
        self.assertEqual(self.command('get_property', 'filename'), 'c.mp4')

    def test_a_song_with_no_picture_after_an_image_seeks(self):
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=d=30', str(self.dir / 'song.flac')], check=True)
        self.showing('a.png')
        self.command('loadfile', str(self.dir / 'song.flac'))
        for _ in range(50):  # Loaded, which the script has seen: it has no video track to tell by
            if self.command('get_property', 'filename') == 'song.flac' and self.command('get_property', 'seekable') and not any(
                    binding['key'] == 'RIGHT' and 'script-binding' in binding['cmd']
                    for binding in self.command('get_property', 'input-bindings')):
                break
            time.sleep(0.1)
        else:
            self.fail("the song is in and Right is still the slideshow's")
        self.command('keypress', 'RIGHT')
        for _ in range(50):
            if (self.command('get_property', 'time-pos') or 0) >= 4:
                break
            time.sleep(0.1)
        self.assertGreaterEqual(self.command('get_property', 'time-pos'), 4)
        self.assertEqual(self.command('get_property', 'filename'), 'song.flac')


if __name__ == '__main__':
    unittest.main()
