"""The keyboard between a window and the bar (Super+U), in a real Hyprland of the test's own: the shell whole, in
bin/dots demo's sandbox (demo/sandbox.sh), out of the session's reach, with keys and a pointer of its own. Who has the
keyboard is the compositor's, so nothing offscreen can say it: here each letter typed either reaches the window or
doesn't. Skipped where the demo can't run (CI) or there is little memory.
Run with: python3 tests/run.py bar_keys_nested
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli import demo
from cli.dev import Refusal

TESTS = Path(__file__).resolve().parent
TRAY = [{'id': 'zzone', 'title': 'One', 'menu': [{'label': 'Open'}, {'label': 'Quit'}]}]
# say WHEN WHO CARDS: a letter typed until WHO gets it (the window, or the shell) with CARDS up, or for 6 seconds: a busy
# machine takes its time. What came of it is what is said
STEPS = f'''
cat > "$XDG_RUNTIME_DIR/fake_tray.py" <<'TRAY'
{(TESTS / 'fake_tray.py').read_text()}
TRAY
echo '{json.dumps(TRAY)}' > "$XDG_RUNTIME_DIR/items.json"
python3 "$XDG_RUNTIME_DIR/fake_tray.py" "$XDG_RUNTIME_DIR/items.json" "$out/tray.log" > "$out/fake.log" 2>&1 &
kitty --title typed bash -c "stty -icanon -echo; cat > $out/typed" > /dev/null 2>&1 &
until [ -e "$out/typed" ]; do sleep 0.1; done
sleep 1
key() {{ for name in "$@"; do echo "key $name" > "$pointer_in"; sleep 0.15; done; }}
press() {{ echo "click left" > "$pointer_in"; }}
lua() {{ hyprctl dispatch "$1" >> "$out/sandbox.log"; sleep 1; }}
cards() {{ hyprctl layers | grep -c quickshell:popupSwitch || true; }}
focused() {{ hyprctl monitors -j | python3 -c 'import json, sys; print(*(screen["name"] for screen in json.load(sys.stdin) if screen["focused"]))'; }}
bars() {{ # The screens whose bar has the keys: it is over everything there
    hyprctl layers -j | python3 -c '
import json, sys
print(*(name for name, screen in json.load(sys.stdin).items() if any(layer["namespace"] == "quickshell:bar" for layer in screen["levels"]["3"])))'
}}
until_is() {{ for _ in $(seq 40); do [ "$($1)" = "$2" ] && break; sleep 0.15; done; }}
say() {{
    for _ in $(seq 20); do
        was=$(stat -c %s "$out/typed")
        echo "type x" > "$pointer_in"; sleep 0.25
        to=shell; [ "$(stat -c %s "$out/typed")" -gt "$was" ] && to=window
        got="$to $(cards)"
        [ "$got" = "$2 $3" ] && break
    done
    echo "$1 $got" >> "$out/said"
}}
bar() {{ # The shortcut, until the bar has come over everything or gone back
    was=$(bars)
    echo "combo super+u" > "$pointer_in"
    for _ in $(seq 40); do sleep 0.1; [ "$(bars)" = "$was" ] || break; done
    sleep 0.3
}}
card() {{ key Right Right Return; until_is cards 1; sleep 0.3; }} # Music's, which has no field to type in
tray() {{ key End Left Left Left Left Left Left Down; sleep 1; }} # The one app's menu, or the list
say start window 0
bar; say bar shell 0; card; say card shell 1; key Escape; say pill shell 0; key Escape; say left window 0
bar; card; key Escape; until_is cards 0; key Escape; say left-at-once window 0
bar; bar; say again window 0
bar; card; bar; say again-in-a-card window 0
bar; point 900 600; say moved-over-the-window shell 0; press; say clicked-the-window window 0
bar; card; press; say clicked-outside-the-card window 0
park; point 1660 20; say hovered window 1 # The clock
bar; key Return; say hovered-then-opened shell 1; key Escape; sleep 0.5; key Escape; say hovered-then-left window 1
park; until_is cards 0
bar; tray; say tray-menu shell 0; key Escape; say tray-icon shell 0
key Down; sleep 1; key Down Return; say tray-picked window 0 # Under the shell's own Unpin
bar; tray; bar; say again-in-a-tray-menu window 0
bar; tray; key Return; sleep 1 # Unpin: the app goes to the list, whose arrow is now in its place
bar; tray; say tray-list shell 1; key Escape; say tray-arrow shell 0
key Down; until_is cards 1; sleep 0.5; key Right; sleep 1; key Down Return; say listed-picked window 0
bar; tray; bar; say again-in-the-tray-list window 0
bar; tray; key Right; sleep 1; key Return; sleep 1 # And pinned again
call bar toggleAutoHide; sleep 1
bar; say hidden shell 0; card; say hidden-card shell 1; key Escape; say hidden-pill shell 0; key Escape; say hidden-left window 0
call bar toggleAutoHide; sleep 0.5
call bar close; sleep 0.5; bar; say closed shell 0; key Escape; say closed-left window 0
lua 'hl.dsp.window.fullscreen({{ mode = "fullscreen", action = "toggle" }})'
bar; say full-screen shell 0; card; say full-screen-card shell 1; key Escape; until_is cards 0; key Escape; say full-screen-left window 0
lua 'hl.dsp.window.fullscreen({{ mode = "fullscreen", action = "toggle" }})'
bar; call osdVolume trigger; sleep 3; say volume-shown-and-gone shell 0; key Escape; say volume-left window 0
hyprctl output create headless SECOND >> "$out/sandbox.log"
until [ "$(hyprctl layers | grep -c "quickshell:bar,")" = 2 ]; do sleep 0.1; done
hyprctl eval 'hl.monitor({{ output = "SECOND", mode = "1920x1080@60", position = "1920x0", scale = 1 }})' >> "$out/sandbox.log"
sleep 1
for _ in 1 2; do
    echo "$(focused) $(bar; bars) $(card; key Escape; until_is cards 0; sleep 0.5; bars)" >> "$out/screens"
    tray; key Down Return; until_is bars ""
    lua 'hl.dsp.focus({{ monitor = "+1" }})' # An empty one
done
# A press on the clock of the other screen's bar: the pointer's 1920 points are now both screens
bar; point 1790 20; press; until_is cards 1; sleep 0.5
echo "$(bars) | $(cards) | $(key Escape; sleep 1; bars) | $(cards)" > "$out/other-screen"
'''


class BarKeysNestedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_once()

    @classmethod
    def run_once(cls):
        if demo.available() < demo.FREE_NEEDED:
            raise unittest.SkipTest('needs 2 GB of memory free')
        with tempfile.TemporaryDirectory(prefix='bar-keys-', dir='/var/tmp') as folder, mock.patch.object(demo, 'WORK', Path(folder) / 'demo'):
            try:
                lock = demo.ready()
            except Refusal as why:
                raise unittest.SkipTest(str(why))
            with lock:
                out, _ = demo.sandbox(1920, 1080, 1, 3, STEPS, None, timeout=240)
            cls.said = {when: (to, int(cards)) for when, to, cards in map(str.split, (out / 'said').read_text().splitlines())}
            cls.picked = [line for line in (out / 'tray.log').read_text().splitlines() if line != 'registered']
            cls.other_screen = (out / 'other-screen').read_text().split('|')
            cls.screens = [line.split() for line in (out / 'screens').read_text().splitlines()]  # The focused one, and the bars with the keys before and after a card

    def check(self, **expected):
        when = {name.replace('_', '-'): says for name, says in expected.items()}
        self.assertEqual({name: self.said.get(name) for name in when}, when)

    def test_the_keys_go_up_to_the_bar_into_a_card_and_back_to_the_window(self):
        self.check(start=('window', 0), bar=('shell', 0), card=('shell', 1), pill=('shell', 0), left=('window', 0),
                   left_at_once=('window', 0))

    def test_the_shortcut_again_gives_them_back(self):
        self.check(again=('window', 0), again_in_a_card=('window', 0), again_in_a_tray_menu=('window', 0),
                   again_in_the_tray_list=('window', 0))

    def test_a_panel_that_goes_by_itself_does_not_take_them(self):
        self.check(volume_shown_and_gone=('shell', 0), volume_left=('window', 0))

    def test_a_click_elsewhere_gives_them_back_and_a_moving_pointer_does_not(self):
        self.check(moved_over_the_window=('shell', 0), clicked_the_window=('window', 0), clicked_outside_the_card=('window', 0))

    def test_a_card_under_the_pointer_leaves_the_window_its_keys(self):
        self.check(hovered=('window', 1), hovered_then_opened=('shell', 1))
        self.assertEqual(self.said['hovered-then-left'][0], 'window')

    def test_a_hidden_bar_comes_out_for_them(self):
        self.check(hidden=('shell', 0), hidden_card=('shell', 1), hidden_pill=('shell', 0), hidden_left=('window', 0))

    def test_a_closed_bar_opens_for_them(self):
        self.check(closed=('shell', 0), closed_left=('window', 0))

    def test_a_tray_menu_takes_them_and_gives_them_back_to_its_icon(self):
        self.check(tray_menu=('shell', 0), tray_icon=('shell', 0), tray_picked=('window', 0))
        self.assertEqual(self.picked, ['clicked zzone Open'] * 4)

    def test_so_does_the_tray_list(self):
        self.check(tray_list=('shell', 1), tray_arrow=('shell', 0), listed_picked=('window', 0))

    def test_the_bar_of_the_focused_screen_takes_them(self):
        self.assertEqual([bars for _, *bars in self.screens], [[focused, focused] for focused, *_ in self.screens])
        self.assertEqual(len({focused for focused, *_ in self.screens}), 2)

    def test_a_press_on_another_screens_bar_takes_them_off_this_one(self):
        self.assertEqual([part.strip() for part in self.other_screen], ['', '1', '', '0'])

    def test_over_a_full_screen_window(self):
        self.check(full_screen=('shell', 0), full_screen_card=('shell', 1), full_screen_left=('window', 0))


if __name__ == '__main__':
    unittest.main()
