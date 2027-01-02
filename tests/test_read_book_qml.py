#!/usr/bin/env python3
"""A book opened from the shell (Reader.read), in isolated, offscreen Quickshell: what the Reading card's page, its rows, the
covers of Continue reading (ContinueRow) and the item menu ask a stand-in koreader.py for (tests/test_koreader.py checks the real one), that each says it's starting,
and what each answer does: Kavita's web page where there's no KOReader or no key for it, a notification with the reason
for the rest, and both when KOReader stops as it starts. The page leaving as KOReader's window shows needs a compositor,
which this has none of. xdg-open and notify-send are stand-ins that log.

Run with: python3 tests/run.py read_book
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

URL = 'https://read.example'
# How koreader.py answers for each chapter
ANSWERS = {'1': {'state': 'not_installed', 'error': "KOReader isn't installed"}, '2': {'state': 'not_configured', 'error': 'no kavita-koreader token in the keyring'},
           '3': {'state': 'unreachable', 'error': 'no answer from read.example'}, '4': {'state': 'ok', 'error': '', 'stopped': 'KOReader stopped as it started'},
           '5': {'state': 'open', 'error': ''}, 'series:9': {'state': 'rejected', 'error': 'the server refused the token (401)'}}

KOREADER = '''import json, sys, time
open(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')
time.sleep(0.3)
answer = %r.get(sys.argv[2]) or sys.exit(1)
print(json.dumps(answer))
'''

READER = '''import sys, time
open(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')
time.sleep(0.5)
print('{"state": "unreachable", "error": "not in this test"}')
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    ReadingBar {
        id: pill
    }
    function find(item, name) {
        if (item.objectName === name && item.visible)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function book(chapter) {
        return {title: "Book " + chapter, kind: "book", seriesId: 9, url: "%(url)s/library/2/series/9/book/" + chapter};
    }
    function cover(at) {
        return shelf.view.itemAtIndex(at);
    }
    function waiting() { // Each cover, whether its wait shows
        return [0, 1, 2].map(at => harness.find(harness.cover(at), "coverBusy") !== null);
    }
    property int waits: 0
    property bool left: false
    property int step: 0
    property int waited: 0
    readonly property var others: ["1", "2", "3", "4", "6"]
    StepTimer {
        interval: 50
        running: Config.ready
        onFired: {
            if (Reader.starting.length > 0 && ++harness.waited < 200)
                return; // Each waits for the last one's answer
            harness.waited = 0;
            switch (harness.step++) {
            case 0:
                Library.bookAsked = 9;
                Library.bookPage = {state: "ok", item: Object.assign({read: false, pagesRead: 3, pages: 20, progress: 0.15, next: "", genres: [], writers: [], summary: "", year: "1895"},
                    harness.book("3")), parts: [{id: 5, kind: "volume", number: "1", chapters: 1, title: "", pages: 20, pagesRead: 0, read: false, url: harness.book("5").url},
                    {id: 3, kind: "volume", number: "2", chapters: 1, title: "", pages: 20, pagesRead: 0, read: false, url: harness.book("3").url}]};
                page.active = true;
                return;
            case 1:
                const read = harness.find(page.item, "continueReading");
                read.clicked();
                harness.say("page", [Reader.starting, read.busy, harness.left, harness.find(pill, "readStarting")?.active]);
                read.clicked(); // Again before it opens: nothing more
                return;
            case 2:
                harness.say("page after a failure", [harness.find(page.item, "continueReading").busy, harness.left, harness.find(pill, "readStarting")?.active]);
                const row = harness.find(page.item, "part");
                row.tapped();
                harness.say("row", [Reader.starting, row.busy, harness.find(page.item, "continueReading").busy]);
                return;
            case 3:
                harness.say("open already", harness.left);
                page.active = false;
                harness.left = false;
                shelf.view.width = shelf.width;
                shelf.view.forceLayout();
                harness.say("cover says", harness.cover(0).Accessible.name);
                harness.cover(0).activated();
                harness.say("cover", [Reader.starting, harness.waiting(), harness.left]);
                harness.cover(0).activated(); // Again, and another, before it opens: nothing more
                harness.cover(1).activated();
                return;
            case 4:
                harness.say("cover after a failure", [harness.waiting(), harness.left]);
                harness.cover(1).activated();
                return;
            case 5:
                harness.say("cover open already", harness.left);
                harness.cover(2).activated();
                harness.say("manga", [Reader.asked, LeftSidebar.tab, GlobalStates.sidebarLeftOpen]);
                return;
            case 6:
                harness.cover(2).activated(); // While its volume is on its way
                return;
            case 7:
                if (Reader.volume.status === "loading" && harness.waits++ < 100) {
                    harness.step--;
                    return;
                }
                Reader.close();
                Reader.read({title: "Found", kind: "book", seriesId: 9, url: "%(url)s/library/2/series/9"}, go => go()); // As the launcher finds it
                return;
            default:
                if (harness.step - 9 < harness.others.length) {
                    MediaMenus.book(harness.book(harness.others[harness.step - 9]), true, go => go(), false)[0].action();
                    return;
                }
                if (harness.step < 34) // The last one's notification is on its way
                    return;
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
    Item {
        id: card
        function leave(go) {
            harness.left = true;
            go();
        }
        function openMenu() {}
    }
    ContinueRow {
        id: shelf
        width: 600
        cellWidth: 120
        cellHeight: 220
        leave: card.leave
        entries: [Object.assign({subtitle: "Chapter 9", progress: 0.4}, harness.book("3")), Object.assign({subtitle: "Chapter 2", progress: 0.1}, harness.book("5"), {seriesId: 10}),
            {title: "Kite Days", subtitle: "Vol. 3", kind: "manga", seriesId: 11, progress: 0.5, url: "%(url)s/library/1/series/11/manga/7"}]
    }
    Loader {
        id: page
        active: false
        sourceComponent: ReadingBookPage {
            host: card
            room: 600
            width: 400
        }
    }
}
'''


class ReadBookTest(ShellHarnessTest):
    SHELL = HARNESS % {'url': URL}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.stub_bar_popups()
        (self.home / 'config/illogical-impulse/fork.json').write_text(json.dumps({'library': {'read': True, 'kavitaUrl': URL}}))
        asked = self.home / 'asked'
        scripts = self.config / 'scripts/homeserver'
        (scripts / 'koreader.py').write_text(KOREADER % (str(asked), ANSWERS))
        for name in ('library.py', 'homeserver.py'):
            (scripts / name).write_text('print(\'{"state": "unreachable", "error": "not in this test"}\')\n')
        volumes = self.home / 'volumes'
        (scripts / 'kavita_reader.py').write_text(READER % str(volumes))
        tools = self.home / 'bin'
        tools.mkdir()
        for tool in ('xdg-open', 'notify-send'):
            (tools / tool).write_text(f'#!/bin/sh\necho "$@" >> {self.home / tool}\n')
            (tools / tool).chmod(0o755)
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = [line.split()[:2] for line in asked.read_text().splitlines()]
        self.volumes = volumes.read_text().splitlines()
        self.opened = (self.home / 'xdg-open').read_text().splitlines()
        self.notified = (self.home / 'notify-send').read_text().splitlines()

    def test_the_page_waits_on_what_was_pressed(self):
        self.assertEqual(self.values['page'], ['3', True, False, True], 'starting: the button and the pill spin, the page stays')
        self.assertEqual(self.values['page after a failure'], [False, False, False], 'the page stays, its button back')
        self.assertEqual(self.values['row'], ['5', True, False], 'a volume opens from its row, which spins')
        self.assertTrue(self.values['open already'], 'the page leaves for the window it has')

    def test_a_cover_reads_on_and_waits_on_itself(self):
        self.assertEqual(self.values['cover says'], 'Continue reading, Book 3, Chapter 9')
        self.assertEqual(self.values['cover'], ['3', [True, False, False], False], 'starting: that cover says so, and the card stays')
        self.assertEqual(self.values['cover after a failure'], [[False, False, False], False], 'the card stays, its cover as it was')
        self.assertTrue(self.values['cover open already'], 'the card leaves for the window it has')

    def test_a_mangas_cover_opens_its_volume_in_the_sidebar_once(self):
        self.assertEqual(self.values['manga'], ['7', 'read', True])
        self.assertEqual(self.volumes, [f'read {URL} 7'], 'a second press while it loads asks for nothing more')

    def test_every_place_asks_for_its_book_once(self):
        self.assertEqual(self.asked, [[URL, chapter] for chapter in ('3', '5', '3', '5', 'series:9', '1', '2', '3', '4', '6')])

    def test_what_cannot_use_koreader_opens_kavitas_page(self):
        self.assertEqual([url.rsplit('/', 1)[1] for url in self.opened], ['1', '2', '4'], 'not installed, no key, and stopped as it started')

    def test_any_failure_says_why(self):
        self.assertEqual(self.notified, [f"-a Shell Couldn't open {title} {error}" for title, error in (
            ('Book 3', 'no answer from read.example'), ('Book 3', 'no answer from read.example'), ('Found', 'the server refused the token (401)'), ('Book 3', 'no answer from read.example'),
            ('Book 4', 'KOReader stopped as it started'), ('Book 6', 'koreader.py gave no answer'))])


if __name__ == '__main__':
    unittest.main()
