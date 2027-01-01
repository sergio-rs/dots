#!/usr/bin/env python3
"""The layouts of windows in the launcher, on Super+O (services/WindowLayouts.qml, modules/ii/overview/LayoutChooser.qml):
what each tile and the line under them say, the keys, a click, the page that changes what goes in a slot, saving, replacing,
renaming and deleting. In isolated, offscreen Quickshell, with the real hyprlayout.py on layouts of the test's own and a
stand-in for hyprctl; what would work on the windows (open, load, fill, resume) is only written down.
Run with: python3 tests/run.py launcher_layouts
"""
import json
import os
import shutil
import time
import unittest
import urllib.parse
from unittest import mock

from bar_fakes import JsonServer, install_secret_tool
from fake_jellyfin import ITEMS, KEY, Jellyfin
from shell_harness import SOURCE
from test_launcher_rows_qml import LauncherHarness

SCRIPT = SOURCE.parents[1] / 'hypr/hyprland/scripts/hyprlayout.py'
WRAPPER = f'''#!/usr/bin/env python3
import json, os, sys, time
with open(os.environ["FAKES"] + "/asked", "a+") as asked:
    asked.write(json.dumps(sys.argv[1:]) + "\\n")
    asked.seek(0)
    times = sum(json.loads(line)[0] == sys.argv[1] for line in asked)
slow = json.loads(os.environ["SLOW"]).get(f"{{sys.argv[1]}} {{times}}", 0)
time.sleep(abs(slow))
if slow < 0:
    sys.exit(1)
if sys.argv[1] not in ("open", "load", "fill", "resume"):
    os.execv(sys.executable, [sys.executable, "{SCRIPT}", *sys.argv[1:]])
'''
HYPRCTL = '''#!/usr/bin/env python3
import json, os, re, sys
if sys.argv[1] == "eval":  # The default apps, as Hyprland's config has them
    apps = {"codeEditor": "pen", "browser": "web", "terminal": "kitty"}
    path = re.search(r'io.open\\("([^"]+)', sys.argv[2])[1]
    open(path, "w").write("".join(apps.get(name, "") + "\\0" for name in re.findall(r"tostring\\((\\w+) or", sys.argv[2])))
    print("ok")
else:
    print(json.dumps(json.load(open(os.environ["FAKES"] + "/hyprland.json"))[sys.argv[2]]))
'''
APPS = {'pen': ('Pen', 'accessories-text-editor'), 'web': ('Web', 'internet-web-browser'), 'kitty': ('kitty', 'utilities-terminal'),
        'chat': ('Chat', 'internet-chat'), 'mpv': ('mpv', 'mpv'), 'btop': ('btop', 'utilities-system-monitor'), 'cava': None}

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.modules.ii.overview
import qs.services
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harnessRoot
    TestCase { id: keys; when: false }
    FloatingWindow {
        visible: true
        implicitWidth: WIDTH
        implicitHeight: HEIGHT
        Rectangle {
            id: screen
            anchors.fill: parent
            color: Tokens.color.surfaceContainerLowest
            SearchWidget {
                id: searchWidget
                anchors.horizontalCenter: parent.horizontalCenter
            }
        }
    }
    function all(item, test, out) {
        for (const child of item.children ?? []) {
            if (!child.visible)
                continue;
            if (test(child))
                out.push(child);
            harnessRoot.all(child, test, out);
        }
        return out;
    }
    function found(test) {
        return harnessRoot.all(searchWidget, test, []);
    }
    function named(name) {
        return harnessRoot.found(item => item.objectName === name)[0] ?? null;
    }
    function tile(name) {
        return harnessRoot.found(item => item.hasOwnProperty("tile") && item.tile.name === name)[0];
    }
    function slots() {
        return harnessRoot.found(item => item.hasOwnProperty("drawn") && item.hasOwnProperty("detail"));
    }
    function button(tip) {
        return harnessRoot.found(item => item.hasOwnProperty("tip") && (item.tip.startsWith(tip) || item.label === tip))[0];
    }
    function field() {
        return searchWidget.Window.activeFocusItem;
    }
    function log(name) {
        const main = harnessRoot.named("layoutMain");
        const chosen = harnessRoot.found(item => item.hasOwnProperty("tile") && item.current)[0];
        const rows = harnessRoot.found(item => item.hasOwnProperty("startsGroup") && item.index >= 0).sort((a, b) => a.index - b.index);
        console.log("TEST " + name + ": " + JSON.stringify({
            open: GlobalStates.overviewOpen, page: WindowLayouts.page,
            tiles: harnessRoot.found(item => item.hasOwnProperty("tile")).map(item => [item.tile.name, item.tile.about]),
            cut: harnessRoot.found(item => ["layoutName", "layoutAbout", "layoutLine"].includes(item.objectName) && item.truncated).map(item => item.text),
            chosen: chosen?.tile.name ?? null, line: harnessRoot.named("layoutLine")?.text ?? null,
            main: main ? [main.label, main.enabled] : null,
            buttons: harnessRoot.found(item => item.hasOwnProperty("tip") && item.hasOwnProperty("deed")).map(item => item.label || item.tip),
            drawn: harnessRoot.found(item => item.hasOwnProperty("slots") && item.hasOwnProperty("ratio")).map(item => item.slots.length),
            slots: harnessRoot.slots().map(slot => [slot.name, slot.detail]), slot: harnessRoot.slots().find(slot => slot.current)?.name ?? null,
            rows: rows.map(row => (row.heading ? `[${row.heading}] ` : "") + row.modelData.name + (row.target.subtitle ? ` (${row.target.subtitle})` : "")),
            row: rows.find(row => row.target?.current)?.modelData.name ?? null,
            text: harnessRoot.field()?.text ?? null, hint: harnessRoot.field()?.placeholderText ?? null,
            size: [searchWidget.implicitWidth, searchWidget.implicitHeight]}));
    }
    function logMarked() { // What of each row's name is underlined
        const rows = harnessRoot.found(item => item.hasOwnProperty("startsGroup") && item.index >= 0);
        console.log("TEST marked: " + JSON.stringify({rows: rows.map(row => [row.modelData.name, (row.target.displayContent.match(/<u>.*?<\\/u>/g) ?? []).map(part => part.replace(/<[^>]*>/g, ""))])}));
    }
    function start() { // As the overview does
        GlobalStates.overviewOpen = true;
        LauncherSearch.layouts = true;
        searchWidget.focusSearchInput();
    }
    function leave() { // As the overview does too
        GlobalStates.overviewOpen = false;
        LauncherSearch.layouts = false;
    }
    function press(key, modifiers) {
        keys.keyClick(key, modifiers ?? Qt.NoModifier);
    }
    function type(text) {
        for (const letter of text)
            keys.keyClick(letter);
    }
    function click(item) {
        keys.mouseClick(item);
    }
    function shot(name) {
        const folder = Quickshell.env("SHOTS");
        if (!folder)
            return;
        screen.grabToImage(result => result.saveToFile(`${folder}/${name}.png`));
        keys.wait(200); // It is drawn on the next frame
    }
    readonly property bool told: WindowLayouts.fresh && !WindowLayouts.busy
    // A step is what it does, or what it waits for and then does, as the script's answer comes when it comes. After ten
    // seconds it goes on without it, so the test says what was there instead
    property var script: SCRIPT
    property int at: 0
    property int waits: 0
    Timer {
        id: step
        running: true
        interval: 800
        onTriggered: {
            const now = harnessRoot.script[harnessRoot.at];
            if (Array.isArray(now) && !now[0]() && harnessRoot.waits < 100) {
                harnessRoot.waits += 1;
                step.interval = 100;
                return step.start();
            }
            if (harnessRoot.waits === 100)
                console.log("TEST in vain: " + harnessRoot.at);
            harnessRoot.waits = 0;
            try {
                (Array.isArray(now) ? now[1] : now)();
            } catch (e) { // What it was to act on isn't there
                console.log("TEST in vain: " + harnessRoot.at + ", " + e);
            }
            harnessRoot.at += 1;
            step.interval = 350; // Past the typing's debounce
            if (harnessRoot.at < harnessRoot.script.length)
                return step.start();
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


def window(number, cls, title, workspace=2, box=None, **more):
    at, size = (box[:2], box[2:]) if box else ([0, 0], [100, 100])
    return {'address': f'0x{number}', 'class': cls, 'title': title, 'pid': 0, 'mapped': True, 'floating': box is None, 'at': at, 'size': size, 'monitor': 0,
            'workspace': {'id': workspace, 'name': str(workspace)}, 'grouped': [], 'focusHistoryID': number, **more}


def saved(name, *cmds, split='v'):
    """A layout's file, in the format from before there were kinds: a window for each command, None for an empty slot."""
    slots = [{'slot': n, 'class': cmd[0] if cmd else 'hyprlayout-slot', 'title': cmd[-1] if cmd else '', 'cmd': cmd, 'cwd': None}
             for n, cmd in enumerate(cmds, 1)]
    tree = slots[-1]
    for n, slot in reversed(list(enumerate(slots[:-1], 1))):
        tree = {'split': split, 'ratio': round(2 / (len(slots) - n + 1), 4), 'a': slot, 'b': tree}
    return {'name': name, 'saved': '2026-11-13 00:02', 'slots': len(cmds), 'tree': tree}


class LayoutsHarness(LauncherHarness):
    """The launcher with the windows, apps and layouts of a class, and its STEPS."""
    HAS = tuple(APPS)
    WINDOWS = ()
    LAYOUTS = {}
    SERVER = ''
    MORE_CONFIG = {}
    SLOW = {}  # 'layouts 2': the seconds the script takes the second time it is asked that, or below none, before it fails
    STEPS = '[]'
    WIDTH, HEIGHT = 1280, 720
    SCREEN = (1920, 1080)

    @property
    def harness(self):
        return HARNESS.replace('SCRIPT', self.STEPS).replace('WIDTH', str(self.WIDTH)).replace('HEIGHT', str(self.HEIGHT))

    def setUp(self):
        self.CONFIG = {'layouts': {'serverCommand': self.SERVER}, **self.MORE_CONFIG}
        self.SCREEN_WIDTH, self.SCREEN_HEIGHT = self.WIDTH, self.HEIGHT
        super().setUp()
        (self.config / 'services/WindowLayouts.qml').write_text((SOURCE / 'services/WindowLayouts.qml').read_text())
        self.fakes = self.home / 'fakes'
        config = self.home / 'config'
        for folder in (self.fakes, self.home / 'share/applications', config / 'hypr/hyprland/scripts', config / 'hyprlayout'):
            folder.mkdir(parents=True)
        for path, text in {config / 'hypr/hyprland/scripts/hyprlayout.py': WRAPPER, self.fakes / 'hyprctl': HYPRCTL,
                           self.fakes / 'notify-send': '#!/bin/sh\nIFS="|"; echo "$*" >> "$FAKES/notified"\n', **{self.fakes / app: '#!/bin/sh\n' for app in self.HAS}}.items():
            path.write_text(text)
            path.chmod(0o755)
        for app in self.HAS:
            if APPS[app]:
                (self.home / f'share/applications/{app}.desktop').write_text(
                    '[Desktop Entry]\nType=Application\nExec={0} %U\nName={1}\nIcon={2}\n'.format(app, *APPS[app]))
        (self.fakes / 'hyprland.json').write_text(json.dumps({
            'clients': list(self.WINDOWS), 'activeworkspace': {'id': 2}, 'workspaces': [{'id': 1}, {'id': 2}, {'id': 3}],
            'monitors': [{'id': 0, 'name': 'A', 'x': 0, 'y': 0, 'width': self.SCREEN[0], 'height': self.SCREEN[1], 'transform': 0, 'activeWorkspace': {'id': 2}}]}))
        for name, layout in self.LAYOUTS.items():
            (config / f'hyprlayout/{name}.json').write_text(json.dumps(layout))
        # Of the machine only what starts the script, so what is installed here changes nothing
        (self.fakes / 'python3').symlink_to('/usr/bin/python3')
        (self.fakes / 'env').symlink_to('/usr/bin/env')
        self.qs = self.fakes / 'qs'
        self.qs.symlink_to(os.path.realpath(shutil.which('qs')))
        patch = mock.patch.dict(os.environ, FAKES=str(self.fakes), SLOW=json.dumps(self.SLOW), PATH=str(self.fakes), XDG_DATA_HOME=str(self.home / 'share'), XDG_DATA_DIRS=self.DATA)
        patch.start()
        self.addCleanup(patch.stop)
    DATA = '/nonexistent'

    def seen(self):
        values = self.run_harness()
        self.assertNotIn('in vain', values, 'a step waited ten seconds for nothing, or had nothing to act on')
        asked = self.fakes / 'asked'
        self.asked = [json.loads(line) for line in asked.read_text().splitlines()] if asked.exists() else []
        self.did = [words for words in self.asked if words[0] not in ('layouts', 'videos')]
        notified = self.fakes / 'notified'
        self.notified = notified.read_text().splitlines() if notified.exists() else []
        return {name: json.loads(value) for name, value in values.items() if value.startswith('{')}

    def saved_layouts(self):
        return sorted(path.stem for path in (self.home / 'config/hyprlayout').glob('*.json'))


class TilesTest(LayoutsHarness):
    WINDOWS = (window(1, 'pen', 'plan.md', workspace=1, box=[10, 40, 1900, 1030]), window(2, 'chat', 'Chat', box=[10, 40, 1140, 1030]),
               window(3, 'notes', 'Notes', box=[1160, 40, 750, 1030]))
    LAYOUTS = {'reading': saved('reading', ['web', 'docs'], ['pen', 'notes.md']), 'wall': saved('wall', None, None, None)}
    STEPS = '''[
    () => { harnessRoot.start(); harnessRoot.log("at once"); },
    [() => harnessRoot.told, () => { harnessRoot.log("told"); harnessRoot.shot("tiles"); harnessRoot.press(Qt.Key_Right); }],
    () => { harnessRoot.log("right"); harnessRoot.press(Qt.Key_Down); },
    () => { harnessRoot.log("down"); harnessRoot.press(Qt.Key_Right); harnessRoot.press(Qt.Key_Right); },
    () => { harnessRoot.log("save"); harnessRoot.press(Qt.Key_Up); harnessRoot.press(Qt.Key_Home); harnessRoot.type("rea"); },
    () => { harnessRoot.log("searched"); harnessRoot.type("zz"); },
    () => { harnessRoot.log("nothing"); harnessRoot.press(Qt.Key_Return); for (let i = 0; i < 5; i++) harnessRoot.press(Qt.Key_Backspace); harnessRoot.click(harnessRoot.tile("Halves")); },
    () => { harnessRoot.log("clicked"); harnessRoot.type("w"); harnessRoot.press(Qt.Key_Backspace); harnessRoot.press(Qt.Key_Return); },
    () => harnessRoot.log("opened"),
]'''

    def test_the_tiles_what_they_say_and_the_keys(self):
        seen = self.seen()
        ready = [['Work', 'Editor and 2 more'], ['Film', 'Film and browser'], ['Halves', 'Your last two'], ['Monitor', 'PC, server, sound']]
        # With no answer yet: the ready ones, and nothing said about what will happen
        self.assertEqual(seen['at once']['tiles'][:4], ready)
        self.assertEqual((seen['at once']['chosen'], seen['at once']['line']), ('Work', ''))
        told = seen['told']
        self.assertEqual(told['tiles'], [*ready, ['reading', 'Web and Pen'], ['wall', '3 empty slots'], ['Save these windows', '2 windows']])
        self.assertEqual(told['line'], 'Your editor will move here. Your browser and a terminal will open. The other 2 windows go to workspace 4.')
        self.assertEqual((told['main'], told['cut']), (['Open', True], []))
        self.assertEqual(seen['right']['line'], "Your browser will open. You'll choose a film first. The other 2 windows go to workspace 4.")
        self.assertEqual((seen['right']['chosen'], seen['down']['chosen'], seen['save']['chosen']), ('Film', 'wall', 'Save these windows'))
        self.assertEqual(len(seen['down']['buttons']), 4)
        self.assertEqual(seen['save']['main'], ['Save', True])
        self.assertEqual((seen['searched']['tiles'], seen['searched']['chosen']), ([['reading', 'Web and Pen']], 'reading'))
        self.assertEqual((seen['nothing']['tiles'], seen['nothing']['main']), ([], None))
        # A click chooses, and leaves the keys in the field
        self.assertEqual((seen['clicked']['chosen'], seen['clicked']['text'], seen['clicked']['open']), ('Halves', '', True))
        self.assertEqual({tuple(step['size']) for name, step in seen.items() if name not in ('at once', 'opened')}, {tuple(told['size'])}, 'one size, whatever it shows')
        self.assertFalse(seen['opened']['open'])
        self.assertEqual(self.did, [['open', '--', 'ready:work']])


class SpanishTest(LayoutsHarness):
    """Every tile's words are whole in Spanish, and the line's sentences agree."""
    LANGUAGE = 'es_ES'
    WINDOWS = TilesTest.WINDOWS
    LAYOUTS = {'reading': saved('reading', ['web', 'docs'], ['pen', 'notes.md']), 'wall': saved('wall', None, None, None)}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.log("told"); harnessRoot.shot("spanish"); harnessRoot.press(Qt.Key_Right); }],
    () => { harnessRoot.log("film"); harnessRoot.type("trabajo"); },
    () => { harnessRoot.log("searched"); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); },
    () => { harnessRoot.log("slots"); harnessRoot.shot("spanish-slots"); },
]'''

    def test_it_fits_and_reads_well_in_spanish(self):
        seen = self.seen()
        self.assertEqual([name for name, _ in seen['told']['tiles']], ['Trabajo', 'Película', 'Mitades', 'Monitor', 'reading', 'wall', 'Guardar ventanas'])
        self.assertEqual(seen['told']['line'], 'Tu editor vendrá aquí. Tu navegador y un terminal se abrirán. Las otras 2 ventanas van al espacio de trabajo 4.')
        self.assertEqual([step['cut'] for step in seen.values()], [[]] * 4)
        self.assertEqual(seen['searched']['chosen'], 'Trabajo')
        self.assertEqual(seen['slots']['slots'][0], ['Editor', 'Pen · En el espacio de trabajo 1'])


class SlotsTest(LayoutsHarness):
    WINDOWS = (window(1, 'pen', 'plan.md', workspace=1, box=[10, 40, 1900, 1030]), window(2, 'chat', 'Holiday plans', box=[10, 40, 1900, 1030]))
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); }],
    () => { harnessRoot.log("slots"); harnessRoot.shot("slots"); harnessRoot.press(Qt.Key_Right); harnessRoot.press(Qt.Key_Down); },
    () => { harnessRoot.log("moved"); harnessRoot.press(Qt.Key_Space); },
    () => { harnessRoot.log("pick"); harnessRoot.shot("pick"); harnessRoot.press(Qt.Key_Return); },
    [() => WindowLayouts.edited !== null, () => { harnessRoot.log("put"); harnessRoot.press(Qt.Key_Left); harnessRoot.type("w"); }],
    () => { harnessRoot.log("typed"); harnessRoot.press(Qt.Key_Escape); },
    () => { harnessRoot.log("back"); harnessRoot.click(harnessRoot.slots()[1]); },
    () => { harnessRoot.log("clicked"); harnessRoot.click(harnessRoot.named("layoutBack")); },
    () => { harnessRoot.log("back again"); harnessRoot.press(Qt.Key_Tab); harnessRoot.press(Qt.Key_Space); },
    () => { harnessRoot.log("had"); harnessRoot.press(Qt.Key_Escape); harnessRoot.press(Qt.Key_Return); },
    () => { harnessRoot.log("opened"); harnessRoot.start(); },
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.press(Qt.Key_Escape); harnessRoot.log("left"); harnessRoot.press(Qt.Key_Return); }],
]'''

    def test_what_goes_in_a_slot_is_changed_before_it_opens(self):
        seen = self.seen()
        slots = seen['slots']
        self.assertEqual(slots['slots'], [['Editor', 'Pen · On workspace 1'], ['Browser', 'Web · Will open'], ['Terminal', 'kitty · Will open']])
        self.assertEqual((slots['slot'], slots['main'], slots['buttons']), ('Editor', ['Open', True], ['Save as mine']))
        self.assertEqual(slots['hint'], 'Work: choose a slot and type what goes in it')
        self.assertEqual(seen['moved']['slot'], 'Terminal')
        # What is open, the usual apps, a film and the rest, with nothing typed
        self.assertEqual(seen['pick']['rows'][:5], ['[Open windows] plan.md (Pen · workspace 1)', 'Holiday plans (Chat)', '[Apps] Pen (Editor)', 'Web (Browser)', 'kitty (Terminal)'])
        self.assertEqual((seen['pick']['row'], seen['pick']['text'], seen['pick']['size']), ('plan.md', '', slots['size']))
        # Its window went to another slot, so the editor's starts
        self.assertEqual(seen['put']['slots'], [['Editor', 'Pen · Will open'], ['Browser', 'Web · Will open'], ['Pen', 'On workspace 1']])
        self.assertEqual(seen['put']['line'], 'Pen will move here. Your editor and your browser will open. The other window goes to workspace 4.')
        self.assertEqual((seen['typed']['page'], seen['typed']['text'], seen['typed']['row']), ('pick', 'w', 'Web'))
        self.assertTrue(all(step['open'] for name, step in seen.items() if name != 'opened'), 'choosing and going back leave it open')
        self.assertEqual([(seen[name]['page'], seen[name]['text']) for name in ('back', 'clicked', 'back again')], [('slots', ''), ('pick', ''), ('slots', '')])
        self.assertEqual(seen['had']['rows'][0], 'What it had')
        self.assertEqual((seen['left']['page'], seen['left']['chosen']), ('choose', 'Work'))
        # Left without opening, what was changed is gone
        self.assertEqual(self.did, [['open', '--fill', '{"3":{"kind":"window","window":"0x1"}}', '--', 'ready:work'], ['open', '--', 'ready:work']])


class FilmsHarness(LayoutsHarness):
    """A film looked for by its name in a slot, in this PC's folders and in Jellyfin: the real library.py asks a server of
    the test's own, and the real hyprlayout.py looks in the Videos of a home of its own."""
    HAS = (*APPS, 'jellyfin-mpv-shim')
    VIDEOS = ('Night.Ferry_(1999).mkv', 'A Long Night.mp4', 'Señal.mkv', 'night notes.txt', 'Shows/Night Shift/01 Nightfall.mkv')
    JELLYFIN = True  # It is set up
    ITEMS = ITEMS  # What Jellyfin has
    ANSWERS = {}  # How long Jellyfin takes for some words the first time, or None to fail; the rest at once

    def setUp(self):
        self.fake, self.searches, answers = Jellyfin(self.ITEMS), [], dict(self.ANSWERS)

        def answer(method, path, headers, body):
            if path.startswith('/Items?'):
                self.searches.append(path)
                wait = answers.pop(urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)["searchTerm"][0], 0)
                if wait is None:
                    return 500, None
                time.sleep(wait)
            return self.fake(method, path, headers, body)
        server = JsonServer(answer)
        self.addCleanup(server.close)
        self.url = server.url
        self.MORE_CONFIG = {'bar': {'jellyfin': {'url': server.url if self.JELLYFIN else ''}}}
        with mock.patch.dict(APPS, {'jellyfin-mpv-shim': None}):
            super().setUp()
        (self.config / 'scripts/homeserver/library.py').write_text((SOURCE / 'scripts/homeserver/library.py').read_text())
        install_secret_tool(self.fakes, self.home / 'secrets')
        (self.home / 'secrets/jellyfin').write_text(KEY)
        (self.fakes / 'cat').symlink_to('/usr/bin/cat')
        for name in self.VIDEOS:
            (self.home / 'Videos' / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / 'Videos' / name).touch()

    def rows(self, step):
        """From the first film found on."""
        rows = step['rows']
        return rows[next((n for n, row in enumerate(rows) if row.startswith(('[Videos on', '[Jellyfin]'))), len(rows)):]


class FilmsTest(FilmsHarness):
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_Right); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("night"); }],
    [() => WindowLayouts.found.length === 2, () => {}],
    () => { harnessRoot.log("night"); harnessRoot.logMarked(); harnessRoot.type(" fer"); },
    () => { harnessRoot.log("local"); harnessRoot.press(Qt.Key_Return); },
    [() => WindowLayouts.edited, () => { harnessRoot.log("put"); harnessRoot.press(Qt.Key_S, Qt.ControlModifier); harnessRoot.type("mine"); harnessRoot.press(Qt.Key_Return); }],
    [() => harnessRoot.told && WindowLayouts.page === "choose", () => { harnessRoot.log("kept"); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("nightly"); }],
    [() => WindowLayouts.found.some(answer => !answer.folder && answer.films.length === 1), () => { harnessRoot.log("series"); harnessRoot.press(Qt.Key_Return); }],
    [() => WindowLayouts.edited, () => { harnessRoot.log("series put"); harnessRoot.press(Qt.Key_Right); harnessRoot.type("train"); }],
    [() => WindowLayouts.found.some(answer => !answer.folder && answer.words === "train"), () => harnessRoot.press(Qt.Key_Return)],
    [() => WindowLayouts.edited?.slots[1].kind === "film", () => { harnessRoot.log("two"); harnessRoot.press(Qt.Key_Return); }],
    () => harnessRoot.log("opened"),
]'''

    def test_a_film_is_found_by_its_name_put_in_the_slot_kept_and_opened(self):
        seen = self.seen()
        here, there = ['Night.Ferry_(1999) (Videos)', 'A Long Night (Videos)', '01 Nightfall (Night Shift)'], ['Night Train (Film · 1977)', 'Nightly Show (Series · 2020)']
        found = self.rows(seen['night'])
        self.assertEqual(sorted(row.split('] ')[-1] for row in found), sorted(here + there))
        self.assertEqual([row.split('] ')[0] for row in found if row.startswith('[')], ['[Videos on this PC', '[Jellyfin'] if found[0].startswith('[V') else ['[Jellyfin', '[Videos on this PC'])
        self.assertEqual({name: dict(seen['marked']['rows'])[name] for name in ('A Long Night', '01 Nightfall')}, {'A Long Night': ['Night'], '01 Nightfall': ['Night']})
        self.assertEqual((self.rows(seen['local'])[0], seen['local']['row']), ('[Videos on this PC] Night.Ferry_(1999) (Videos)', 'Night.Ferry_(1999)'))
        self.assertEqual(seen['put']['slots'][0], ['Film', 'Night.Ferry_(1999) · Will open'])
        self.assertEqual(seen['put']['line'], '“Night.Ferry_(1999)” and your browser will open.')
        self.assertEqual(seen['kept']['chosen'], 'mine')
        self.assertEqual(seen['series']['row'], 'Nightly Show')
        self.assertEqual(seen['series put']['slots'][0], ['Series', 'Nightly Show · Will open'])
        self.assertEqual(seen['series put']['line'], '“Nightly Show” and your browser will open.')
        self.assertEqual(seen['two']['slots'][1], ['Film', 'Night Train · Left out'])
        self.assertEqual(seen['two']['line'], "“Nightly Show” will open. “Night Train” is left out: Jellyfin's player shows one thing at a time.")
        video = str(self.home / 'Videos/Night.Ferry_(1999).mkv')
        keep, opened = self.did
        self.assertEqual(json.loads(keep[2]), {'1': {'kind': 'film', 'files': [video]}})
        self.assertEqual(json.loads(opened[2]), {'1': {'kind': 'film', 'item': 'show', 'title': 'Nightly Show', 'series': True},
                                                '2': {'kind': 'film', 'item': 'film', 'title': 'Night Train', 'series': False, 'year': 1977}})
        self.assertEqual(self.asked.count(['videos']), 1, 'once in an opening')
        self.assertFalse([path for path in self.fake.commands], 'nothing plays while choosing')
        said = json.dumps([self.asked, seen]) + (self.home / 'config/hyprlayout/mine.json').read_text()
        for private in (KEY, self.url):
            self.assertNotIn(private, said)


class LateFilmsTest(FilmsHarness):
    """Both sources answer late: what is there stays, and so does the row selected."""
    ANSWERS = {'night': 2, 'nightl': None}
    SLOW = {'videos 1': 3}
    WINDOWS = (window(1, 'pen', 'night plan', box=[10, 40, 1140, 1030]), window(2, 'chat', 'night chat', box=[1160, 40, 750, 1030]))
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("night"); harnessRoot.log("typed"); harnessRoot.press(Qt.Key_Down); }],
    [() => WindowLayouts.found.length === 1, () => harnessRoot.press(Qt.Key_End)],
    () => harnessRoot.log("jellyfin"),
    [() => WindowLayouts.found.length === 2, () => {}],
    () => { harnessRoot.log("both"); harnessRoot.type("l"); harnessRoot.type("y"); },
    () => { harnessRoot.log("nightly"); harnessRoot.press(Qt.Key_Backspace); },
    [() => WindowLayouts.found.some(answer => answer.failed), () => {}],
    () => { harnessRoot.log("failed"); harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_Return); },
    [() => !WindowLayouts.found.some(answer => answer.failed), () => {}],
    () => { harnessRoot.log("again"); harnessRoot.leave(); harnessRoot.log("closed"); },
]'''

    def test_what_comes_late_moves_nothing_and_a_failed_search_can_be_tried_again(self):
        seen = self.seen()
        open_now = ['[Open windows] night plan (Pen)', 'night chat (Chat)']
        self.assertEqual((seen['typed']['rows'], seen['typed']['row']), (open_now, 'night plan'), 'at once')
        self.assertEqual(seen['jellyfin']['rows'], [*open_now, '[Jellyfin] Night Train (Film · 1977)', 'Nightly Show (Series · 2020)'])
        self.assertEqual(seen['both']['rows'][:4], seen['jellyfin']['rows'], "what comes late goes under what is there")
        self.assertEqual(len(seen['both']['rows']), 7)
        self.assertEqual((seen['jellyfin']['row'], seen['both']['row']), ('Nightly Show', 'Nightly Show'))
        self.assertEqual(self.rows(seen['failed'])[-2:], ['[Jellyfin] Nightly Show (Series · 2020)', "Jellyfin couldn't be searched"])
        self.assertEqual(self.rows(seen['again'])[-1], '[Jellyfin] Nightly Show (Series · 2020)', 'Enter on it asks again, and leaves the page')
        self.assertEqual(seen['again']['page'], 'pick')


class OldFilmsTest(FilmsHarness):
    """Enter on what is there before the answer for the words typed since."""
    ANSWERS = {'nightly': 2}
    VIDEOS = ('Night Ferry.mkv',)
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("night"); }],
    [() => WindowLayouts.found.length === 2, () => {}],
    () => { harnessRoot.log("night"); harnessRoot.type("ly"); harnessRoot.log("nightly"); harnessRoot.press(Qt.Key_Return); },
    [() => WindowLayouts.edited, () => harnessRoot.log("put")],
]'''

    def test_it_is_only_what_the_words_name(self):
        seen = self.seen()
        self.assertIn('Night Train (Film · 1977)', ' '.join(seen['night']['rows']))
        self.assertEqual(self.rows(seen['nightly']), ['[Jellyfin] Nightly Show (Series · 2020)'])
        self.assertEqual((seen['nightly']['row'], seen['put']['slots'][0]), ('Nightly Show', ['Series', 'Nightly Show · Will open']))


class ShownFilmsTest(FilmsHarness):
    """An answer with more films than can be shown, the one chosen not among its first, and then one that fails."""
    ITEMS = {**{f'early{n}': {'Id': f'early{n}', 'Type': 'Movie', 'Name': f'Night {n}', 'ProductionYear': 1990 + n} for n in range(1, 11)}, **ITEMS}
    VIDEOS = ('Nightly.mkv', *(f'Night {n}.mkv' for n in range(1, 11)))
    ANSWERS = {'night': 2, 'nigh': None}
    NAMES = 'WindowLayouts.choicesFor(LauncherSearch.query).map(choice => `${choice.section}: ${choice.name}`)'
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("nightly"); }],
    [() => NAMES.length === 2, () => { harnessRoot.press(Qt.Key_Backspace); harnessRoot.press(Qt.Key_Backspace); harnessRoot.press(Qt.Key_Down); }],
    () => { harnessRoot.log("before"); console.log("TEST before all: " + JSON.stringify({names: NAMES})); },
    [() => NAMES.includes("Jellyfin: Night 1"), () => {}],
    () => { harnessRoot.log("after"); console.log("TEST after all: " + JSON.stringify({names: NAMES})); harnessRoot.press(Qt.Key_Backspace); },
    [() => NAMES.includes("Jellyfin: Jellyfin couldn't be searched"), () => {}],
    () => console.log("TEST failed all: " + JSON.stringify({names: NAMES})),
]'''.replace('NAMES', NAMES)

    def test_no_answer_moves_or_takes_away_what_is_on_show(self):
        seen = self.seen()
        before, after, failed = (seen[f'{step} all']['names'] for step in ('before', 'after', 'failed'))
        self.assertEqual(after[:len(before)], before, 'what comes goes under it')
        self.assertEqual((seen['before']['row'], seen['after']['row']), (before[1].split(': ')[1],) * 2)
        for source in ('Videos on this PC: ', 'Jellyfin: '):
            self.assertEqual(len([name for name in after if name.startswith(source)]), 8, 'as many as each gives')
        self.assertEqual((sorted(failed[:-1]), failed[-1]), (sorted(after), "Jellyfin: Jellyfin couldn't be searched"))


class DroppedFilmsTest(FilmsHarness):
    """An answer for other words, or for a chooser closed since, is nobody's."""
    ANSWERS = {'night': 1.5}
    SLOW = {'videos 1': 2}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("night"); }],
    () => harnessRoot.type("fall"),
    () => { keys.wait(1800); harnessRoot.log("nightfall"); harnessRoot.leave(); GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); },
    () => { keys.wait(1500); console.log("TEST held: " + JSON.stringify({found: WindowLayouts.found.length})); harnessRoot.leave(); harnessRoot.start(); },
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("nightfall"); }],
    [() => WindowLayouts.found.some(answer => answer.folder), () => {}],
    () => harnessRoot.log("another day"),
]'''

    def test_an_answer_for_other_words_or_a_closed_chooser_is_dropped(self):
        seen = self.seen()
        self.assertFalse([row for row in seen['nightfall']['rows'] if 'Night Train' in row], "what 'night' found isn't shown for 'nightfall'")
        self.assertEqual(seen['held']['found'], 0)
        self.assertEqual(self.rows(seen['another day']), ['[Videos on this PC] 01 Nightfall (Night Shift)'])


class NoJellyfinTest(FilmsHarness):
    """Jellyfin isn't set up: nobody is asked and nothing is said of it. A name is found without its accents or dots."""
    JELLYFIN = False
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("n"); }],
    () => { harnessRoot.log("one letter"); harnessRoot.press(Qt.Key_Backspace); harnessRoot.type("senal"); },
    [() => WindowLayouts.found.length > 0, () => {}],
    () => { harnessRoot.log("senal"); harnessRoot.press(Qt.Key_Escape); harnessRoot.type("1999 ferry night"); },
    () => harnessRoot.log("in any order"),
]'''

    def test_without_jellyfin_only_this_pc_is_searched(self):
        seen = self.seen()
        self.assertEqual(self.rows(seen['one letter']), [])
        self.assertEqual(self.rows(seen['senal']), ['[Videos on this PC] Señal (Videos)'])
        self.assertEqual(self.rows(seen['in any order']), ['[Videos on this PC] Night.Ferry_(1999) (Videos)'])
        self.assertEqual(self.searches, [])


class PickingByKeysTest(LayoutsHarness):
    """The list of what goes in a slot scrolls as the launcher's others do, with the chooser's pages before and after it."""
    WINDOWS = tuple(window(n, 'pen', f'page {n}', box=[10, 40, 1900, 1030]) for n in range(1, 16))
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.press(Qt.Key_Space); }],
    () => {
        const places = [];
        for (const key of [...Array(18).fill(Qt.Key_Down), ...Array(18).fill(Qt.Key_Up)]) {
            harnessRoot.press(key);
            keys.wait(20); // A frame, which lays the list out
            const row = harnessRoot.found(item => item.hasOwnProperty("startsGroup") && item.index >= 0).find(row => row.target.current), list = row.ListView.view;
            const top = row.target.mapToItem(list, 0, 0).y;
            places.push([row.index, top, list.height - top - row.target.height, list.contentY - list.originY + list.topMargin, list.originY + list.contentHeight + list.bottomMargin - list.contentY - list.height]);
        }
        console.log("TEST places: " + JSON.stringify({places: places}));
        harnessRoot.press(Qt.Key_Escape); harnessRoot.press(Qt.Key_Right);
        harnessRoot.log("slots"); harnessRoot.press(Qt.Key_Escape); harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_Up); harnessRoot.press(Qt.Key_Right); harnessRoot.log("tiles");
    },
]'''

    def test_the_selected_row_is_clear_of_the_fades_and_the_pages_keep_their_keys(self):
        seen = self.seen()
        places = seen['places']['places']
        self.assertEqual([row for row, *_ in places], [*range(1, 19), *range(17, -1, -1)])
        self.assertTrue(any(before > 0 for *_, before, _ in places), 'it scrolled')
        for index, above, below, before, after in places:
            with self.subTest(row=index):
                self.assertGreaterEqual(above, min(40, before), 'the fade is as long as what is past it')
                self.assertGreaterEqual(below, min(40, after))
        self.assertEqual((seen['slots']['page'], seen['slots']['slot']), ('slots', 'Browser'))
        self.assertEqual((seen['tiles']['page'], seen['tiles']['chosen']), ('choose', 'Film'))


class MineTest(LayoutsHarness):
    WINDOWS = (window(1, 'web', 'Docs', box=[10, 40, 1140, 1030], pid=os.getpid()), window(2, 'pen', 'plan.md', box=[1160, 40, 750, 1030], pid=os.getpid()))
    LAYOUTS = {'day': saved('day', ['web'])}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_Return); }],
    () => { harnessRoot.log("name"); harnessRoot.press(Qt.Key_Return); harnessRoot.type("day"); },
    () => { harnessRoot.log("typed"); harnessRoot.shot("name"); harnessRoot.press(Qt.Key_Return); },
    [() => WindowLayouts.taken !== "", () => { harnessRoot.log("taken"); harnessRoot.shot("taken"); harnessRoot.type("2"); }],
    () => { harnessRoot.log("another"); harnessRoot.press(Qt.Key_Backspace); harnessRoot.press(Qt.Key_Return); },
    [() => WindowLayouts.taken !== "", () => harnessRoot.press(Qt.Key_Return)],
    [() => harnessRoot.told && WindowLayouts.page === "choose", () => { harnessRoot.log("replaced"); harnessRoot.press(Qt.Key_Home); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.press(Qt.Key_S, Qt.ControlModifier); }],
    () => { harnessRoot.log("keep"); harnessRoot.type("desk"); harnessRoot.press(Qt.Key_Return); },
    [() => harnessRoot.told && WindowLayouts.page === "choose", () => { harnessRoot.log("kept"); harnessRoot.press(Qt.Key_F2); }],
    () => { harnessRoot.log("rename"); harnessRoot.type("day"); harnessRoot.press(Qt.Key_Return); },
    [() => WindowLayouts.taken !== "", () => { harnessRoot.log("rename taken"); harnessRoot.press(Qt.Key_Return); harnessRoot.type("s"); harnessRoot.press(Qt.Key_Return); }],
    [() => harnessRoot.told && WindowLayouts.page === "choose", () => { harnessRoot.log("renamed"); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); }],
    () => { harnessRoot.log("delete"); harnessRoot.shot("delete"); harnessRoot.press(Qt.Key_Escape); },
    () => { harnessRoot.log("not deleted"); harnessRoot.click(harnessRoot.button("Delete")); harnessRoot.click(harnessRoot.named("layoutMain")); },
    [() => WindowLayouts.note !== "" && harnessRoot.told, () => { harnessRoot.log("deleted"); harnessRoot.press(Qt.Key_Left); harnessRoot.press(Qt.Key_Return, Qt.ShiftModifier); }],
    () => harnessRoot.log("otherwise"),
]'''

    def test_saving_replacing_renaming_and_deleting(self):
        seen = self.seen()
        self.assertEqual((seen['name']['page'], seen['name']['main']), ('name', ['Save', False]))
        self.assertEqual(seen['typed']['main'], ['Save', True])
        self.assertEqual((seen['taken']['main'], seen['taken']['line']), (['Replace', True], 'There is a layout called day already'))
        self.assertEqual(seen['another']['main'], ['Save', True], 'another name is asked about anew')
        self.assertEqual((seen['replaced']['chosen'], seen['replaced']['line']), ('day', 'Saved as day'))
        self.assertIn(['day', 'Web and Pen'], seen['replaced']['tiles'])
        self.assertEqual((seen['keep']['page'], seen['kept']['chosen'], seen['kept']['line']), ('name', 'desk', 'Saved as desk'))
        self.assertEqual((seen['rename']['text'], seen['rename']['main']), ('desk', ['Rename', True]))
        self.assertEqual(seen['rename taken']['main'], ['Rename', False], 'a name that is taken is never replaced by another layout')
        self.assertEqual((seen['renamed']['chosen'], seen['renamed']['line']), ('days', 'It is called days now'))
        self.assertEqual((seen['delete']['line'], seen['delete']['main']), ('Delete days? Your windows stay as they are.', ['Delete', True]))
        self.assertTrue(any(name == 'days' for name, _ in seen['not deleted']['tiles']))
        self.assertEqual((seen['deleted']['chosen'], seen['deleted']['line']), ('Save these windows', 'days is deleted'))
        self.assertFalse(seen['otherwise']['open'])
        self.assertEqual(self.did, [['save', '--', 'day'], ['save', '--', 'day'], ['save', '--replace', '--', 'day'], ['keep', '--fill', '{}', '--', 'ready:work', 'desk'],
                                    ['rename', '--', 'desk', 'day'], ['rename', '--', 'desk', 'days'], ['delete', '--', 'days'], ['load', '--', 'day']])
        self.assertEqual(self.saved_layouts(), ['day'])
        self.assertEqual(self.notified, [], 'the line said it')


class NothingYetTest(LayoutsHarness):
    """No layouts of one's own, no windows, an app that isn't installed and no command for the server."""
    HAS = ('web', 'kitty', 'btop')
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.log("work"); harnessRoot.press(Qt.Key_Right); }],
    () => { harnessRoot.log("film"); harnessRoot.press(Qt.Key_Right); },
    () => { harnessRoot.log("halves"); harnessRoot.press(Qt.Key_Return); harnessRoot.press(Qt.Key_Right); },
    () => { harnessRoot.log("monitor"); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); },
    () => { harnessRoot.log("slots"); harnessRoot.shot("missing"); harnessRoot.press(Qt.Key_Escape); harnessRoot.press(Qt.Key_Right); },
    () => { harnessRoot.log("save"); harnessRoot.press(Qt.Key_Return); },
    () => { harnessRoot.log("still"); harnessRoot.press(Qt.Key_F2); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); harnessRoot.log("no more keys"); },
]'''

    def test_what_is_missing_is_said_and_the_rest_opens(self):
        seen = self.seen()
        self.assertEqual([name for name, _ in seen['work']['tiles']], ['Work', 'Film', 'Halves', 'Monitor', 'Save these windows'])
        self.assertEqual((seen['work']['line'], seen['work']['main']), ("Your browser and a terminal will open. Your editor isn't installed.", ['Open', True]))
        self.assertEqual(seen['film']['line'], "Your browser will open. mpv isn't installed.")
        self.assertEqual((seen['halves']['line'], seen['halves']['main']), ('No window is open.', ['Open', False]))
        self.assertEqual(seen['monitor']['line'], "The PC's monitor will open. cava isn't installed. The server's slot needs a command, in Settings, Services.")
        self.assertEqual(seen['slots']['slots'], [['This PC', 'btop · Will open'], ['Your server', 'No command yet'], ['Sound', 'cava · Not installed']])
        self.assertEqual((seen['save']['line'], seen['save']['main']), ('There are no tiled windows here to save', ['Save', False]))
        self.assertEqual((seen['still']['page'], seen['no more keys']['page'], seen['no more keys']['line']), ('choose', 'choose', seen['save']['line']))
        self.assertEqual(self.did, [])


class ManyTest(LayoutsHarness):
    """Three rows of tiles on a portrait screen: a wall of videos, a workspace with an empty slot, and the launcher's own search after them."""
    SCREEN = (1080, 1920)
    HEIGHT = 1080
    WINDOWS = (window(1, 'hyprlayout-slot', 'Slot 1/2', box=[10, 40, 1060, 900]), window(2, 'pen', 'plan.md', box=[10, 960, 1060, 900]))
    LAYOUTS = {'clips': saved('clips', ['mpv', '--', 'a.mp4', 'b.mp4'], None), **{f'day {n}': saved(f'day {n}', ['web'], ['pen']) for n in range(1, 6)}}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => harnessRoot.leave()],
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.log("told"); harnessRoot.shot("many"); harnessRoot.type("clips"); }],
    () => { harnessRoot.log("wall"); harnessRoot.leave(); harnessRoot.start(); },
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_End); harnessRoot.log("fill"); harnessRoot.press(Qt.Key_Return); }],
    () => { harnessRoot.leave(); GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type("pen"); },
    () => harnessRoot.log("launcher"),
]'''

    def setUp(self):
        super().setUp()
        for name in 'ab':
            (self.home / f'{name}.mp4').touch()
        wall = self.home / 'config/hyprlayout/clips.json'
        wall.write_text(wall.read_text().replace('"cwd": null', f'"cwd": "{self.home}"'))

    def test_three_rows_a_wall_empty_slots_and_the_search_after(self):
        seen = self.seen()
        self.assertEqual(len(seen['told']['tiles']), 12)
        self.assertEqual(dict(seen['told']['tiles'])['clips'], '2 videos')
        self.assertEqual(seen['wall']['tiles'], [['clips', '2 videos']])
        self.assertEqual(seen['wall']['line'], '2 videos and 1 empty slot will open. The other 2 windows go to workspace 4.')
        self.assertEqual((seen['fill']['chosen'], seen['fill']['main']), ('Fill the empty slots', ['Fill', True]))
        self.assertEqual(seen['told']['cut'], [])
        self.assertEqual(self.did, [['resume']])
        # Nothing of the layouts is left in the launcher
        self.assertEqual((seen['launcher']['text'], seen['launcher']['tiles'], seen['launcher']['main']), ('pen', [], None))
        self.assertIn('pen (Web search)', seen['launcher']['rows'])


THREE = (window(1, 'web', 'Docs', box=[10, 40, 1140, 1030], pid=os.getpid()), window(2, 'pen', 'plan.md', box=[1160, 40, 750, 1030], pid=os.getpid()))


class LateAfterAWriteTest(LayoutsHarness):
    """The list comes late after a layout is deleted or saved, when another one is chosen, asked about or being named."""
    WINDOWS = THREE
    LAYOUTS = {name: saved(name, ['web']) for name in ('ash', 'birch', 'cedar', 'dogwood', 'elm')}
    SLOW = {f'layouts {n}': 1.5 for n in (2, 3, 4, 5)}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.click(harnessRoot.tile("ash")); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); harnessRoot.press(Qt.Key_Return); }],
    () => {},
    () => { harnessRoot.click(harnessRoot.tile("cedar")); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); harnessRoot.log("asked"); keys.wait(1800); },
    () => { harnessRoot.log("question"); harnessRoot.press(Qt.Key_Return); },
    () => {},
    () => { harnessRoot.click(harnessRoot.tile("elm")); keys.wait(1800); },
    () => { harnessRoot.log("other"); harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_Return); harnessRoot.type("fir"); harnessRoot.press(Qt.Key_Return); },
    () => {},
    () => { harnessRoot.press(Qt.Key_Escape); harnessRoot.click(harnessRoot.tile("elm")); harnessRoot.press(Qt.Key_F2); harnessRoot.type("oak"); keys.wait(1800); },
    () => { harnessRoot.log("naming"); harnessRoot.press(Qt.Key_Return); },
    () => {},
    () => { harnessRoot.press(Qt.Key_Escape); harnessRoot.click(harnessRoot.tile("dogwood")); keys.wait(1800); },
    () => { harnessRoot.log("last"); harnessRoot.press(Qt.Key_Return, Qt.ShiftModifier); },
    () => {},
]'''

    def test_what_is_asked_is_of_the_layout_it_was_asked_about(self):
        seen = self.seen()
        for step in ('asked', 'question'):
            self.assertEqual((seen[step]['chosen'], seen[step]['line'], seen[step]['main']), ('cedar', 'Delete cedar? Your windows stay as they are.', ['Delete', True]))
        self.assertEqual(seen['other']['chosen'], 'elm')
        self.assertEqual((seen['naming']['page'], seen['naming']['text']), ('name', 'oak'))
        self.assertEqual((seen['last']['page'], seen['last']['chosen']), ('choose', 'dogwood'))
        self.assertEqual(self.did, [['delete', '--', 'ash'], ['delete', '--', 'cedar'], ['save', '--', 'fir'], ['rename', '--', 'elm', 'oak'], ['load', '--', 'dogwood']])
        self.assertEqual(self.saved_layouts(), ['birch', 'dogwood', 'fir', 'oak'])


class LateAfterClosingTest(LayoutsHarness):
    """The chooser is closed before the script has answered, and the launcher is in use."""
    WINDOWS = THREE
    LAYOUTS = {'ash': saved('ash', ['web']), 'birch': saved('birch', ['web'])}
    SLOW = {'layouts 2': 1.5, 'layouts 4': 1.5, 'save 2': 1.5}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_Return); harnessRoot.type("fir"); harnessRoot.press(Qt.Key_Return); }],
    () => {},
    () => { harnessRoot.leave(); GlobalStates.overviewOpen = true; searchWidget.focusSearchInput(); harnessRoot.type("pen"); keys.wait(1800); },
    () => { harnessRoot.log("launcher"); harnessRoot.leave(); harnessRoot.start(); },
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_Return); harnessRoot.type("oak"); harnessRoot.press(Qt.Key_Return); }],
    () => { harnessRoot.leave(); harnessRoot.start(); harnessRoot.press(Qt.Key_Right); harnessRoot.type("bir"); keys.wait(3800); },
    () => { harnessRoot.log("again"); ShellPicker.open(JSON.stringify({id: "1", mode: "list", items: [{label: "Files"}, {label: "Folder"}], prompt: "Fill it"})); },
    () => harnessRoot.log("script's question"),
]'''

    def test_nothing_acts_once_it_is_closed(self):
        seen = self.seen()
        self.assertEqual((seen['launcher']['text'], seen['launcher']['main']), ('pen', None))
        self.assertIn('pen (Web search)', seen['launcher']['rows'])
        # Closed and opened again: the save of the last time is another opening's
        self.assertEqual((seen['again']['page'], seen['again']['text'], seen['again']['chosen']), ('choose', 'bir', 'birch'))
        self.assertEqual(self.saved_layouts(), ['ash', 'birch', 'fir', 'oak'])
        # A script asks something in the launcher while the layouts are open
        asked = seen["script's question"]
        self.assertEqual((asked['rows'], asked['main'], asked['hint'], asked['text']), (['Files', 'Folder'], None, 'Fill it', ''))


class LateSlotsTest(LayoutsHarness):
    WINDOWS = SlotsTest.WINDOWS
    SLOW = {'layouts 2': 1.5}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("w"); }],
    () => harnessRoot.press(Qt.Key_Return),
    () => { harnessRoot.press(Qt.Key_Escape); harnessRoot.press(Qt.Key_Right); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); keys.wait(1800); },
    () => { harnessRoot.log("film"); harnessRoot.press(Qt.Key_Return); },
    () => {},
]'''

    def test_the_slots_are_those_of_the_layout_in_view(self):
        seen = self.seen()
        self.assertEqual([name for name, _ in seen['film']['slots']], ['Film', 'Browser'])
        self.assertTrue(seen['film']['hint'].startswith('Film:'))
        self.assertEqual(self.did, [['open', '--', 'ready:film']])


class LeftSlotsTest(LayoutsHarness):
    """What was changed in a layout's slots and left is of no other layout, nor of that one again: on the page that renames it too."""
    WINDOWS = SlotsTest.WINDOWS
    LAYOUTS = {'one': saved('one', ['web']), 'two': saved('two', ['web'], ['pen'])}
    SLOW = {'layouts 3': 1.5}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("w"); }],
    () => harnessRoot.press(Qt.Key_Return),
    [() => WindowLayouts.edited !== null, () => { harnessRoot.press(Qt.Key_Escape); harnessRoot.click(harnessRoot.tile("one")); harnessRoot.press(Qt.Key_F2); harnessRoot.log("answered"); harnessRoot.press(Qt.Key_Escape); }],
    () => { harnessRoot.click(harnessRoot.tile("Work")); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("w"); },
    () => harnessRoot.press(Qt.Key_Return),
    () => { harnessRoot.press(Qt.Key_Escape); harnessRoot.click(harnessRoot.tile("one")); harnessRoot.press(Qt.Key_F2); keys.wait(1800); harnessRoot.log("late"); harnessRoot.press(Qt.Key_Escape); },
    () => { harnessRoot.click(harnessRoot.tile("two")); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.type("empty"); },
    () => harnessRoot.press(Qt.Key_Return),
    [() => WindowLayouts.edited !== null, () => { harnessRoot.log("changed"); harnessRoot.press(Qt.Key_Escape); harnessRoot.press(Qt.Key_E, Qt.ControlModifier); harnessRoot.log("itself"); }],
]'''

    def test_the_page_draws_the_layout_it_is_about(self):
        seen = self.seen()
        for route in ('answered', 'late'):
            self.assertEqual((seen[route]['page'], seen[route]['text'], seen[route]['drawn']), ('name', 'one', [1]), route)
        self.assertEqual(seen['changed']['slots'][0][0], 'Empty slot')
        self.assertEqual([name for name, _ in seen['itself']['slots']], ['Web', 'Pen'])


class LateFailureTest(LayoutsHarness):
    """A save, a rename and a delete that fail once the chooser was closed or another layout chosen."""
    WINDOWS = THREE
    LAYOUTS = {'ash': saved('ash', ['web']), 'birch': saved('birch', ['web'])}
    SLOW = {'save 1': 1, 'rename 1': 1, 'delete 1': -1}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.press(Qt.Key_End); harnessRoot.press(Qt.Key_Return); harnessRoot.type("ash"); harnessRoot.press(Qt.Key_Return); }],
    () => { harnessRoot.leave(); keys.wait(1300); harnessRoot.start(); },
    [() => harnessRoot.told, () => { harnessRoot.click(harnessRoot.tile("birch")); harnessRoot.press(Qt.Key_F2); harnessRoot.type("ash"); harnessRoot.press(Qt.Key_Return); }],
    () => { harnessRoot.press(Qt.Key_Escape); keys.wait(1300); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); harnessRoot.press(Qt.Key_Return); },
    () => { harnessRoot.click(harnessRoot.tile("ash")); keys.wait(1300); harnessRoot.log("after"); },
]'''

    def test_a_notification_says_so(self):
        seen = self.seen()
        exists = 'There is a layout called ash already'
        self.assertEqual(self.notified, [f"-a|Shell|--|ash wasn't saved|{exists}", f"-a|Shell|--|birch wasn't renamed|{exists}", "-a|Shell|--|birch wasn't deleted|"])
        self.assertEqual((seen['after']['chosen'], seen['after']['line']), ('ash', 'Web will open. The other 2 windows go to workspace 4.'))
        self.assertEqual(self.saved_layouts(), ['ash', 'birch'])


class StuckScriptTest(LayoutsHarness):
    """Reading the layouts hangs, and another opening reads them."""
    SLOW = {'layouts 1': 60}
    STEPS = '''[
    () => harnessRoot.start(),
    () => { harnessRoot.leave(); harnessRoot.start(); },
    [() => harnessRoot.told, () => harnessRoot.log("again")],
]'''

    def test_opening_it_again_works(self):
        self.assertEqual(self.seen()['again']['line'], 'Your editor, your browser and a terminal will open.')


class LateFirstAnswerTest(LayoutsHarness):
    LAYOUTS = {'reading': saved('reading', ['web'], ['pen'])}
    SLOW = {'layouts 1': 1.5}
    STEPS = '''[
    () => { harnessRoot.start(); harnessRoot.type("reading"); },
    () => { harnessRoot.log("before"); harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_Up); harnessRoot.press(Qt.Key_Return); },
    [() => harnessRoot.told, () => { harnessRoot.log("came"); harnessRoot.press(Qt.Key_Return); }],
    () => {},
]'''

    def test_the_first_match_is_chosen_as_it_arrives(self):
        seen = self.seen()
        self.assertEqual((seen['before']['tiles'], seen['before']['chosen'], seen['before']['open']), ([], None, True))
        self.assertEqual((seen['came']['chosen'], seen['came']['main']), ('reading', ['Open', True]))
        self.assertEqual(self.did, [['open', '--', 'saved:reading']])


class NoScriptTest(LayoutsHarness):
    """The script fails, isn't there, or can't even be started."""
    STEPS = '''[
    () => harnessRoot.start(),
    [() => WindowLayouts.line !== "", () => { harnessRoot.log("failed"); harnessRoot.press(Qt.Key_Return); harnessRoot.press(Qt.Key_End); }],
    () => harnessRoot.log("save"),
]'''

    def says_so(self):
        seen = self.seen()
        self.assertEqual((seen['failed']['line'], seen['failed']['main']), ("The layouts couldn't be read, so none can be opened now.", ['Open', False]))
        self.assertEqual((seen['save']['open'], seen['save']['main']), (True, ['Save', False]))
        self.assertEqual(self.did, [])

    def test_it_fails(self):
        (self.home / 'config/hypr/hyprland/scripts/hyprlayout.py').write_text('raise SystemExit(1)')
        self.says_so()

    def test_it_is_missing(self):
        (self.home / 'config/hypr/hyprland/scripts/hyprlayout.py').unlink()
        self.says_so()

    def test_it_cant_start(self):
        (self.fakes / 'python3').unlink()
        self.says_so()


class NoPlayerTest(LayoutsHarness):
    HAS = ('web', 'pen', 'kitty')
    LAYOUTS = {'clips': saved('clips', ['mpv', '--', '/etc/hostname', '/etc/hosts'], None), 'mixed': saved('mixed', ['web'], None)}
    STEPS = '''[
    () => harnessRoot.start(),
    [() => harnessRoot.told, () => { harnessRoot.click(harnessRoot.tile("clips")); harnessRoot.log("clips"); harnessRoot.press(Qt.Key_Return); harnessRoot.press(Qt.Key_Right); harnessRoot.log("mixed"); }],
]'''

    def test_videos_without_mpv(self):
        seen = self.seen()
        self.assertEqual(dict(seen['clips']['tiles'])['clips'], '2 videos')
        self.assertEqual((seen['clips']['line'], seen['clips']['main'], seen['clips']['open']), ("mpv isn't installed.", ['Open', False], True))
        self.assertEqual((seen['mixed']['line'], seen['mixed']['main']), ("Web will open. mpv isn't installed.", ['Open', True]))
        self.assertEqual(self.did, [])


if __name__ == '__main__':
    unittest.main()
