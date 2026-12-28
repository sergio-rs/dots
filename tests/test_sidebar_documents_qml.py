#!/usr/bin/env python3
"""The left sidebar's Docs tab (sidebarLeft/documents) in isolated, offscreen Quickshell, with Paperless's answers from a
stand-in for library.py: the tab follows the Documents module's switch and sits after Photos; built while the sidebar
is shut it asks nothing; shown, it holds placeholder rows until the answers come, then To review and All documents
newest added first, the next page asked for while the list is short of the view; the From chip, first, and a type chip
filter the list; a row opens its document's page and Open asks for its PDF; Reviewed, on a waiting row or on the page
of any document waiting, takes the document out at once and tells Paperless, and puts it back if Paperless refuses; a
search shows each result with the text that matched, the card's words come into it, and clearing it brings the lists
back; a file picked with Add a file… (or in the desktop's own dialog, in a folder the shell's picker can't list) shows
its steps in Adding, the one added opening its page, and those that ended go as the tab hides; a document's page, with
its text and its details in their sections (its pages are test_document_reader_qml.py's), loads in the demo; and each state says what it should: nothing to review, not set up with the command to run, a refused
token, and Paperless out of reach over what shows. library.py's own tests cover what it asks Paperless. Dropping a
file on the tab isn't tested: the harness can't make a file manager's drag.

Run with: python3 tests/run.py sidebar_documents
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

BASE = 'https://docs.invalid'
POLICY, INVOICE = 5, 2
NORTHWIND, CONTOSO = 4, 9


def document(id, title, correspondent, kind):
    return {'id': id, 'title': title, 'correspondent': correspondent, 'type': kind, 'created': f'2026-11-{id:02d}',
            'added': f'2026-12-{id:02d}T10:00:00+01:00', 'cover': '', 'url': f'{BASE}/documents/{id}/details'}


DOCUMENTS = {15: document(15, 'Factura de fibra', 'Fabrikam Telecom', 'Factura'),
             12: document(12, 'Factura de la luz', 'Northwind Energy', 'Factura'),
             9: document(9, 'Póliza del hogar', 'Contoso Insurance', 'Póliza'),
             7: document(7, 'Nómina de noviembre', 'Adventure Works', ''),
             3: document(3, 'Recibo del agua', 'Northwind Energy', 'Factura')}
FILTERS = {'types': [{'id': INVOICE, 'name': 'Factura', 'count': 3}, {'id': POLICY, 'name': 'Póliza', 'count': 1}],
           'correspondents': [{'id': CONTOSO, 'name': 'Contoso Insurance', 'count': 1}, {'id': NORTHWIND, 'name': 'Northwind Energy', 'count': 2}]}


def listed(ids, count, more):
    return {'state': 'ok', 'error': '', 'documents': [DOCUMENTS[id] for id in ids], 'count': count, 'more': more, **FILTERS}


ANSWERS = {
    'documents': {'state': 'ok', 'error': '', 'inboxTags': [3], 'waiting': [DOCUMENTS[12], DOCUMENTS[9]], 'waitingCount': 2,
                  'latest': [DOCUMENTS[15], DOCUMENTS[12], DOCUMENTS[9]], 'count': 5},
    'list-1--': listed([15, 12, 9], 5, True),
    'list-2--': listed([7, 3], 5, False),
    f'list-1-{POLICY}-': listed([9], 1, False),
    f'list-1-{POLICY}-{CONTOSO}': listed([9], 1, False),
    'page-12': {'state': 'ok', 'error': '', 'document': dict(
        DOCUMENTS[12], pages=2, tags=['Inbox', 'Hogar'], inbox=True, fileName='scan-luz.pdf',
        text='Northwind Energy\nFactura n.º EN-118420\nImporte total 62,40 €')},
    'open-12': {'state': 'ok', 'error': '', 'path': '/cache/12-luz.pdf'},
    'page-7': {'state': 'ok', 'error': '', 'document': dict(DOCUMENTS[7], pages=1, tags=['Inbox'], inbox=True, fileName='scan.pdf', text='')},
    'search-luz': {'state': 'ok', 'error': '', 'query': 'luz', 'count': 2, 'documents': [
        dict(DOCUMENTS[12], highlights='Importe total de la luz 62,40 €'), dict(DOCUMENTS[3], highlights='')]},
    'search-póliza': {'state': 'ok', 'error': '', 'query': 'póliza', 'count': 1, 'documents': [
        dict(DOCUMENTS[9], highlights='la póliza del hogar cubre')]},
}
REFUSAL = 'Not consuming photo.JPG: It is a duplicate of Factura de la luz (#12).'
# Stands in for python3: writes down how library.py was called (each argument, then |), and answers from its files:
# the inbox and the list after a moment, as Paperless takes one; a command it has no answer for prints nothing
STAND_IN = '''#!/bin/sh
printf '%s\\n' "$(printf '%s|' "$@")" >> "LOG" # In one write: a document's page and its reader start together
case "$2" in
    documents) sleep 1; cat "ANSWERS/documents" ;;
    document-list) sleep 0.5; cat "ANSWERS/list-$4-$5-$6" ;;
    document-page) cat "ANSWERS/page-$4" ;;
    document-open) cat "ANSWERS/open-$4" ;;
    document-save) sleep 0.5; cat "ANSWERS/open-$4" ;;
    document-search) cat "ANSWERS/search-$4" ;;
    document-reviewed)
        case "$4" in
            7) echo '{"state": "unreachable", "error": "no answer from docs.invalid"}' ;;
            *) echo '{"state": "ok", "error": ""}' ;;
        esac ;;
    document-add)
        case "$4" in */tag\ \#1/*) exit 1 ;; esac # Over at once, asking for no refresh
        echo '{"step": "uploading"}'; sleep 0.2; echo '{"step": "reading"}'; sleep 2.5
        case "$4" in
            */scan.pdf) echo '{"state": "ok", "error": "", "step": "added", "id": 7}' ;;
            */photo.JPG) echo '{"state": "ok", "error": "", "step": "refused", "reason": "REFUSAL"}' ;;
            *) exit 1 ;;
        esac ;;
    *) exit 1 ;;
esac
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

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
    function visibleText(item) {
        if (!item.visible)
            return [];
        const text = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            text.push(...harnessRoot.visibleText(child));
        return text;
    }
    // All documents' rows, which are the list's own, under what its header holds
    function listed() {
        const list = harnessRoot.find(content, "documentsFlick");
        list.forceLayout();
        return list.contentItem.children.filter(item => item !== list.headerItem && item !== list.footerItem && item.item)
            .sort((a, b) => a.y - b.y).map(item => item.item);
    }
    // The titles of a section's document rows that show, in order
    function rows(name) {
        if (name === "allDocuments")
            return harnessRoot.listed().map(row => row.label);
        const found = [];
        const walk = item => {
            if (!item.visible)
                return;
            if (item.objectName.startsWith("document-"))
                return found.push(item.label);
            item.children.forEach(walk);
        };
        walk(harnessRoot.find(content, name));
        return found;
    }
    // A section's document rows that show, each [title, the line under it]
    function lines(name) {
        const found = [];
        const walk = item => {
            if (!item.visible)
                return;
            if (item.objectName.startsWith("document-"))
                return found.push([item.label, item.subtitle]);
            item.children.forEach(walk);
        };
        walk(harnessRoot.find(content, name));
        return found;
    }
    // Adding's rows: [file, what it says, whether it waits, whether a tap opens it]
    function adding() {
        const found = [];
        const walk = item => {
            if (!item.visible)
                return;
            if (item.objectName.startsWith("adding-"))
                return found.push([item.label, item.subtitle, item.busy, item.tappable]);
            item.children.forEach(walk);
        };
        walk(harnessRoot.find(content, "adding"));
        return found;
    }
    // The open document's page: whether it offers Reviewed and says it waits in To review, and how many wait
    function pageWaits() {
        const page = harnessRoot.find(content, "documentPage");
        return [harnessRoot.find(page, "documentReviewed").visible,
            harnessRoot.visibleText(harnessRoot.find(page, "itemPageView")).includes("Waiting in To review"), Documents.waitingCount];
    }
    // What the open document's page says, by section
    function sections() {
        const page = harnessRoot.find(content, "documentPage");
        const said = {};
        for (const section of ["Details", "Text", "Pages"]) {
            harnessRoot.find(page, "section" + section).clicked();
            harnessRoot.find(page, "documentList").forceLayout();
            said[section] = harnessRoot.visibleText(harnessRoot.find(page, "itemPageView"));
        }
        return said;
    }
    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    FloatingWindow { // A document's page is a list, which makes only what shows
        implicitWidth: 460
        implicitHeight: 900
        HomeSidebarContent {
            id: content
            scopeRoot: harnessRoot
        }
    }

    StepTimer { // Until the Docs page is made in the background, for 5 s at most
        interval: 100
        running: Config.ready && ForkConfig.ready
        property int waited: 0
        onFired: {
            const page = harnessRoot.find(content, "page-documents");
            if (page.item === null && ++waited <= 50)
                return;
            stop();
            harnessRoot.log("tabs", content.tabButtonList.map(tab => [tab.key, tab.name]));
            harnessRoot.log("built while shut", [page.item !== null, Documents.state, Documents.all.status]);
            LeftSidebar.open("documents");
            early.start();
            step.start();
        }
    }
    Timer {
        id: early
        interval: 300 // Before the stand-in answers
        onTriggered: {
            const review = harnessRoot.find(content, "toReview");
            harnessRoot.log("loading", [LeftSidebar.tab, review.visible, harnessRoot.visibleText(review),
                                        harnessRoot.visibleText(harnessRoot.find(content, "allDocuments"))]);
        }
    }
    property int at: 0
    property var steps: [
        () => { // The answers in, and the next page asked for while the list is short of the view
            harnessRoot.log("shown", [harnessRoot.rows("toReview"), harnessRoot.find(content, "toReview").note,
                                      harnessRoot.rows("allDocuments"), harnessRoot.find(content, "allDocuments").note]);
            harnessRoot.log("a row", [harnessRoot.find(content, "document-12").label, harnessRoot.find(content, "document-12").subtitle]);
            harnessRoot.log("chips", harnessRoot.visibleText(harnessRoot.find(content, "documentChips")));
            harnessRoot.find(content, "type-" + POLICY).clicked();
        },
        () => {
            harnessRoot.log("a type", [harnessRoot.rows("allDocuments"), harnessRoot.find(content, "allDocuments").note]);
            harnessRoot.find(content, "typeFrom").clicked();
            const menu = harnessRoot.find(harnessRoot.find(content, "documentsTab"), "itemMenu");
            harnessRoot.log("from menu", [menu.shown, menu.entries.map(entry => [entry.text, entry.note ?? ""])]);
            menu.entries[1].action();
            menu.close();
        },
        () => {
            harnessRoot.log("from", [harnessRoot.rows("allDocuments"), harnessRoot.find(content, "typeFrom").label]);
            harnessRoot.find(content, "document-12").tapped();
        },
        () => {
            const page = harnessRoot.find(content, "documentPage");
            harnessRoot.log("page", [page.visible, page.title, harnessRoot.sections()]);
            harnessRoot.find(page, "documentSave").clicked();
            harnessRoot.log("saving", [harnessRoot.find(page, "documentSave").enabled, harnessRoot.find(page, "documentOpen").enabled]);
        },
        () => {
            const page = harnessRoot.find(content, "documentPage");
            harnessRoot.find(page, "documentOpen").clicked();
            const view = harnessRoot.find(page, "itemPageView");
            const before = [harnessRoot.find(page, "documentReviewed").visible, harnessRoot.visibleText(view).includes("Waiting in To review")];
            harnessRoot.find(page, "documentReviewed").clicked();
            harnessRoot.log("page reviewed", [before, [harnessRoot.find(page, "documentReviewed").visible,
                harnessRoot.visibleText(view).includes("Waiting in To review")], Documents.waiting.map(doc => doc.title)]);
        },
        () => {
            harnessRoot.find(content, "documentPage").back();
            harnessRoot.log("back", [harnessRoot.find(content, "toReview").visible, Documents.pageId]);
            // Its refresh after Reviewed brought both back, as the stand-in's Paperless still has them waiting
            const row = harnessRoot.find(harnessRoot.find(content, "toReview"), "document-9");
            harnessRoot.log("row actions", harnessRoot.visibleText(row));
            harnessRoot.find(row, "reviewed").clicked();
            harnessRoot.log("row reviewed", [harnessRoot.rows("toReview"), harnessRoot.find(content, "toReview").note]);
            harnessRoot.find(content, "documentsSearch").text = "luz";
        },
        () => {
            harnessRoot.log("search", [harnessRoot.lines("found"), harnessRoot.find(content, "found").note,
                harnessRoot.find(content, "toReview").visible, harnessRoot.find(content, "allDocuments").visible]);
            harnessRoot.find(content, "documentsSearch").text = "";
            harnessRoot.log("search cleared", [harnessRoot.find(content, "found").visible, harnessRoot.find(content, "toReview").visible,
                harnessRoot.find(content, "allDocuments").visible, Documents.query]);
            Library.query = "póliza"; // As the card's See all in the sidebar leaves it
        },
        () => {
            harnessRoot.log("card's words", [harnessRoot.find(content, "documentsSearch").text, harnessRoot.lines("found"), Library.query]);
            harnessRoot.find(content, "documentsSearch").text = "";
            harnessRoot.find(content, "addFile").clicked();
            harnessRoot.log("picker", [ShellPicker.inFiles, ShellPicker.multiple, ShellPicker.extensions]);
            ShellPicker.answer(["/home/user/Downloads/scan.pdf", "/home/user/Downloads/notes.docx", "/home/user/Downloads/photo.JPG",
                "/home/user/Downloads/broken.pdf"]);
            harnessRoot.log("uploading", harnessRoot.adding());
        },
        () => harnessRoot.log("reading", harnessRoot.adding()),
        () => {
            harnessRoot.log("ended", harnessRoot.adding());
            harnessRoot.find(content, "adding-1").tapped();
        },
        () => { // Waiting, past the first few To review lists
            const page = harnessRoot.find(content, "documentPage");
            harnessRoot.log("added's page", [page.visible, page.title]);
            const before = harnessRoot.pageWaits();
            harnessRoot.find(page, "documentReviewed").clicked();
            harnessRoot.log("reviewed past the list", [Documents.waiting.map(doc => doc.id), before, harnessRoot.pageWaits()]);
        },
        () => { // Paperless refused it
            harnessRoot.log("reviewed refused", harnessRoot.pageWaits());
            harnessRoot.find(content, "documentPage").back();
            Documents.adding = Documents.adding.concat([{key: 99, name: "slow.pdf", step: "reading", reason: "", id: 0}]);
            harnessRoot.log("adding before", harnessRoot.adding().map(row => row[0]));
            GlobalStates.sidebarLeftOpen = false; // The files that ended were seen, and go once it has slid away
            harnessRoot.log("adding as it closes", harnessRoot.adding().length);
        },
        () => {
            LeftSidebar.open("documents");
            harnessRoot.log("adding seen", harnessRoot.adding());
            harnessRoot.find(content, "addFile").clicked();
            ShellPicker.answer({fallback: "/home/user/tag #1"}); // A folder the shell's picker can't list
            Documents.waiting = [];
        },
        () => {
            harnessRoot.log("nothing to review", harnessRoot.visibleText(harnessRoot.find(content, "toReview")));
            const callout = harnessRoot.find(content, "documentsState");
            const said = {};
            for (const state of ["not_configured", "rejected", "unreachable"]) {
                Documents.state = state;
                Documents.error = state === "unreachable" ? "no answer from docs.invalid" : "";
                said[state] = [callout.visible, callout.text, harnessRoot.rows("allDocuments").length];
            }
            harnessRoot.log("states", said);
            Documents.state = "ok";
            Fixture.active = true; // The demo's: nothing asked, its own page
            harnessRoot.listed().find(row => row.objectName === "document-9").tapped();
        },
        () => {
            harnessRoot.log("demo page", [Documents.page.status, harnessRoot.sections()]);
            GlobalStates.sidebarLeftOpen = false;
            harnessRoot.log("page as it closes", harnessRoot.find(content, "documentPage").visible);
        },
        () => {
            harnessRoot.log("page once closed", harnessRoot.find(content, "documentPage").visible);
            ForkConfig.options.library.documents = false;
        },
        () => {
            harnessRoot.log("module off", content.tabButtonList.map(tab => tab.key));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        id: step
        interval: 1800 // Past the stand-in answering
        onFired: harnessRoot.steps[harnessRoot.at++]()
    }
}
'''


class SidebarDocumentsTest(ShellHarnessTest):
    CONFIG = {'library': {'documents': True, 'paperlessUrl': BASE, 'photos': True, 'immichUrl': 'https://photos.invalid', 'music': False}}
    SHELL = HARNESS.replace('POLICY', str(POLICY))
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Immich.qml', 'Documents.qml', 'Jellyfin.qml',
                                                      'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml', 'ShellPicker.qml')

    def run_once(self):
        answers = self.home / 'answers'
        answers.mkdir()
        for name, answer in ANSWERS.items():
            (answers / name).write_text(json.dumps(answer))
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        log = self.home / 'calls.log'
        log.touch()
        stand_in = bin_dir / 'python3'
        stand_in.write_text(STAND_IN.replace('LOG', str(log)).replace('ANSWERS', str(answers)).replace('REFUSAL', REFUSAL))
        stand_in.chmod(0o755)
        dialog = bin_dir / 'kdialog'  # The desktop's file dialog: writes down how it was asked, and answers two files
        dialog.write_text(f'#!/bin/sh\nprintf "%s|" "$@" > {self.home / "dialog"}\nprintf "/home/user/tag #1/scan #2.pdf\\n/home/user/tag #1/notes.docx\\n"\n')
        dialog.chmod(0o755)
        notify = bin_dir / 'notify-send'  # A refusal's notification goes to a stand-in, never the desktop's
        notify.write_text(f'#!/bin/sh\necho "$@" >> {self.home / "notified"}\n')
        notify.chmod(0o755)
        with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.notified = (self.home / 'notified').read_text()
        dialog = self.home / 'dialog'
        self.dialog = dialog.read_text().split('|')[:-1] if dialog.exists() else None
        script = str(self.config / 'scripts/homeserver/library.py')
        # Each call to library.py's Paperless commands, without the script's path: [command, URL, the rest...]
        self.calls = [line.split('|')[1:-1] for line in log.read_text().splitlines()
                      if line.startswith(script + '|document')]

    def asked(self, command):
        return [call[2:] for call in self.calls if call[0] == command]

    def test_docs_is_a_tab_after_photos_that_the_module_switch_hides(self):
        self.assertEqual(self.values['tabs'], [['read', 'Read'], ['photos', 'Photos'], ['documents', 'Docs']])
        self.assertEqual(self.values['module off'], ['read', 'photos'])

    def test_nothing_is_asked_until_the_tab_shows(self):
        self.assertEqual(self.values['built while shut'], [True, '', 'idle'])
        self.assertEqual(self.calls[0][:2], ['documents', BASE])

    def test_placeholder_rows_until_the_answers_come(self):
        tab, visible, review, everything = self.values['loading']
        self.assertEqual((tab, visible), ('documents', True))
        self.assertEqual(review, ['To review', 'Loading…'])
        self.assertEqual(everything, ['All documents', 'Loading…'])

    def test_to_review_and_all_documents_newest_added_first_paging_in(self):
        review, review_note, everything, count = self.values['shown']
        self.assertEqual((review, review_note), (['Factura de la luz', 'Póliza del hogar'], '2'))
        self.assertEqual(everything, ['Factura de fibra', 'Factura de la luz', 'Póliza del hogar', 'Nómina de noviembre', 'Recibo del agua'])
        self.assertEqual(count, '5')
        self.assertEqual(self.asked('document-list')[:2], [['1', '', ''], ['2', '', '']], 'page 2 while the list was short of the view')
        self.assertEqual(self.values['a row'], ['Factura de la luz', 'Northwind Energy · Factura · 12/11/2026'])

    def test_a_type_chip_and_the_from_menu_filter_the_list(self):
        self.assertEqual(self.values['chips'], ['From', 'All', 'Factura', 'Póliza'], 'From first, so the narrow sidebar keeps it in view')
        self.assertEqual(self.values['a type'], [['Póliza del hogar'], '1'])
        shown, entries = self.values['from menu']
        self.assertTrue(shown)
        self.assertEqual(entries, [['Anyone', ''], ['Contoso Insurance', '1'], ['Northwind Energy', '2']])
        self.assertEqual(self.values['from'], [['Póliza del hogar'], 'Contoso Insurance'])
        self.assertEqual(self.asked('document-list')[2:], [['1', str(POLICY), ''], ['1', str(POLICY), str(CONTOSO)]])

    def test_a_row_opens_its_documents_page(self):
        visible, title, said = self.values['page']
        self.assertEqual((visible, title), (True, 'Factura de la luz'))
        self.assertEqual(self.asked('document-page')[0], ['12'])
        head = ('Factura de la luz', 'Northwind Energy · Factura · 12/11/2026 · 2 pages', 'Waiting in To review', 'Open')
        for section, own in {'Pages': (), 'Text': ('Northwind Energy\nFactura n.º EN-118420\nImporte total 62,40 €',),
                             'Details': ('Inbox, Hogar', 'Dated · added 12/12/2026', 'scan-luz.pdf', 'Original file')}.items():
            for shown in head + own:
                self.assertIn(shown, said[section], section)
        self.assertEqual(self.values['back'], [True, 0])

    def test_open_asks_for_the_pdf(self):
        self.assertEqual(self.asked('document-open'), [['12']])

    def test_save_asks_for_it_in_downloads_and_holds_the_buttons_meanwhile(self):
        [[id, folder]] = self.asked('document-save')
        self.assertEqual((id, folder.rsplit('/', 1)[-1]), ('12', 'Downloads'))
        self.assertEqual(self.values['saving'], [False, False], 'one download at a time')

    def test_reviewed_on_a_documents_page_takes_it_out_and_tells_paperless(self):
        before, after, review = self.values['page reviewed']
        self.assertEqual(before, [True, True])
        self.assertEqual(after, [False, False], 'no Reviewed and no longer waiting')
        self.assertEqual(review, ['Póliza del hogar'])
        self.assertIn(['12'], self.asked('document-reviewed'))

    def test_reviewed_under_a_waiting_row_takes_it_out_at_once_and_tells_paperless(self):
        self.assertEqual(self.values['row actions'], ['Póliza del hogar', 'Contoso Insurance · Póliza · 09/11/2026', 'Open', 'Reviewed'])
        self.assertEqual(self.values['row reviewed'], [['Factura de la luz'], '1'])
        self.assertEqual(self.asked('document-reviewed')[:2], [['12'], ['9']])

    def test_a_search_shows_each_result_with_the_text_that_matched_and_clearing_it_brings_the_lists_back(self):
        found, note, review, everything = self.values['search']
        self.assertEqual(found, [['Factura de la luz', 'Importe total de la luz 62,40 €'],
                                 ['Recibo del agua', 'Northwind Energy · Factura · 03/11/2026']], 'with no text that matched, its facts')
        self.assertEqual((note, review, everything), ('2', False, False))
        self.assertEqual(self.values['search cleared'], [False, True, True, ''])
        self.assertIn(['luz'], self.asked('document-search'))

    def test_the_cards_words_come_into_the_search(self):
        self.assertEqual(self.values["card's words"], ['póliza', [['Póliza del hogar', 'la póliza del hogar cubre']], ''])

    def test_add_a_file_picks_pdfs_and_images_and_adding_follows_each(self):
        shown, multiple, kinds = self.values['picker']
        self.assertEqual((shown, multiple), (True, True))
        self.assertEqual(sorted(kinds), ['gif', 'jpeg', 'jpg', 'pdf', 'png', 'tif', 'tiff', 'webp'])
        # Sent side by side, each by its own process, so which writes its call down first isn't the shell's to say: the order
        # they're shown in is
        self.assertCountEqual(self.asked('document-add')[:3], [['/home/user/Downloads/scan.pdf'], ['/home/user/Downloads/photo.JPG'],
                                                               ['/home/user/Downloads/broken.pdf']], 'not the .docx')
        self.assertEqual(self.values['uploading'], [[name, 'Uploading…', True, False] for name in ('scan.pdf', 'photo.JPG', 'broken.pdf')])
        self.assertEqual(self.values['reading'], [[name, 'Paperless is reading it…', True, False] for name in ('scan.pdf', 'photo.JPG', 'broken.pdf')])
        self.assertEqual(self.values['ended'], [['scan.pdf', 'Added · waiting in To review', False, True],
                                                ['photo.JPG', REFUSAL, False, False],
                                                ['broken.pdf', 'library.py gave no answer', False, False]])

    def test_reviewed_on_the_page_of_any_waiting_document_and_back_when_paperless_refuses(self):
        waiting, before, after = self.values['reviewed past the list']
        self.assertNotIn(7, waiting, 'past the first few the inbox answer lists')
        self.assertEqual(before, [True, True, 2])
        self.assertEqual(after, [False, False, 1], 'out of the inbox at once')
        self.assertIn(['7'], self.asked('document-reviewed'))
        self.assertEqual(self.values['reviewed refused'], [True, True, 2], 'back as it was')
        self.assertIn('no answer from docs.invalid', self.notified)

    def test_adding_lets_the_files_that_ended_go_as_the_tab_hides(self):
        self.assertEqual(self.values['adding before'], ['scan.pdf', 'photo.JPG', 'broken.pdf', 'slow.pdf'])
        self.assertEqual(self.values['adding as it closes'], 4, 'none leaves while the sidebar slides away')
        self.assertEqual(self.values['adding seen'], [['slow.pdf', 'Paperless is reading it…', True, False]], 'the one on its way stays')

    def test_a_document_stays_until_the_sidebar_has_slid_away(self):
        self.assertEqual((self.values['page as it closes'], self.values['page once closed']), (True, False), self.values)

    def test_a_folder_the_shells_picker_cant_list_opens_the_desktops_dialog_there(self):
        self.assertEqual(self.dialog, ['--title', 'Add to Paperless', '--getopenfilename', '/home/user/tag #1/',
                                       '*.pdf *.png *.jpg *.jpeg *.tiff *.tif *.gif *.webp', '--multiple', '--separate-output'])
        self.assertEqual(self.asked('document-add')[3:], [['/home/user/tag #1/scan #2.pdf']], 'what it picked, not the .docx')

    def test_the_file_added_opens_its_page(self):
        self.assertEqual(self.values["added's page"], [True, 'Nómina de noviembre'], 'its title once its page comes')
        self.assertEqual(self.asked('document-page')[1:], [['7']])

    def test_a_documents_page_loads_in_the_demo(self):
        status, said = self.values['demo page']
        self.assertEqual(status, 'ready')
        for shown in ('Póliza del hogar', 'Hogar', 'Tags', 'scan-9.pdf', 'Original file'):
            self.assertIn(shown, said['Details'])
        self.assertIn('Póliza del hogar', said['Pages'])
        self.assertNotIn(['9'], self.asked('document-page'), 'nothing asked')

    def test_nothing_to_review_says_so(self):
        self.assertEqual(self.values['nothing to review'], ['To review', 'Nothing to review'])

    def test_each_problem_says_what_to_do_and_leaves_what_shows(self):
        states = self.values['states']
        self.assertEqual(states['not_configured'], [True, "Paperless isn't set up: run bin/dots config set documents.token -", 1])
        self.assertTrue(states['rejected'][1].endswith('run bin/dots config set documents.token - --replace'))
        self.assertEqual(states['unreachable'], [True, "Can't reach Paperless: no answer from docs.invalid", 1])


if __name__ == '__main__':
    unittest.main()
