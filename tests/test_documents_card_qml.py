#!/usr/bin/env python3
"""The bar's Documents pill (DocumentsBar) and its hover card (DocumentsPopup) in isolated, offscreen Quickshell, with
Paperless's answers from a stand-in for library.py: with the module off nothing is asked and the pill hides; on, the
count comes at once with no card opened, and again on the service's timer; the pill is filled with how many documents
wait while any do and outlined with no count otherwise, and a click opens the left sidebar on Documents (a second
closes it). The card says it's loading until the first answer, asks nothing as it opens again while the answer is
fresh, shows To review (the first three waiting, Reviewed at each one's end and the rest in its menu, the count by See all)
and the latest documents' first pages, and in place of them nothing to review, Paperless not set up (with the command
to run), its token refused, or Paperless out of reach. A click on a row asks for its PDF, one download at a time (the
other rows, the latest's shelf and the menus wait for it), Reviewed takes the row out at once, and its search shows the
results with the text that matched, See all in the sidebar handing the words on to the Docs tab, whose search they stay
once the card is gone. library.py's own tests cover what it asks Paperless.

Run with: python3 tests/run.py documents_card
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

BASE = 'https://docs.invalid'


def doc(n, correspondent='Northwind Energy', kind='Invoice'):
    return {'id': n, 'title': f'Document {n}', 'correspondent': correspondent, 'type': kind, 'created': f'2026-12-{n:02d}',
            'added': f'2026-12-{n:02d}T09:30:00Z', 'cover': '', 'url': f'{BASE}/documents/{n}/details'}


ANSWER = {'state': 'ok', 'error': '', 'inboxTags': [1], 'waitingCount': 5, 'count': 40,
          'waiting': [doc(18), doc(17, correspondent=''), doc(16), doc(15)],
          'latest': [doc(18), doc(12, kind=''), doc(11)]}
FOUND = {'state': 'ok', 'error': '', 'query': 'luz', 'count': 7,
         'documents': [dict(doc(18), highlights='importe total de la luz 62,40 €'), dict(doc(12), highlights='')]}
# Stands in for python3: writes down how it was called, and answers as library.py does (any other command fails)
STAND_IN = '''#!/bin/sh
printf '%s\\n' "python3 $*" >> "LOG"
case "$2" in
    documents) echo 'ANSWER' ;;
    document-search) echo 'FOUND' ;;
    document-open) echo '{"state": "ok", "error": "", "path": "/cache/18.pdf"}' ;;
    document-reviewed) echo '{"state": "ok", "error": ""}' ;;
    *) exit 1 ;;
esac
'''
XDG_OPEN = '''#!/bin/sh
printf '%s\\n' "xdg-open $*" >> "LOG"
'''

# The stand-in frame's close: as the real one's, the card stays active through its fade out, unless it's asked for again
CLOSES = '''function forceClose(now) { fade.restart(); }
    property Timer fade: Timer { interval: 300; onTriggered: root.active = false }
    onActiveChanged: if (root.active) fade.stop()'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.ii.bar.homeserver
import qs.modules.ii.sidebarLeft.documents
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    Item {
        width: 600
        height: 900
        DocumentsBar { id: pill }
    }
    Item {
        width: 460
        height: 900
        DocumentsTab {
            id: tab
            anchors.fill: parent
        }
    }
    readonly property var card: pill.children.find(child => child.hoverTarget === pill) ?? null

    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function findAll(item, name) {
        const found = item.objectName === name ? [item] : [];
        for (const child of item.children)
            found.push(...harnessRoot.findAll(child, name));
        return found;
    }
    function visibleText(item) {
        if (!item.visible)
            return [];
        const text = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            text.push(...harnessRoot.visibleText(child));
        return text;
    }
    // What a frame does for the shelf's ListView, which draws a model's new rows then: the harness has no window
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            harnessRoot.settle(child);
    }
    function pillShows() {
        const icon = harnessRoot.find(pill, "documentsIcon");
        const count = harnessRoot.find(pill, "documentsCount");
        return [icon.fill, count.visible ? count.text : ""];
    }
    function rows() {
        return harnessRoot.findAll(harnessRoot.card.contentItem, "waitingRow").filter(row => row.visible).map(row => row.label);
    }
    function problem() {
        const row = harnessRoot.find(harnessRoot.card.contentItem, "paperlessProblem");
        return [row.visible, row.label, row.subtitle, harnessRoot.find(harnessRoot.card.contentItem, "latestShelf").visible,
            harnessRoot.findAll(harnessRoot.card.contentItem, "waitingRow").filter(row => row.visible).length];
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    property real fetchedAt: 0
    property int at: 0
    property var steps: [
        () => { // Past the time library.py's stand-in takes to answer, had anything asked it
            harnessRoot.log("built and shut", [harnessRoot.card.name, harnessRoot.card.active, Documents.state, pill.visible]);
            harnessRoot.log("pill before", harnessRoot.pillShows());
            ForkConfig.options.library.documents = true; // Asks at once, on its own
        },
        () => {
            harnessRoot.log("pill on start", [harnessRoot.card.active, pill.visible, harnessRoot.pillShows()]);
            Documents.state = ""; // As before the first answer
            harnessRoot.card.active = true;
            harnessRoot.log("loading", harnessRoot.visibleText(harnessRoot.card.contentItem));
            Documents.refresh();
        },
        () => {
            const card = harnessRoot.card.contentItem;
            harnessRoot.settle(card);
            harnessRoot.log("opened", [Documents.state, harnessRoot.visibleText(card)]);
            harnessRoot.log("waiting rows", harnessRoot.findAll(card, "waitingRow").map(row => [row.label, row.subtitle]));
            harnessRoot.log("latest", harnessRoot.find(card, "latestShelf").items.map(item => [item.title, item.subtitle]));
            harnessRoot.log("pill waiting", harnessRoot.pillShows());
            const rows = harnessRoot.findAll(card, "waitingRow");
            const menu = harnessRoot.find(card, "itemMenu");
            harnessRoot.log("row buttons", rows.map(row => harnessRoot.findAll(row, "reviewed").length));
            rows[1].menuRequested();
            harnessRoot.log("row menu", [menu.entries.map(entry => entry.text), rows.map(row => row.selected)]);
            menu.entries.find(entry => entry.text === "Open in Paperless").action();
            menu.close();
            rows[0].tapped();
            rows[1].tapped(); // Not while the first one's downloads
            harnessRoot.log("downloading", [rows.map(row => row.busy), harnessRoot.find(card, "latestShelf").enabled]);
            rows[0].menuRequested();
            harnessRoot.log("row menu downloading", menu.entries.map(entry => entry.text));
            menu.close();
            harnessRoot.fetchedAt = Documents.fetchedAt;
            harnessRoot.card.active = false;
            harnessRoot.card.active = true; // Opened again while the answer is fresh
        },
        () => {
            const card = harnessRoot.card.contentItem;
            harnessRoot.log("fresh again", Documents.fetchedAt === harnessRoot.fetchedAt);
            harnessRoot.findAll(card, "reviewed")[2].clicked();
            harnessRoot.log("reviewed", [harnessRoot.rows(), Documents.waitingCount, harnessRoot.pillShows()]);
            const menu = harnessRoot.find(card, "itemMenu");
            harnessRoot.findAll(card, "waitingRow")[0].menuRequested();
            const entry = text => menu.entries.find(entry => entry.text === text);
            entry("Open").action();
            entry("Reviewed").action();
            menu.close();
            harnessRoot.log("reviewed from the menu", [harnessRoot.rows(), Documents.waitingCount]);
            harnessRoot.find(card, "mediaSearch").text = "luz";
        },
        () => {
            const card = harnessRoot.card.contentItem;
            harnessRoot.settle(card);
            harnessRoot.log("search", [harnessRoot.visibleText(card), harnessRoot.findAll(card, "foundRow").filter(row => row.visible).map(row => [row.label, row.subtitle])]);
            const menu = harnessRoot.find(card, "itemMenu");
            const menuOf = () => {
                harnessRoot.findAll(card, "foundRow")[0].tapped();
                const entries = menu.entries.map(entry => entry.text);
                menu.close();
                return entries;
            };
            const idle = menuOf();
            Documents.opening = 12; // A download out
            harnessRoot.log("result menu", [idle, menuOf()]);
            Documents.opening = 0;
            harnessRoot.find(card, "seeAllInSidebar").tapped(); // The card fades out, and is gone once its fade ends
            harnessRoot.log("search to the sidebar", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab, harnessRoot.find(tab, "documentsSearch").text]);
        },
        () => { // The card gone: the tab keeps the search it was handed
            harnessRoot.settle(tab);
            harnessRoot.log("the tab's search", [harnessRoot.card.active, harnessRoot.find(tab, "searchSaid").visible,
                harnessRoot.findAll(tab, "document-18").filter(row => row.visible).map(row => [row.label, row.subtitle])]);
            GlobalStates.sidebarLeftOpen = false;
            harnessRoot.card.active = true;
        },
        () => {
            const card = harnessRoot.card.contentItem;
            harnessRoot.find(card, "tabLink").clicked();
            harnessRoot.log("see all", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            GlobalStates.sidebarLeftOpen = false;
            pill.clicked();
            harnessRoot.log("pill click", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
            pill.clicked();
            harnessRoot.log("pill click again", GlobalStates.sidebarLeftOpen);
            Documents.waitingCount = 1234;
            harnessRoot.log("pill many", harnessRoot.pillShows());
            Documents.every = 300; // Its timer, sooner than the next step
        },
        () => {
            const card = harnessRoot.card.contentItem;
            harnessRoot.log("pill on its timer", harnessRoot.pillShows());
            Documents.every = 3600000;

            // Each problem with documents still held from before
            Documents.state = "not_configured";
            harnessRoot.log("not set up", harnessRoot.problem());
            Documents.state = "rejected";
            harnessRoot.log("rejected", harnessRoot.problem());
            Documents.state = "unreachable";
            harnessRoot.log("unreachable", harnessRoot.problem());
            ForkConfig.options.library.paperlessUrl = "";
            Documents.state = "not_configured";
            harnessRoot.log("no address", harnessRoot.problem());

            Documents.state = "ok";
            Documents.waiting = [];
            Documents.waitingCount = 0;
            harnessRoot.log("nothing to review", [harnessRoot.visibleText(card), harnessRoot.findAll(card, "waitingRow").filter(row => row.visible).length]);
            harnessRoot.log("pill idle", harnessRoot.pillShows());
            ForkConfig.options.library.documents = false;
            harnessRoot.log("module off", [pill.visible, LeftSidebar.tabs.includes("documents")]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 1500 // Past library.py's stand-in answering
        running: Config.ready && ForkConfig.ready
        onFired: harnessRoot.steps[harnessRoot.at++]()
    }
}
'''


class DocumentsCardTest(ShellHarnessTest):
    CONFIG = {'library': {'documents': False, 'music': False, 'paperlessUrl': BASE}}  # Music off: no other python3; the harness turns Documents on
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Documents.qml', 'Immich.qml', 'Jellyfin.qml',
                                                      'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml',
                                                      'ShellPicker.qml')

    def run_once(self):
        self.stub_bar_popups(up=False)  # Shut until the harness opens it
        frame = self.config / 'modules/ii/bar/PopupFrame.qml'  # Closed, it fades out, and goes once its fade ends
        stub = frame.read_text()
        self.assertIn('function forceClose(now) {}', stub)
        frame.write_text(stub.replace('function forceClose(now) {}', CLOSES))
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        log = self.home / 'calls.log'
        log.touch()
        (bin_dir / 'python3').write_text(STAND_IN.replace('LOG', str(log)).replace('ANSWER', json.dumps(ANSWER)).replace('FOUND', json.dumps(FOUND)))
        (bin_dir / 'xdg-open').write_text(XDG_OPEN.replace('LOG', str(log)))
        for name in ('python3', 'xdg-open'):
            (bin_dir / name).chmod(0o755)
        with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.calls = log.read_text().splitlines()
        self.script = self.config / 'scripts/homeserver/library.py'

    def asked(self, command):
        return [call.split(' ', 3)[3] for call in self.calls if call.startswith(f'python3 {self.script} {command} ')]

    def test_with_the_module_off_nothing_is_asked_and_the_pill_hides(self):
        self.assertEqual(self.values['built and shut'], ['documents', False, '', False])
        self.assertEqual(self.values['pill before'], [0, ''], 'nothing known yet')
        self.assertEqual(self.values['module off'], [False, False])

    def test_the_module_on_brings_the_count_at_once_with_no_card_opened(self):
        self.assertEqual(self.values['pill on start'], [False, True, [1, '5']])
        self.assertEqual(self.calls[0], f'python3 {self.script} documents {BASE}')

    def test_the_count_comes_again_on_the_services_timer(self):
        self.assertEqual(self.values['pill many'], [1, '99+'], 'capped, as Watching is')
        self.assertEqual(self.values['pill on its timer'], [1, '5'], "Paperless's count again, with no card or tab opened")

    def test_the_card_says_it_is_loading_until_paperless_answers(self):
        self.assertIn('Loading…', self.values['loading'])

    def test_opening_the_card_again_while_the_answer_is_fresh_asks_nothing(self):
        self.assertTrue(self.values['fresh again'])

    def test_the_pill_is_filled_with_the_count_while_documents_wait_and_outlined_otherwise(self):
        self.assertEqual(self.values['pill waiting'], [1, '5'], 'all that wait, not only those the card lists')
        self.assertEqual(self.values['pill idle'], [0, ''])

    def test_the_card_shows_the_first_three_to_review_and_the_latest_first_pages(self):
        state, text = self.values['opened']
        self.assertEqual(state, 'ok')
        for heading in ('Documents', 'To review', 'Latest', '5', 'See all'):
            self.assertIn(heading, text)
        self.assertEqual(self.values['waiting rows'], [
            ['Document 18', 'Northwind Energy · Invoice · 18/12/2026'],
            ['Document 17', 'Invoice · 17/12/2026'],
            ['Document 16', 'Northwind Energy · Invoice · 16/12/2026']])
        self.assertEqual(self.values['latest'], [['Document 18', 'Invoice · 18/12/2026'], ['Document 12', '12/12/2026'],
                                                 ['Document 11', 'Invoice · 11/12/2026']])
        self.assertEqual(self.values['row buttons'], [1, 1, 1])
        self.assertEqual([text.count(label) for label in ('Reviewed', 'Open', 'Open in Paperless')], [3, 0, 0],
                         'a click opens it, and Paperless is in its menu')

    def test_a_click_on_a_row_asks_for_its_pdf_one_at_a_time_and_open_in_paperless_opens_its_page(self):
        self.assertEqual(self.asked('document-open'), [f'{BASE} 18'] * 2, 'by a click, and later from the menu')
        self.assertEqual(self.values['downloading'], [[True, False, False], False], "one download at a time: the latest's shelf too")
        self.assertEqual(self.values['result menu'], [['Open', 'Open in Paperless'], ['Open in Paperless']], 'and the menu of a result')
        self.assertIn(f'xdg-open {BASE}/documents/17/details', self.calls)
        self.assertNotIn(f'xdg-open {BASE}/documents/18/details', self.calls, 'Open is the PDF, not Paperless')

    def test_a_rows_menu_opens_the_document_or_its_page_and_marks_it_reviewed(self):
        self.assertEqual(self.values['row menu'], [['Open', 'Open in Paperless', 'Reviewed'], [False, True, False]])
        self.assertEqual(self.values['row menu downloading'], ['Open in Paperless', 'Reviewed'])
        self.assertEqual(self.values['reviewed from the menu'], [['Document 17', 'Document 15'], 3])

    def test_reviewed_takes_the_row_out_at_once_and_tells_paperless(self):
        rows, count, pill = self.values['reviewed']
        self.assertEqual(rows, ['Document 18', 'Document 17', 'Document 15'], 'the next waiting takes its place')
        self.assertEqual((count, pill), (4, [1, '4']))
        self.assertEqual(self.asked('document-reviewed'), [f'{BASE} 16', f'{BASE} 18'])

    def test_a_search_shows_the_matching_text_and_hands_its_words_to_the_sidebar(self):
        text, found = self.values['search']
        self.assertEqual(found, [['Document 18', 'importe total de la luz 62,40 €'],
                                 ['Document 12', 'Northwind Energy · Invoice · 12/12/2026']], 'with no text that matched, its facts')
        self.assertIn('7', text, "all that match, Paperless's count")
        self.assertIn('See all in the sidebar', text)
        self.assertNotIn('To review', text, 'the results in place of the lists')
        self.assertEqual(self.values['search to the sidebar'], [True, 'documents', 'luz'])
        self.assertEqual(self.asked('document-search'), [f'{BASE} luz'], "the tab's words are the card's: asked once")

    def test_the_search_handed_to_the_sidebar_stays_the_tabs_once_the_card_is_gone(self):
        self.assertEqual(self.values["the tab's search"], [False, False, [['Document 18', 'importe total de la luz 62,40 €']]],
                         'its results, not Searching…')

    def test_see_all_and_the_pill_open_the_documents_tab(self):
        self.assertEqual(self.values['see all'], [True, 'documents'])
        self.assertEqual(self.values['pill click'], [True, 'documents'])
        self.assertFalse(self.values['pill click again'])

    def test_with_nothing_waiting_the_card_says_so(self):
        text, rows = self.values['nothing to review']
        self.assertIn('Nothing to review', text)
        self.assertEqual(rows, 0)
        self.assertIn('Latest', text, 'the latest still show')

    def test_each_problem_shows_in_place_of_the_documents_held_with_what_to_run(self):
        self.assertEqual(self.values['not set up'], [True, "Paperless isn't set up", 'bin/dots config set documents.token -', False, 0])
        self.assertEqual(self.values['no address'], [True, "Paperless isn't set up", 'bin/dots config set documents.url <address>', False, 0])
        self.assertEqual(self.values['rejected'], [True, 'Paperless refused its token', 'bin/dots config set documents.token - --replace', False, 0])
        self.assertEqual(self.values['unreachable'], [True, "Can't reach Paperless", '', False, 0])


if __name__ == '__main__':
    unittest.main()
