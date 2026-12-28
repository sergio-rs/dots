#!/usr/bin/env python3
"""A series opened in the left sidebar's Read tab before Kavita answers (ReadTab.openBook, SidebarItemPage,
ReadingBookPage), in isolated, offscreen Quickshell, against a stand-in library.py that answers each series when the
harness lets it: the click shows the page with what the shelf held (its title, kind, cover and how far in), the answer
brings the volumes under it with nothing there moving, and one that comes late, for a series left meanwhile, doesn't
take the page of the one open. End and Home reach the ends of a list still being built. One opened before shows its volumes
at the click (tests/test_kept_book_pages_qml.py has when it doesn't). And the click over a list of 2,000 series ends in far less than
the seconds it took: the frames themselves aren't seen here, they're measured by hand.

Run with: python3 tests/run.py open_item
"""
import json
import unittest

from shell_harness import ShellHarnessTest

# Answers `series` once the file that lets it is there, and goes on through the SIGTERM the shell stops it with, as one
# whose answer was already on its way when the next series was clicked
SCRIPT = '''import json, signal, sys, time
from pathlib import Path
signal.signal(signal.SIGTERM, signal.SIG_IGN)
if sys.argv[1] != 'series':
    print(json.dumps({'state': 'unreachable', 'error': 'not in this test'}))
    sys.exit()
id = int(sys.argv[3])
for _ in range(400):
    if Path('SCRATCH', f'answer-{id}').exists():
        break
    time.sleep(0.05)
parts = [{'id': f'volume-{n}', 'kind': 'volume', 'number': str(n), 'title': '', 'chapters': 8, 'pages': 200, 'pagesRead': 0, 'progress': 0,
          'read': False, 'url': f'https://kavita.example/library/1/series/{id}/manga/{n}'} for n in range(1, 41)]
print(json.dumps({'state': 'ok', 'error': '', 'item': {'seriesId': id, 'libraryId': 1, 'kind': 'manga', 'title': {82: 'Night Shift Machines', 77: 'Glasshouse'}[id],
    'next': 'Vol. 3 Ch. 21', 'year': '2021', 'writers': ['Artist'], 'genres': ['Drama'], 'summary': 'A mechanic keeps the delivery robots running.',
    'pages': 8000, 'pagesRead': 4000, 'progress': 0.5, 'read': False, 'url': parts[0]['url']}, 'parts': parts}))
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.services
import qs.modules.ii.sidebarLeft.read
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property var series: [
        {seriesId: 82, libraryId: 1, kind: "manga", title: "Night Shift Machines", subtitle: "Manga", cover: "COVER", progress: 0.5, url: ""},
        {seriesId: 77, libraryId: 1, kind: "manga", title: "Glasshouse", subtitle: "Manga", cover: "", progress: 0, url: ""}]

    FloatingWindow {
        implicitWidth: 460
        implicitHeight: 900
        ReadTab {
            id: tab
            anchors.fill: parent
        }
    }
    function findAll(item, name) {
        const found = item.objectName === name && item.visible ? [item] : [];
        for (const child of item.children)
            found.push(...harness.findAll(child, name));
        return found;
    }
    readonly property Item page: harness.findAll(tab, "bookPage")[0] ?? null
    function find(name) {
        const page = harness.findAll(tab, "bookPage")[0];
        return page ? harness.findAll(page, name)[0] ?? null : null;
    }
    function image(item) {
        if ("sourceSize" in item)
            return item;
        for (const child of item.children) {
            const found = harness.image(child);
            if (found)
                return found;
        }
        return null;
    }
    function shown() {
        const page = harness.findAll(tab, "bookPage")[0];
        if (!page)
            return null;
        const at = {};
        for (const name of ["itemPageHeading", "itemCover", "itemNext", "itemFacts", "itemProgress", "itemLeft", "continueReading"])
            at[name] = harness.find(name)?.mapToItem(page, 0, 0).y;
        return {title: harness.find("itemPageHeading").label, kind: harness.find("itemPageHeading").note, cover: String(harness.image(harness.find("itemCover")).source),
            progress: harness.find("itemProgress")?.value ?? null, button: [harness.find("continueReading").label, harness.find("continueReading").enabled],
            state: harness.find("itemState")?.label ?? null, volumes: harness.find("partList")?.count ?? 0, rows: harness.findAll(page, "part").length, at: at};
    }
    function say(name) {
        console.log("TEST " + name + ": " + JSON.stringify(harness.shown()));
    }
    function answer(id) {
        Quickshell.execDetached(["touch", "SCRATCH/answer-" + id]);
    }
    property int waited: 0
    function until(ready) { // The step again until it is, for at most 10 s
        if (ready || ++harness.waited > 50) {
            harness.waited = 0;
            return true;
        }
        harness.at--;
        return false;
    }
    property int at: 0
    readonly property var steps: [
        () => {
            Library.series = harness.series;
            Library.read.succeed(true);
            LeftSidebar.open("read");
        },
        () => {
            tab.openBook(harness.series[0]);
            harness.say("at the click");
        },
        () => {},
        () => {
            harness.say("before the answer");
            harness.answer(82);
        },
        () => {
            if (harness.until(harness.findAll(harness.page, "part").length > 0 && !harness.findAll(harness.page, "waitingRow").length))
                harness.say("answered");
        },
        () => { // The End key's, on a list whose last rows aren't built
            const rows = harness.findAll(harness.page, "part");
            console.log("TEST ends: " + JSON.stringify([rows[0].label, KeyNav.endRow(rows[0], true)?.label, KeyNav.endRow(harness.findAll(harness.page, "part")[0], false)?.label]));
        },
        () => tab.closeBook(true),
        () => { // Left before its answer, which comes once another is open
            Quickshell.execDetached(["rm", "SCRATCH/answer-82"]);
            tab.openBook(harness.series[0]);
        },
        () => {
            tab.closeBook(true);
            tab.openBook(harness.series[1]);
            harness.answer(82);
        },
        () => {},
        () => {},
        () => {
            harness.say("another's answer came");
            harness.answer(77);
        },
        () => {
            if (harness.until(Library.bookPage.state === "ok"))
                harness.say("its own came");
        },
        () => { // Opened before, and no answer now
            tab.closeBook(true);
            Quickshell.execDetached(["rm", "SCRATCH/answer-82", "SCRATCH/answer-77"]);
        },
        () => {
            tab.openBook(harness.series[0]);
            harness.say("opened again");
            tab.closeBook(true);
            harness.answer(82); // What was asked for ends before the next starts
        },
        () => {
            Library.series = harness.series.concat(Array.from({length: 2000}, (_, i) => Object.assign({}, harness.series[1], {seriesId: 1000 + i, title: "Series " + i})));
        },
        () => {
            const start = Date.now();
            tab.openBook(Library.series[2001]);
            console.log("TEST among 2,000: " + JSON.stringify([harness.shown().title, Date.now() - start]));
        },
        () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 200
        running: Config.ready && ForkConfig.ready
        onFired: harness.steps[harness.at++]()
    }
}
'''


class OpenItemTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'library': {'kavitaUrl': 'https://kavita.example'}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        cover = self.config / 'assets/demo/covers/alice-s-adventures-in-wonderland.jpg'
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('COVER', str(cover)).replace('SCRATCH', str(self.scratch)))
        (self.config / 'scripts/homeserver/library.py').write_text(SCRIPT.replace('SCRATCH', str(self.scratch)))
        self.cover = f'file://{cover}'
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_the_click_shows_the_page_with_what_the_shelf_held(self):
        for moment in ('at the click', 'before the answer'):
            page = self.values[moment]
            self.assertIsNotNone(page, f'{moment}: the page is there')
            self.assertEqual([page['title'], page['kind'], page['cover'], page['progress'], page['button']],
                             ['Night Shift Machines', 'Manga', self.cover, 0.5, ['Continue reading', False]], moment)
            self.assertEqual([page['state'], page['volumes']], ['Loading', 0], moment)

    def test_the_answer_brings_the_volumes_and_moves_nothing(self):
        before, after = self.values['before the answer'], self.values['answered']
        self.assertEqual([after['state'], after['volumes'], after['button']], [None, 40, ['Continue reading', True]])
        self.assertGreater(after['rows'], 5, 'the rows in view are built')
        self.assertEqual(after['at'], before['at'], 'what was there stays where it was')

    def test_end_and_home_reach_rows_not_built_yet(self):
        self.assertEqual(self.values['ends'], ['Vol. 1', 'Vol. 40', 'Vol. 1'])

    def test_a_late_answer_for_another_series_leaves_the_page_alone(self):
        late, own = self.values["another's answer came"], self.values['its own came']
        self.assertEqual([late['title'], late['state'], late['volumes']], ['Glasshouse', 'Loading', 0])
        self.assertEqual([own['title'], own['state'], own['volumes']], ['Glasshouse', None, 40], 'its own comes after')

    def test_one_opened_before_shows_its_volumes_at_the_click(self):
        again = self.values['opened again']
        self.assertEqual([again['title'], again['state'], again['volumes']], ['Night Shift Machines', None, 40])

    def test_a_click_among_thousands_of_series_does_not_hold_the_shell(self):
        title, took = self.values['among 2,000']
        self.assertEqual(title, 'Series 1999')
        self.assertLess(took, 2000, 'ms: it took over 6,000 with the list copied for each series, and takes tens')


if __name__ == '__main__':
    unittest.main()
