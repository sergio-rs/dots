#!/usr/bin/env python3
"""Check mpv's like.lua in a headless mpv: Ctrl+f (or a click) puts the playing file in "<folder> (liked)" beside
its folder as a hard link, Ctrl+f again takes it out, and in the liked folder itself it only removes a
file whose original is still in its folder.

Run with: python3 tests/run.py mpv_like
"""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/mpv/scripts/like.lua'


@unittest.skipUnless(shutil.which('mpv') and shutil.which('ffmpeg'), 'needs mpv and ffmpeg')
class Like(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.videos = self.dir / 'videos'
        self.videos.mkdir()
        self.video = self.videos / 'clip.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=2:s=64x36',
                        str(self.video)], check=True)
        self.liked = self.dir / 'videos (liked)' / 'clip.mp4'
        self.procs = []

    def tearDown(self):
        for p, sock, log in self.procs:
            p.kill()
            p.wait()
            sock.close()
            log.close()
        self.tmp.cleanup()

    def play(self, path, cwd=None):
        sock_path = str(self.dir / f'sock{len(self.procs)}')
        log = open(self.dir / f'mpv{len(self.procs)}.log', 'w+')
        p = subprocess.Popen(['mpv', '--no-config', f'--script={SCRIPT}', '--vo=null', '--ao=null',
                              '--pause', '--idle=yes', f'--input-ipc-server={sock_path}', str(path)],
                             cwd=cwd, env=dict(os.environ, PWD=str(cwd)) if cwd else None,  # mpv reads $PWD
                             stdout=log, stderr=subprocess.STDOUT)
        for _ in range(100):
            try:
                self.sock = socket.socket(socket.AF_UNIX)
                self.sock.connect(sock_path)
                break
            except OSError:
                time.sleep(0.1)
        self.replies = self.sock.makefile()
        self.procs.append((p, self.sock, log))
        self.wait_for(lambda: self.command('get_property', 'duration'))

    def command(self, *cmd):
        self.sock.sendall((json.dumps({'command': list(cmd), 'request_id': 1}) + '\n').encode())
        while True:
            reply = json.loads(self.replies.readline())
            if reply.get('request_id') == 1:
                return reply.get('data')

    def wait_for(self, check, timeout=10):
        end = time.time() + timeout
        while time.time() < end:
            if check():
                return
            time.sleep(0.05)
        log = self.procs[-1][2]
        log.seek(0)
        self.fail('timed out; mpv said:\n' + log.read())

    def like(self):
        self.command('keypress', 'Ctrl+f')

    def test_like_then_unlike(self):
        self.play(self.video)
        self.like()
        self.wait_for(self.liked.exists)
        self.assertTrue(self.liked.samefile(self.video), 'not a hard link')
        self.like()
        self.wait_for(lambda: not self.liked.exists())
        self.assertTrue(self.video.exists())

    def test_a_click_likes_and_a_double_click_still_only_once(self):
        self.play(self.video)
        self.command('script-binding', 'like/like-click')  # no window: clicks don't arrive
        self.command('script-binding', 'like/like-click')
        self.wait_for(self.liked.exists)
        time.sleep(0.3)
        self.assertTrue(self.liked.exists(), 'the second click of a double click unliked it')

    def test_unlike_from_the_liked_folder(self):
        self.play(self.video)
        self.like()
        self.wait_for(self.liked.exists)
        self.play(self.liked)
        self.like()
        self.wait_for(lambda: not self.liked.exists())
        self.assertTrue(self.video.exists())

    def test_unlike_a_copy_from_the_liked_folder(self):
        self.liked.parent.mkdir()
        shutil.copy(self.video, self.liked)  # a disk without hard links
        self.play(self.liked)
        self.like()
        self.wait_for(lambda: not self.liked.exists())

    def test_last_copy_stays_in_the_liked_folder(self):
        self.liked.parent.mkdir()
        shutil.move(self.video, self.liked)
        self.play(self.liked)
        self.like()
        self.wait_for(lambda: 'original is gone' in (self.procs[-1][2].seek(0) or self.procs[-1][2].read()))
        self.assertTrue(self.liked.exists())

    def test_original_deleted_while_playing_keeps_the_like(self):
        self.play(self.video)
        self.like()
        self.wait_for(self.liked.exists)
        self.video.unlink()
        self.like()
        self.wait_for(lambda: 'original is gone' in (self.procs[-1][2].seek(0) or self.procs[-1][2].read()))
        self.assertTrue(self.liked.exists())

    def test_a_relative_dot_path_likes_beside_the_folder(self):
        self.play('./clip.mp4', cwd=self.videos)
        self.like()
        self.wait_for(self.liked.exists)
        self.assertFalse((self.videos / '. (liked)').exists())

    def test_a_symlink_is_liked_as_its_target(self):
        store = self.dir / 'store'
        store.mkdir()
        self.video.rename(store / 'clip.mp4')
        self.video.symlink_to('../store/clip.mp4')
        self.play(self.video)
        self.like()
        self.wait_for(self.liked.exists)
        self.assertFalse(self.liked.is_symlink())
        self.assertTrue(self.liked.samefile(store / 'clip.mp4'))


if __name__ == '__main__':
    unittest.main()
