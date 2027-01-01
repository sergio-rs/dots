"""Layouts of windows opened in a real Hyprland (tests/nested_hyprland.py: one of the test's own, out of the session's
reach), on a screen of 1920x1080 and one of 2560x1440: each window in its place, on an empty workspace and on one with
windows, what is open brought there and only the rest started, and a layout saved before the ready-made ones as it was.
The editor, the browser and the rest are stand-ins, kitty windows of a class of their own. Skipped where there is no
Hyprland (CI) or little memory. Its rules one by one: test_hyprlayout.py.
Run with: python3 tests/run.py hyprlayout_nested
"""
import functools
import json
import shutil
import unittest
from pathlib import Path

import nested_hyprland
from bar_fakes import FAKE_SECRET_TOOL
from fake_jellyfin import KEY, WINDOWED

APPS = {'demo-editor': 'Editor', 'demo-browser': 'Browser'}
STAND_IN = '#!/bin/sh\nexec kitty --class {0} --title "{1}" sleep 1000\n'
ENTRY = '[Desktop Entry]\nType=Application\nName={1}\nIcon={0}\nExec={0} %U\n'
OLD = {'name': 'old', 'saved': '2026-01-01 10:00', 'workspace': 1, 'slots': 3, 'tree': {
    'split': 'v', 'ratio': 1.4, 'a': {'class': 'mpv', 'title': 'clip', 'cmd': ['mpv', '--', 'clip.mp4'], 'cwd': None, 'slot': 1},
    'b': {'split': 'h', 'ratio': 0.8, 'a': {'class': 'demo-editor', 'title': 'Editor', 'cmd': ['demo-editor'], 'cwd': '/', 'slot': 2},
          'b': {'class': 'hyprlayout-slot', 'title': 'Slot 3/3', 'cmd': None, 'cwd': None, 'slot': 3}}}}
FILES = {
    '.config/hypr/before.lua': 'hl.env("PATH", HOME .. "/bin:/usr/bin:/bin")\n',
    '.config/hypr/workspaces.lua': 'require("hyprland.rules")\n',  # an app that was maximized doesn't start so
    '.config/hypr/local/variables.lua': 'terminal = "kitty"\nbrowser = "demo-browser"\ncodeEditor = "not-here || demo-editor"\n',
    '.config/illogical-impulse/fork.json': json.dumps({'layouts': {'serverCommand': 'echo all well'}}),
    '.config/hyprlayout/old.json': json.dumps(OLD),
    **{f'bin/{name}': STAND_IN.format(name, title) for name, title in APPS.items()},
    **{f'.local/share/applications/{name}.desktop': ENTRY.format(name, title) for name, title in APPS.items()},
    'bin/demo-slow': '#!/bin/sh\nsleep 2\nexec kitty --class demo-slow sleep 1000\n',
    'bin/demo-wrapper': '#!/bin/sh\nsleep 0.6\nkitty -1 --class real-pen sleep 1000\n',
    'bin/btop': '#!/bin/sh\nexec sleep 1000\n', 'bin/cava': '#!/bin/sh\nexec sleep 1000\n',
    'bin/qs': '#!/bin/sh\nexit 1\n',  # No shell to ask, so it asks fuzzel, which answers with the next line of ~/answers
    'bin/fuzzel': '#!/bin/sh\ngrep -F "$(head -1 "$HOME/answers")"\nsed -i 1d "$HOME/answers"\n',
    'bin/notify-send': '#!/bin/sh\necho "$*" >> "$HOME/said"\n',
}
SCREENS = {'FHD': (1920, 1080), 'QHD': (2560, 1440)}
# In the sandbox: `layout(...)` runs the script, `look(...)` gives each window's class, address and place on the
# workspace in view, as parts of its screen, `away()` the rest
START = r'''
import json, os, signal, subprocess
from pathlib import Path
for path in (Path.home() / "bin").iterdir():
    path.chmod(0o755)
os.environ["PATH"] = f"{Path.home()}/bin:" + os.environ["PATH"]
SCRIPT = Path.home() / ".config/hypr/hyprland/scripts/hyprlayout.py"
CLIP = str(Path.home() / "clip.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=d=30:s=640x360:r=10", CLIP])
old = Path.home() / ".config/hyprlayout/old.json"
old.write_text(old.read_text().replace("clip.mp4", CLIP))
said = Path.home() / "said"
h.pause = 0.15
def layout(*words):
    run = subprocess.run(["python3", str(SCRIPT), *words], capture_output=True, text=True)
    h.settle()
    return json.loads(run.stdout) if words[0] == "layouts" else [run.returncode, run.stderr]
def screen():
    return next(m for m in h.ask("monitors") if m["focused"])
def seen(by="class"):
    m = screen()
    return {c[by]: {"address": c["address"], "title": c["title"], "box": [(c["at"][0] - m["x"]) / m["width"], (c["at"][1] - m["y"]) / m["height"],
                         c["size"][0] / m["width"], c["size"][1] / m["height"]]}
            for c in h.ask("clients") if c["workspace"].get("id") == m["activeWorkspace"]["id"] and not c["floating"]}
def away():
    here = screen()["activeWorkspace"]["id"]
    return {c["class"]: [c["workspace"].get("id"), c["at"] + c["size"]] for c in h.ask("clients") if c["workspace"].get("id") != here}
def window(cls):
    subprocess.Popen(["kitty", "--class", cls, "--title", cls, "sleep", "1000"])
    h.until(lambda: any(c["class"] == cls for c in h.ask("clients")))
    h.settle()
def close(*classes):
    for c in h.ask("clients"):
        if not classes or c["class"] in classes:
            os.kill(c["pid"], signal.SIGTERM)
    h.until(lambda: not [c for c in h.ask("clients") if not classes or c["class"] in classes])
    h.settle()
def later(seconds, *command):
    subprocess.Popen(["sh", "-c", 'sleep $0; exec "$@"', str(seconds), *command])
def go(n):
    """To this screen's workspace n."""
    first = {"FHD": 11, "QHD": 21}[NAME]
    h.do("hl.dsp.focus({ workspace = %d })" % (first + n - 1))
def on_each_screen(steps):
    """What the steps saw on each screen."""
    global NAME
    found = {}
    for NAME, (wide, high) in SCREENS.items():
        h.ctl("eval", 'hl.monitor({ output = "%s", mode = "%dx%d@60", position = "auto", scale = 1 })' % (NAME, wide, high))
        h.plug(NAME)
    for NAME in SCREENS:
        h.look(NAME)
        go(1)
        said.write_text("")
        found[NAME] = steps()
        found[NAME]["said"] = said.read_text()
        close()
    return found
'''


def each_screen(test):
    """Run TEST with what was seen on each screen."""
    @functools.wraps(test)
    def run(self):
        for screen, seen in self.seen.items():
            with self.subTest(screen=screen):
                test(self, seen)
    return run


def kept(windows):
    """Which windows they are and where, without the titles, which their programs change."""
    return {name: (w['address'], w['box']) for name, w in windows.items()}


class Nested(unittest.TestCase):
    STEPS = ''
    FILES = FILES

    @classmethod
    def setUpClass(cls):
        why = nested_hyprland.missing() or next((f'needs {name}' for name in ('mpv', 'ffmpeg') if not shutil.which(name)), '')
        if why:
            raise unittest.SkipTest(why)
        cls.run_once()

    @classmethod
    def run_once(cls):
        cls.seen = nested_hyprland.run(f'SCREENS = {SCREENS!r}\n{START}\ndef steps():\n{cls.STEPS}\nanswer(on_each_screen(steps))', files=cls.FILES)

    def assertPlaces(self, windows, places, delta=0.016):
        """Each window in its part of the screen, but for the gaps around it, and no other window there."""
        self.assertEqual(sorted(windows), sorted(places))
        for name, (x, y, w, h) in places.items():
            for got, want in zip(windows[name]['box'], (x, y, w, h)):
                self.assertAlmostEqual(got, want, delta=delta, msg=f'{name}: {windows[name]["box"]}, not {places[name]}')


WORK = {'demo-editor': (0, 0, .6, 1), 'demo-browser': (.6, 0, .4, .5), 'kitty': (.6, .5, .4, .5)}


class WorkTest(Nested):
    STEPS = '''
    at = {"ran": [layout("open", "ready:work")], "empty workspace": seen()}
    at["ran"].append(layout("open", "ready:work"))
    at["again"] = seen()
    close("demo-editor")
    at["ran"].append(layout("open", "ready:work"))
    at["editor back"] = seen()
    close("kitty")
    go(3)
    for cls in ("chat", "notes", "music"):
        window(cls)
    at["theirs"] = {cls: w["box"] for cls, w in seen().items()}
    at["told"] = layout("layouts", "ready:work")
    at["untouched"] = sorted(seen())
    at["ran"].append(layout("open", "ready:work"))
    at["with windows"] = seen()
    go(4)
    at["others"] = {cls: w["box"] for cls, w in seen().items()}
    return at
'''

    @each_screen
    def test_it_opens_on_an_empty_workspace(self, seen):
        self.assertEqual(seen['ran'], [[0, '']] * 4)
        self.assertPlaces(seen['empty workspace'], WORK)

    @each_screen
    def test_opened_again_it_changes_nothing(self, seen):
        self.assertEqual(kept(seen['again']), kept(seen['empty workspace']))

    @each_screen
    def test_a_window_that_closed_starts_in_its_place_and_the_others_stay(self, seen):
        self.assertPlaces(seen['editor back'], WORK)
        for name in ('demo-browser', 'kitty'):
            self.assertEqual(seen['editor back'][name]['address'], seen['again'][name]['address'])

    @each_screen
    def test_on_a_workspace_with_windows_it_brings_what_is_open_and_starts_the_rest(self, seen):
        self.assertPlaces(seen['with windows'], WORK)
        for name in ('demo-editor', 'demo-browser'):
            self.assertEqual(seen['with windows'][name]['address'], seen['editor back'][name]['address'])

    @each_screen
    def test_the_windows_that_were_there_go_together_as_they_were(self, seen):
        self.assertEqual(seen['others'], seen['theirs'])

    @each_screen
    def test_the_chooser_is_told_beforehand(self, seen):
        layout, = seen['told']['layouts']
        self.assertEqual([(s['role'], s['name'], s['does'], s['from']) for s in layout['slots']],
                         [('editor', 'Editor', 'moves', 1), ('browser', 'Browser', 'moves', 1), ('terminal', 'kitty', 'starts', None)])
        self.assertEqual(layout['others'], {'windows': 3, 'to': 4})
        self.assertEqual(seen['untouched'], ['chat', 'music', 'notes'])


class OthersTest(Nested):
    STEPS = '''
    at = {}
    films = json.dumps({"1": {"kind": "film", "files": [CLIP]}})
    at["ran"] = [layout("open", "ready:film", "--fill", films)]
    at["film"] = seen()
    at["ran"].append(layout("open", "ready:film"))
    at["film again"] = seen()
    close("mpv")
    other = str(Path.home() / "other.mp4")
    Path(other).write_bytes(Path(CLIP).read_bytes())
    subprocess.Popen(["mpv", "--really-quiet", "--loop-file=inf", "--", other, CLIP])
    h.until(lambda: "other.mp4 - mpv" in [c["title"] for c in h.ask("clients")])
    h.settle()
    at["ran"].append(layout("open", "ready:film", "--fill", films))
    at["playlist"] = [sorted(c["title"] for c in h.ask("clients") if c["class"] == "mpv"), seen()["mpv"]["title"]]
    at["ran"].append(layout("open", "ready:film", "--fill", json.dumps({"1": {"kind": "film", "files": [other]}})))
    at["playing"] = seen("title")
    close("mpv")
    go(2)
    window("chat")
    h.do('hl.dsp.window.float({ action = "enable" })')
    go(3)
    window("notes")
    h.do('hl.dsp.window.fullscreen()')
    at["ran"].append(layout("open", "ready:halves"))
    at["halves"] = seen()
    go(5)
    at["ran"].append(layout("open", "ready:monitor"))
    at["monitor"] = seen()
    at["ran"].append(layout("open", "ready:monitor"))
    at["monitor again"] = seen()
    fork = Path.home() / ".config/illogical-impulse/fork.json"
    settings = fork.read_text()
    fork.write_text("{}")
    go(6)
    at["ran"].append(layout("open", "ready:monitor"))
    at["no server"] = seen()
    fork.write_text(settings)
    return at
'''

    @each_screen
    def test_film(self, seen):
        self.assertEqual(seen['ran'], [[0, '']] * 8)
        self.assertPlaces(seen['film'], {'mpv': (0, 0, .75, 1), 'demo-browser': (.75, 0, .25, 1)})
        self.assertEqual(seen['film']['mpv']['title'], 'clip.mp4 - mpv')
        self.assertEqual(kept(seen['film again']), kept(seen['film']))

    @each_screen
    def test_a_film_later_in_an_open_playlist_opens_and_the_one_it_plays_moves(self, seen):
        self.assertEqual(seen['playlist'], [['clip.mp4 - mpv', 'other.mp4 - mpv'], 'clip.mp4 - mpv'])
        self.assertPlaces(seen['playing'], {'other.mp4 - mpv': (0, 0, .75, 1), 'Browser': (.75, 0, .25, 1)})

    @each_screen
    def test_halves_has_the_last_two_windows_floating_or_full_screen(self, seen):
        self.assertPlaces(seen['halves'], {'notes': (0, 0, .5, 1), 'chat': (.5, 0, .5, 1)})

    @each_screen
    def test_monitor(self, seen):
        self.assertPlaces(seen['monitor'], {'btop': (0, 0, .5, .6), 'hyprlayout-server': (.5, 0, .5, .6), 'cava': (0, .6, 1, .4)})
        self.assertEqual(kept(seen['monitor again']), kept(seen['monitor']))

    @each_screen
    def test_monitor_without_a_server_command_leaves_its_place_out(self, seen):
        self.assertPlaces(seen['no server'], {'btop': (0, 0, 1, .6), 'cava': (0, .6, 1, .4)})


SHELL = '.config/quickshell/ii'


class JellyfinTest(Nested):
    """Jellyfin's films, from a server of the test's own and played by a stand-in for its player: one window for all it
    plays, a second and a half late."""
    FILES = {**FILES, 'bin/jellyfin-mpv-shim': WINDOWED, 'bin/secret-tool': FAKE_SECRET_TOOL.replace('{folder}', '$HOME/secrets'), 'secrets/jellyfin': KEY,
             **{f'fakes/{name}.py': Path(__file__).with_name(f'{name}.py').read_text() for name in ('bar_fakes', 'fake_jellyfin')},
             **{f'{SHELL}/scripts/{name}.py': (nested_hyprland.ROOT / f'dots/{SHELL}/scripts/{name}.py').read_text()
                for name in ('homeserver/homeserver', 'homeserver/library', 'homeserver/jellyfin_player', 'music/dj')},
             f'dots/{SHELL}/services/ResourceUsage.qml': (nested_hyprland.ROOT / f'dots/{SHELL}/services/ResourceUsage.qml').read_text()}  # bar_fakes reads it
    STEPS = '''
    import sys
    sys.path.insert(0, str(Path.home() / "fakes"))
    from bar_fakes import JsonServer
    from fake_jellyfin import Jellyfin
    fake = Jellyfin()
    server = JsonServer(fake)
    (Path.home() / ".config/illogical-impulse/fork.json").write_text(json.dumps({"bar": {"jellyfin": {"url": server.url}}}))
    def film(item, title, **more):
        return {"kind": "film", "item": item, "title": title, **more}
    at = {"ran": [layout("open", "ready:film", "--fill", json.dumps({"1": film("film", "Night Train")}))]}
    at["opened"] = seen()
    at["ran"].append(layout("open", "ready:film"))  # The last film, which is there
    at["again"], at["told once"] = seen(), len(fake.commands)
    window("notes")
    at["to save"] = seen()
    at["ran"].append(layout("save", "day", "--replace"))
    go(2)
    window("chat")
    at["ran"].append(layout("open", "ready:film", "--fill", json.dumps({"1": film("show", "Nightly Show", series=True)})))
    at["another"], at["played"] = seen(), [item for _, item, _ in fake.commands]
    at["last"] = json.loads((Path.home() / ".config/hyprlayout/.state.json").read_text())["last_film"]
    close()
    go(3)
    at["ran"].append(layout("open", "ready:film"))  # Closed, and the player still there: the last one again
    at["reopened"] = seen()
    close()
    go(4)
    at["ran"].append(layout("open", "saved:day"))
    at["saved"] = seen()
    close()
    subprocess.run(["pkill", "-f", "jellyfin-mpv-shim --config"])
    fake.session = None
    at["said before"] = said.read_text()
    go(5)
    said.write_text("")
    layout("open", "ready:film", "--fill", json.dumps({"1": film("removed", "Lost Ferry")}))
    at["gone"], at["gone said"] = seen(), said.read_text()
    at["last then"] = json.loads((Path.home() / ".config/hyprlayout/.state.json").read_text())["last_film"]
    server.close()
    go(6)
    said.write_text("")
    layout("open", "ready:film", "--fill", json.dumps({"1": film("film", "Night Train")}))
    at["down"], at["down said"] = seen(), said.read_text()
    return at
'''
    PLAYER = 'com.github.iwalton3.jellyfin-mpv-shim'
    FILM = {PLAYER: (0, 0, .75, 1), 'demo-browser': (.75, 0, .25, 1)}

    @each_screen
    def test_the_players_window_takes_its_place_though_it_comes_late(self, seen):
        self.assertEqual([code for code, _ in seen['ran']], [0] * 6, seen['ran'])
        self.assertPlaces(seen['opened'], self.FILM)
        self.assertEqual(seen['opened'][self.PLAYER]['title'], 'Night Train (1977) - Jellyfin MPV Shim')

    @each_screen
    def test_opened_again_it_goes_on_with_what_it_plays(self, seen):
        self.assertEqual((kept(seen['again']), seen['told once']), (kept(seen['opened']), 1))

    @each_screen
    def test_its_one_window_moves_and_plays_the_other_film(self, seen):
        self.assertPlaces(seen['another'], self.FILM)
        self.assertEqual(seen['another'][self.PLAYER]['address'], seen['opened'][self.PLAYER]['address'])
        self.assertEqual(seen['another'][self.PLAYER]['title'], 'Nightly Show - s1e02 - Two - Jellyfin MPV Shim')
        self.assertEqual((seen['played'], seen['last']), (['film', 'ep2'], {'item': 'show', 'title': 'Nightly Show', 'series': True}))

    @each_screen
    def test_closed_or_saved_it_opens_another_day(self, seen):
        self.assertPlaces(seen['reopened'], self.FILM)
        self.assertEqual(seen['reopened'][self.PLAYER]['title'], 'Nightly Show - s1e02 - Two - Jellyfin MPV Shim')
        self.assertPlaces(seen['saved'], {name: w['box'] for name, w in seen['to save'].items()})
        self.assertEqual(seen['saved'][self.PLAYER]['title'], 'Night Train (1977) - Jellyfin MPV Shim')
        self.assertEqual(seen['said before'], '')

    @each_screen
    def test_what_is_gone_or_down_leaves_its_place_out_and_says_why(self, seen):
        for step in ('gone', 'down'):
            self.assertPlaces(seen[step], {'demo-browser': (0, 0, 1, 1)})
        self.assertIn("Couldn't play Lost Ferry it isn't in Jellyfin any more", seen['gone said'])
        self.assertRegex(seen['down said'], "Couldn't play Night Train no answer from 127.0.0.1")
        self.assertEqual(seen['last then'], [], 'the bare layout asks, rather than fail each time')
        self.assertNotIn(KEY, seen['gone said'] + seen['down said'])


class OddWindowsTest(Nested):
    STEPS = '''
    window("lost")
    h.do('hl.dsp.window.move({ workspace = "special:hyprlayout", follow = false })')
    at = {"ran": [layout("open", "ready:halves")]}
    at["lost"] = sorted(seen())
    close()
    subprocess.Popen(["demo-browser"])
    h.until(lambda: "Browser" in h.windows())
    h.settle()
    h.do("hl.dsp.group.toggle()")
    window("tab")
    go(2)
    window("chat")
    window("float")
    h.do('hl.dsp.window.float({ action = "enable" })')
    at["ran"].append(layout("open", "ready:work"))
    at["group"] = seen()
    at["in front"] = next(c["visible"] for c in h.ask("clients") if c["class"] == "demo-browser")
    at["away"] = sorted(away())
    return at
'''

    @each_screen
    def test_a_window_an_interrupted_run_left_out_of_sight_comes_back(self, seen):
        self.assertEqual(seen['ran'], [[0, '']] * 2)
        self.assertEqual(seen['lost'], ['lost'])

    @each_screen
    def test_a_group_of_tabs_takes_one_place_with_the_app_in_front(self, seen):
        self.assertPlaces(seen['group'], {**WORK, 'tab': WORK['demo-browser']}, delta=0.03)  # Its tabs are above
        self.assertTrue(seen['in front'])

    @each_screen
    def test_a_floating_window_goes_with_the_tiled_ones(self, seen):
        self.assertEqual(seen['away'], ['chat', 'float'])


class ArrivalsTest(Nested):
    """What opens while a layout waits for its app, and apps whose window isn't of the process started."""
    STEPS = '''
    at = {"ran": []}
    def editor(command):
        h.ctl("eval", "codeEditor = '%s'" % command)
    editor("demo-slow")
    later(1, "kitty", "--class", "chat", "sleep", "1000")
    at["ran"].append(layout("open", "ready:work"))
    at["slow"] = seen()
    close()
    go(2)
    subprocess.Popen(["kitty", "-1", "--class", "first", "sleep", "1000"])
    h.until(lambda: any(c["class"] == "first" for c in h.ask("clients")))
    go(3)
    editor("demo-wrapper")  # No .desktop file, and it hands over to the kitty above
    later(0.3, "kitty", "--class", "chat", "sleep", "1000")
    at["ran"].append(layout("open", "ready:work"))
    at["handed over"] = seen()
    close()
    editor("not-here || demo-editor")
    return at
'''

    @each_screen
    def test_a_window_opened_while_an_app_starts_isnt_taken_for_it(self, seen):
        self.assertEqual(seen['ran'], [[0, '']] * 2)
        self.assertEqual(sorted(seen['slow']), ['chat', 'demo-browser', 'demo-slow', 'kitty'])
        self.assertInOrder(seen['slow'], 'demo-slow')

    @each_screen
    def test_a_wrapper_that_hands_over_to_a_running_app_fills_its_slot(self, seen):
        self.assertEqual(sorted(seen['handed over']), ['chat', 'demo-browser', 'kitty', 'real-pen'])
        self.assertInOrder(seen['handed over'], 'real-pen')

    def assertInOrder(self, windows, editor):
        """Work's shape, in what room the other window leaves it."""
        x, y, w, h = windows[editor]['box']
        bx, by, bw, bh = windows['demo-browser']['box']
        tx, ty, tw, th = windows['kitty']['box']
        self.assertLess(x + w, bx + .01)
        self.assertAlmostEqual(bx, tx, delta=.016)
        self.assertLess(by + bh, ty + .01)
        self.assertAlmostEqual(w / (w + bw), .6, delta=.03)
        self.assertAlmostEqual(h, bh + th, delta=.03)


class LeftTest(Nested):
    """A layout left while an app that opens no window is waited for in its lower half: for another workspace of its
    screen and for the other screen, with the focus there on one window and the pointer over its neighbour."""
    STEPS = '''
    (Path.home() / ".config/hyprlayout/two.json").write_text(json.dumps({"name": "two", "saved": "x", "slots": 2, "tree": {"split": "h", "ratio": 1.0,
        "a": {"slot": 1, "class": "demo-editor", "title": "Editor", "cmd": ["demo-editor"], "cwd": "/"},
        "b": {"slot": 2, "class": "never", "title": "", "cmd": ["sleep", "1000"], "cwd": "/"}}}))
    at = {}
    for to, other in {"its screen": {"FHD": 12, "QHD": 22}[NAME], "the other": {"FHD": 21, "QHD": 11}[NAME]}.items():
        h.do("hl.dsp.focus({ workspace = %d })" % other)
        window("mine")
        window("beside")
        x, y = next([c["at"][0] + 40, c["at"][1] + 50] for c in h.ask("clients") if c["class"] == "beside")
        go(1)
        leave = """hl.dispatch(hl.dsp.focus({ workspace = %d })) hl.dispatch(hl.dsp.cursor.move({ x = %d, y = %d })) hl.config({ cursor = { no_warps = true } })
            hl.dispatch(hl.dsp.focus({ window = "class:mine" })) hl.config({ cursor = { no_warps = false } })""" % (other, x, y)
        later(0, "sh", "-c", "until hyprctl clients | grep -q 'class: demo-editor'; do sleep 0.1; done; sleep 1.5; hyprctl eval \\"$0\\"", leave)
        was = {"workspace": other, "window": "mine", "pointer": [x, y], "no warps": False}
        at[to] = {"ran": layout("load", "two", "--saved")[0], "was": was}
        pointer = h.ask("cursorpos")
        at[to]["is"] = {"workspace": screen()["activeWorkspace"]["id"], "window": h.ask("activewindow")["class"], "pointer": [pointer["x"], pointer["y"]],
                        "no warps": "bool: true" in h.ctl("getoption", "cursor:no_warps")}
        go(1)
        window("next")
        at[to]["next"] = seen()
        close()
    return at
'''

    @each_screen
    def test_the_user_stays_where_they_went(self, seen):
        self.assertEqual(seen['said'].count('Left workspace'), 2)
        for to in ('its screen', 'the other'):
            self.assertEqual((seen[to]['ran'], seen[to]['is']), (1, seen[to]['was']), to)

    @each_screen
    def test_the_next_window_opens_where_any_other_would(self, seen):
        for to in ('its screen', 'the other'):
            self.assertPlaces(seen[to]['next'], {'demo-editor': (0, 0, .5, 1), 'next': (.5, 0, .5, 1)})


class CommandsTest(Nested):
    """Saved windows of one app that run different commands."""
    STEPS = '''
    at = {}
    def terminal(n, title, *runs):
        return {"slot": n, "class": "kitty", "title": title, "cmd": ["kitty", "--title", title, *runs], "cwd": "/"}
    (Path.home() / ".config/hyprlayout/two.json").write_text(json.dumps({"name": "two", "saved": "x", "slots": 2, "tree": {
        "split": "v", "ratio": 1.0, "a": terminal(1, "Logs", "btop"), "b": terminal(2, "Shell")}}))
    subprocess.Popen(["kitty", "--title", "Shell"])
    h.until(lambda: "Shell" in h.windows())
    shell = next(c["address"] for c in h.ask("clients"))
    go(2)
    at["ran"] = [layout("load", "two", "--saved")]
    at["first"] = seen("title")
    at["shell stayed"] = at["first"].get("Shell", {}).get("address") == shell
    at["ran"].append(layout("load", "two", "--saved"))
    at["again"] = seen("title")
    at["count"] = len(h.ask("clients"))
    return at
'''

    @each_screen
    def test_each_slot_has_its_own_command(self, seen):
        self.assertPlaces(seen['first'], {'Logs': (0, 0, .5, 1), 'Shell': (.5, 0, .5, 1)})
        self.assertTrue(seen['shell stayed'])
        self.assertEqual(kept(seen['again']), kept(seen['first']))
        self.assertEqual(seen['count'], 2)


class SavedTest(Nested):
    STEPS = '''
    at = {"ran": [layout("load", "old", "--saved")], "old": seen()}
    go(2)
    window("chat")
    at["ran"].append(layout("load", "old", "--empty"))
    at["there"] = [c["title"] for c in h.ask("clients") if c["workspace"].get("id") == screen()["activeWorkspace"]["id"]]
    close()
    go(1)
    at["ran"] += [layout("keep", "ready:work", "mine", "--fill", '{"3": {"kind": "app", "app": "demo-editor"}, "1": {"kind": "recent"}}', "--replace")]
    window("notes")
    at["ran"] += [layout("open", "saved:mine")]
    at["mine"] = seen()
    close()
    # Its menu, slot by slot: the editor is open elsewhere, the rest starts
    layout("keep", "ready:work", "whole", "--replace")
    go(4)
    subprocess.Popen(["demo-editor"])
    h.until(lambda: "Editor" in h.windows())
    go(5)
    (Path.home() / "answers").write_text("Ask slot by slot\\nSaved: Editor\\nFill the rest with saved\\n")
    at["ran"] += [layout("load", "whole")]
    at["slot by slot"] = seen()
    close()
    # An app that a rule floats takes no slot, and goes on running
    (Path.home() / ".config/hyprlayout/mixer.json").write_text(json.dumps({"name": "mixer", "saved": "x", "slots": 1, "tree": {
        "slot": 1, "class": "pavucontrol", "title": "Mixer", "cmd": ["kitty", "--class", "pavucontrol", "--title", "Mixer", "sleep", "1000"]}}))
    (Path.home() / "answers").write_text("Ask slot by slot\\nSaved: \\n")
    layout("load", "mixer")
    at["floated"] = sorted([c["class"], c["floating"]] for c in h.ask("clients"))
    return at
'''

    @each_screen
    def test_a_layout_saved_in_the_old_format_opens_as_it_was(self, seen):
        self.assertEqual([code for code, _ in seen['ran']], [0] * 5)
        slots = {w['title']: w for w in seen['old'].values() if w['title'].startswith('Slot')}
        self.assertEqual(list(slots), ['Slot 3/3 · old'])
        self.assertPlaces({'demo-editor': seen['old']['demo-editor']}, {'demo-editor': (.7, 0, .3, .4)})

    @each_screen
    def test_empty_slots_open_where_there_was_a_window(self, seen):
        self.assertEqual(sorted(seen['there']), ['Slot 1/3 · old', 'Slot 2/3 · old', 'Slot 3/3 · old'])

    @each_screen
    def test_a_kept_layout_can_be_filled_slot_by_slot(self, seen):
        self.assertPlaces(seen['slot by slot'], WORK)

    @each_screen
    def test_an_app_that_floats_leaves_the_slot_and_is_left_open(self, seen):
        self.assertEqual(seen['floated'], [['hyprlayout-slot', False], ['pavucontrol', True]])
        self.assertEqual(seen['said'].split('Layout ')[1:], ['Slot 1: pavucontrol opened floating, leaving the slot as is\n'])

    @each_screen
    def test_a_layout_kept_with_other_contents_opens_with_them(self, seen):
        self.assertPlaces(seen['mine'], {'notes': (0, 0, .6, 1), 'demo-browser': (.6, 0, .4, .5), 'demo-editor': (.6, .5, .4, .5)})


if __name__ == '__main__':
    unittest.main()
