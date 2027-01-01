"""The bar and the dock of a shell that starts while a window is full screen, in a real Hyprland of the test's own: the
shell whole, in bin/dots demo's sandbox (demo/sandbox.sh), out of the session's reach. Which panel is drawn over a
full-screen window is the compositor's, so nothing offscreen can say it. Skipped where the demo can't run (CI) or there
is little memory.
Run with: python3 tests/run.py bar_full_screen
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli import demo
from cli.dev import Refusal

STEPS = '''
say() { # Each of the two with its opacity, if it is there
    echo "$1" $(hyprctl layers -j | python3 -c '
import json, sys
for monitor in json.load(sys.stdin).values():
    for layer in sum(monitor["levels"].values(), []):
        if layer["namespace"] in ("quickshell:bar", "quickshell:dock"):
            print(layer["namespace"].partition(":")[2], "shown" if layer["alpha"] else "hidden")' | sort) >> "$out/said"
}
lua() { hyprctl dispatch "$1" >> "$out/sandbox.log"; sleep 1; }
restart() {
    kill $(pidof qs quickshell)
    sleep 1
    lua 'hl.dsp.exec_cmd("qs -c ii")'
    for _ in $(seq 200); do qs -c ii ipc show 2>/dev/null | grep -q sidebarTab && break; sleep 0.1; done
    sleep 2
}
kitty --title film sleep 1000 > /dev/null 2>&1 &
sleep 1.5
lua 'hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" })'
say full
restart
say restarted
call bar close
call bar open
sleep 1
say reopened
lua 'hl.dsp.focus({ workspace = 2 })'
say elsewhere
lua 'hl.dsp.focus({ workspace = 1 })'
say back
lua 'hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" })'
say ended
lua 'hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" })'
restart
say maximised
'''
SHOWN, HIDDEN = ({'bar': state, 'dock': state} for state in ('shown', 'hidden'))


class BarFullScreenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_once()

    @classmethod
    def run_once(cls):
        if demo.available() < demo.FREE_NEEDED:
            raise unittest.SkipTest('needs 2 GB of memory free')
        with tempfile.TemporaryDirectory(prefix='bar-full-screen-', dir='/var/tmp') as folder, mock.patch.object(demo, 'WORK', Path(folder) / 'demo'):
            try:
                lock = demo.ready()
            except Refusal as why:
                raise unittest.SkipTest(str(why))
            with lock:
                out, _ = demo.sandbox(1920, 1080, 1, 3, STEPS, None)
            cls.said = {name: dict(zip(rest[::2], rest[1::2])) for name, *rest in map(str.split, (out / 'said').read_text().splitlines())}

    # A shell restarted under a film drew its bar over it until the film left full screen (1 Jan 2027)
    def test_a_shell_started_under_a_full_screen_window_leaves_it_alone(self):
        self.assertEqual(self.said['full'], HIDDEN)
        self.assertNotIn('shown', self.said['restarted'].values())

    def test_a_bar_reopened_over_it_shows(self):
        self.assertEqual(self.said['reopened'], {'bar': 'shown'})

    def test_they_come_on_another_workspace_and_go_again_with_the_window(self):
        self.assertEqual([self.said[when] for when in ('elsewhere', 'back', 'ended')], [SHOWN, HIDDEN, SHOWN])

    def test_a_maximised_window_leaves_them_in_sight(self):
        self.assertEqual(self.said['maximised'], SHOWN)


if __name__ == '__main__':
    unittest.main()
