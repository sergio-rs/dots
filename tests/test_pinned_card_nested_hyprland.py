"""The left sidebar opened while a bar card is pinned with the pointer on it, in a real Hyprland of the test's own: the
shell whole, in bin/dots demo's sandbox (demo/sandbox.sh), out of the session's reach. Which window has the focus, and
when Hyprland ends a focus grab, is the compositor's, so nothing offscreen can say it. Skipped where the demo can't run
(CI) or there is little memory.
Run with: python3 tests/run.py pinned_card
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli import demo
from cli.dev import Refusal

CARDS = ('clock', 'weather', 'github')  # As every card's window is the same PopupFrame, three say it for all
# Where the middle of the card, or of the first of a type in it, is: from the shell's own list of what it shows and
# Hyprland's of its layers
MIDDLE = '''
import json, subprocess, sys
def ask(*words):
    return json.loads(subprocess.run(words, capture_output=True, text=True).stdout)
x, y, width, height = ask("qs", "-c", "ii", "ipc", "call", "demo", "hits", sys.argv[1])[0]["rect"]
card = next(layer for monitor in ask("hyprctl", "layers", "-j").values() for level in monitor["levels"].values()
            for layer in level if layer["namespace"] == "quickshell:popupSwitch")
print(card["x"] + x + width // 2, card["y"] + y + height // 2)
'''
STEPS = f'''
sidebar() {{ hyprctl layers | grep -q quickshell:sidebarLeft && echo open || echo shut; }}
for card in {' '.join(CARDS)} row; do
    if [ $card = row ]; then call demo card github; else call demo card $card; fi
    sleep 0.9
    if [ $card = row ]; then # The GitHub card's own way to the sidebar
        point $(python3 -c '{MIDDLE}' GithubPrRow)
        sleep 0.4
        echo "click left" > "$pointer_in"
    else
        point $(python3 -c '{MIDDLE}' popupBackground)
        sleep 0.4
        call sidebarLeft open
    fi
    sleep 1.5
    after=$(sidebar)
    point $((layout_w - 60)) $((layout_h - 60))
    echo "click left" > "$pointer_in"
    sleep 1
    echo "$card $after $(sidebar)" >> "$out/said"
    back
    park
done
'''


class PinnedCardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_once()

    @classmethod
    def run_once(cls):
        if demo.available() < demo.FREE_NEEDED:
            raise unittest.SkipTest('needs 2 GB of memory free')
        with tempfile.TemporaryDirectory(prefix='pinned-card-', dir='/var/tmp') as folder, mock.patch.object(demo, 'WORK', Path(folder) / 'demo'):
            try:
                lock = demo.ready()
            except Refusal as why:
                raise unittest.SkipTest(str(why))
            with lock:
                out, _ = demo.sandbox(1920, 1080, 1, 3, STEPS, None)
            cls.said = {card: rest for card, *rest in map(str.split, (out / 'said').read_text().splitlines())}

    # As the card's window went, Hyprland ended the sidebar's focus grab, which reads as a click outside (25 Dec 2026)
    def test_the_sidebar_stays_open_as_the_card_under_the_pointer_goes(self):
        self.assertEqual({card: after for card, (after, _) in self.said.items()}, dict.fromkeys((*CARDS, 'row'), 'open'))

    def test_a_click_outside_still_closes_it(self):
        self.assertEqual({card: clicked for card, (_, clicked) in self.said.items()}, dict.fromkeys((*CARDS, 'row'), 'shut'))


if __name__ == '__main__':
    unittest.main()
