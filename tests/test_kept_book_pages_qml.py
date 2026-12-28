#!/usr/bin/env python3
"""A series' last page, kept to open on at the click (Library.keptBooks), in isolated, offscreen Quickshell against
stand-in scripts: it shows while the shelf has the series read as far as it says, and not once another device has read on,
Kavita's address has changed, the menu has marked it, or the shell's reader or KOReader has written a page. The shelf keeps saying what it
said through each write, as it does until Kavita answers it anew, so only the write itself drops what is kept. A
refresh that fails says so over what is kept.

Run with: python3 tests/run.py kept_book
"""
import json
import unittest

from shell_harness import ShellHarnessTest
from test_open_item_qml import HARNESS as OPEN_HARNESS

# What each stand-in does goes by files in SCRATCH: `hold` keeps a page's answer back and `hold-write` a write's, `down` is
# a Kavita that doesn't answer, `shelf` lets the lists answer, `save` has the reader write a page, `quit` closes KOReader
WAIT = '''import json, select, sys, time
from pathlib import Path
def there(name):
    return Path('SCRATCH', name).exists()
def until(ready):
    for _ in range(300):
        if ready():
            return
        time.sleep(0.03)
def say(**answer):
    print(json.dumps(answer), flush=True)
'''
LIBRARY = WAIT + '''
command = sys.argv[1]
if command == 'book':
    until(lambda: not there('hold-write'))
    say(state='ok', error='')
elif command == 'read' and there('shelf'):
    say(state='ok', error='', libraries=[], series=[{'seriesId': id, 'libraryId': 1, 'kind': 'manga', 'title': title, 'subtitle': 'Manga', 'cover': '',
        'progress': 0.5, 'url': ''} for id, title in ((82, 'Night Shift Machines'), (77, 'Glasshouse'))], **{'continue': []})
elif command == 'series' and not there('down'):
    until(lambda: not there('hold'))
    say(state='ok', error='', item={'seriesId': int(sys.argv[3]), 'libraryId': 1, 'kind': 'manga', 'title': 'Of ' + sys.argv[2], 'next': 'Vol. 3 Ch. 21', 'year': '',
        'writers': [], 'genres': [], 'summary': '', 'pages': 8000, 'pagesRead': 4000, 'progress': 0.5, 'read': False, 'url': ''},
        parts=[{'id': f'volume-{n}', 'kind': 'volume', 'number': str(n), 'title': '', 'chapters': 8, 'pages': 200, 'pagesRead': 0, 'progress': 0, 'read': False,
                'url': ''} for n in range(1, 41)])
else:
    say(state='unreachable', error='not in this test')
'''
KAVITA_READER = WAIT + '''
if sys.argv[1] == 'send':
    say(left=0)
    sys.exit()
say(state='ok', error='', folder='SCRATCH', files=[], offline=False, chapter={'id': 9, 'seriesId': 77, 'libraryId': 1, 'volumeId': 1, 'title': 'Glasshouse',
    'subtitle': 'Vol. 1', 'pages': 2, 'page': 0, 'rtl': True, 'sizes': [[10, 15], [10, 15]], 'pairs': [0, 1], 'next': 0})
closed = lambda: select.select([sys.stdin], [], [], 0)[0] and not sys.stdin.readline()
until(lambda: there('save') or closed())
if there('save'):
    say(saved=1)
until(closed)
'''
KOREADER = WAIT + '''
say(state='ok', error='', chapter='5')
until(lambda: there('quit'))
'''

STEPS = '''    function files(command, name) {
        Quickshell.execDetached([command, "SCRATCH/" + name]);
    }
    function shelf(progress) {
        Library.series = harness.series.map(item => Object.assign({}, item, {progress: progress}));
    }
    // What the click shows, before anything can answer
    function click(name, series) {
        tab.openBook(series);
        const page = harness.shown();
        console.log("TEST " + name + ": " + JSON.stringify([page.state, page.volumes, page.progress, page.button[1]]));
    }
    readonly property bool answered: Library.bookPage.state !== "loading"
    property real readAt: 0
    property int at: 0
    readonly property var kept: [ // Opened, its answer kept, and closed
        () => tab.openBook(harness.series[1]),
        () => {
            if (harness.until(harness.answered))
                tab.closeBook(true);
        }]
    readonly property var steps: [
        () => {
            harness.shelf(0.5);
            Library.read.succeed(true);
            LeftSidebar.open("read");
        },
        ...harness.kept,
        () => harness.click("kept", harness.series[1]),
        () => {
            tab.closeBook(true);
            harness.files("touch", "down");
        },
        // Kavita can't be reached: the shelf agrees with what is kept, then another device has read on
        () => tab.openBook(harness.series[1]),
        () => {
            if (!harness.until(harness.answered))
                return;
            console.log("TEST couldn't refresh: " + JSON.stringify([harness.find("itemState")?.label, harness.find("itemState")?.subtitle, harness.shown().volumes]));
            tab.closeBook(true);
            harness.shelf(0.75);
        },
        () => harness.click("read on elsewhere", harness.series[1]),
        () => {
            if (!harness.until(harness.answered))
                return;
            const page = harness.shown();
            console.log("TEST read on elsewhere, no Kavita: " + JSON.stringify([page.state, page.volumes, page.progress, page.button[1]]));
            tab.closeBook(true);
            harness.shelf(0.5);
            harness.files("rm", "down");
            harness.files("touch", "hold");
        },
        // Another server: what is kept is the first one's, and so is an answer still on its way as the address changes
        () => {
            Library.openBook(82);
        },
        () => {
            ForkConfig.options.library.kavitaUrl = "https://other.example";
            harness.files("rm", "hold");
        },
        () => {
            if (!harness.until(harness.answered))
                return;
            Library.closeBook();
            harness.click("another server", harness.series[1]);
            tab.closeBook(true);
            harness.click("another server, answered late", harness.series[0]);
            tab.closeBook(true);
        },
        () => {
            ForkConfig.options.library.kavitaUrl = "https://kavita.example";
        },
        // The menu's Mark as read, still being written, then done with an answer from before it
        ...harness.kept,
        () => {
            harness.files("touch", "hold-write");
            harness.files("touch", "hold");
        },
        () => {
            MediaMenus.book(harness.series[1], false, go => go(), false).find(entry => entry.text === "Mark as read").action();
            harness.click("being marked", harness.series[1]);
            harness.files("rm", "hold");
        },
        () => {
            if (!harness.until(harness.answered))
                return;
            tab.closeBook(true);
            harness.files("rm", "hold-write");
        },
        () => {
            if (harness.until(Library.writesSince() >= 0))
                harness.click("marked", harness.series[1]);
        },
        () => tab.closeBook(true),
        // The shell's reader writes a page: what was kept before it, and an answer that was on its way
        ...harness.kept,
        () => {
            tab.openBook(harness.series[0]);
        },
        () => {
            if (!harness.until(harness.answered))
                return;
            tab.closeBook(true);
            harness.files("touch", "hold");
            Reader.read({title: "Glasshouse", url: "https://kavita.example/library/1/series/77/manga/9"}, go => go());
        },
        () => {
            if (harness.until(Reader.ready))
                Library.openBook(77);
        },
        () => harness.files("touch", "save"),
        () => {},
        () => harness.files("rm", "hold"),
        () => {
            if (!harness.until(harness.answered))
                return;
            Library.closeBook();
            harness.readAt = Library.readFetchedAt;
            Reader.close();
        },
        () => {
            if (!harness.until(Library.readFetchedAt !== harness.readAt))
                return;
            harness.click("a page read, answered late", harness.series[1]);
            tab.closeBook(true);
            harness.click("a page read", harness.series[0]);
            tab.closeBook(true);
        },
        // KOReader closes
        ...harness.kept,
        () => Reader.read({title: "Glasshouse", url: "https://kavita.example/library/1/series/77/book/5"}, go => go()),
        () => {
            Reader.windowsHere = [{title: "Glasshouse - KOReader"}];
            harness.readAt = Library.readFetchedAt;
            harness.files("touch", "quit");
        },
        () => {
            if (harness.until(Library.readFetchedAt !== harness.readAt))
                harness.click("KOReader closed", harness.series[1]);
        },
        () => tab.closeBook(true),
        // Pages read with no Kavita go to it once it answers
        ...harness.kept,
        () => harness.files("touch", "shelf"),
        () => Library.refreshRead(),
        () => {
            if (harness.until(!Reader.unsent))
                harness.click("pages sent", harness.series[1]);
        },
        () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
'''

HARNESS = (OPEN_HARNESS.partition('    property int at: 0\n')[0] + STEPS + '    StepTimer {' + OPEN_HARNESS.partition('    StepTimer {')[2]).replace(
    'import QtQuick\n', 'import qs.modules.ii.bar.library\nimport QtQuick\n', 1)


class KeptBookPagesTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'library': {'kavitaUrl': 'https://kavita.example'}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')
    KEPT, ANEW = [None, 40, 0.5, True], ['Loading', 0, 0.5, False]  # Its state, its volumes, how far in, and whether Continue reading can be pressed

    def run_once(self):
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('COVER', '').replace('SCRATCH', str(self.scratch)))
        for name, script in (('library', LIBRARY), ('kavita_reader', KAVITA_READER), ('koreader', KOREADER)):
            (self.config / f'scripts/homeserver/{name}.py').write_text(script.replace('SCRATCH', str(self.scratch)))
        # KOReader's window, as the compositor this has none of would list it
        reader, windows = self.config / 'services/Reader.qml', 'readonly property var bookWindows: ToplevelManager.toplevels.values.'
        text = reader.read_text()
        self.assertEqual(text.count(windows), 1)
        reader.write_text(text.replace(windows, 'property var windowsHere: []\n    readonly property var bookWindows: root.windowsHere.'))
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_it_opens_on_what_was_kept(self):
        self.assertEqual(self.values['kept'], self.KEPT)

    def test_a_refresh_that_fails_says_so(self):
        label, note, volumes = self.values["couldn't refresh"]
        self.assertEqual([label, volumes], ["Can't reach Kavita", 40])
        self.assertRegex(note, r"^Couldn't refresh · from \d")

    def test_one_read_on_elsewhere_shows_the_shelfs_progress(self):
        self.assertEqual(self.values['read on elsewhere'], ['Loading', 0, 0.75, False])
        self.assertEqual(self.values['read on elsewhere, no Kavita'], ["Can't reach Kavita", 0, 0.75, False])

    def test_another_servers_is_not_shown(self):
        self.assertEqual(self.values['another server'], self.ANEW)
        self.assertEqual(self.values['another server, answered late'], self.ANEW)

    def test_a_mark_drops_it_as_it_is_asked_for_and_as_it_ends(self):
        self.assertEqual(self.values['being marked'], self.ANEW)
        self.assertEqual(self.values['marked'], self.ANEW)

    def test_a_page_read_in_the_shell_drops_it(self):
        self.assertEqual(self.values['a page read'], self.ANEW)
        self.assertEqual(self.values['a page read, answered late'], self.ANEW)

    def test_koreader_closing_drops_it(self):
        self.assertEqual(self.values['KOReader closed'], self.ANEW)

    def test_pages_sent_late_drop_it(self):
        self.assertEqual(self.values['pages sent'], self.ANEW)


if __name__ == '__main__':
    unittest.main()
