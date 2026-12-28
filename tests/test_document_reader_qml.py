#!/usr/bin/env python3
"""A document's pages in the left sidebar's Docs tab (sidebarLeft/documents/DocumentPage, services/DocumentReader), in
isolated, offscreen Quickshell, against a stand-in for paperless_reader.py that writes down what it is asked and draws a
small picture for each page wanted: the click shows page 1's place with the document's cover before any answer, and the
answer moves nothing; of 150 pages only the few near the view are made and wanted, the nearest the middle first, at the
width they show at; scrolled far or zoomed, the new ones are, and a zoom or the sidebar's other width keeps the place;
the keys and the wheel scroll, zoom and move across, and Tab goes from the head to the pages and their bar; Text and
Details show in the pages' place, and Copy takes the whole text; each problem says what it is, with Try again on a
failure; the process ends as the page or the sidebar closes, one that dies while it is read comes back, and an answer
for a document left meanwhile isn't shown for the next; and the demo draws its own pages, asking nothing.
paperless_reader.py's own tests cover what it asks Paperless and poppler. The look, a drag and how the scroll feels are
checked by eye.

Run with: python3 tests/run.py document_reader
"""
import json
import os
import sys
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

BASE = 'https://docs.invalid'
A4 = [595, 842]
LONG, LEFT, NEXT, PICTURE, BROKEN, DYING = 1, 2, 3, 4, 5, 6
STATES = {11: ('not_configured', ''), 12: ('rejected', ''), 13: ('unreachable', 'no answer from docs.invalid'),
          14: ('not_installed', 'poppler is not installed'), 15: ('unsupported', "it's locked with a password"), 16: ('ok', ''), 17: ('dies', '')}
GONE, LARGE = 18, 19  # One's picture is never there; the other's is as large as it was asked, too large for Qt to keep
TITLES = {LONG: 'Contrato de alquiler', LEFT: 'Extracto de la cuenta', NEXT: 'Factura de la luz', PICTURE: 'Recibo del agua',
          BROKEN: 'Póliza del hogar', DYING: 'Nómina de noviembre', **{id: f'Documento {id}' for id in (*STATES, GONE, LARGE)}}
TEXT = 'Proseware Rentals\n# 12 * 4 | total\nImporte 48,00 €'

# Stands in for python3: library.py's answers from files, and paperless_reader.py, which writes down each start, want and
# end. LONG, LEFT and NEXT answer once a file lets them, though their stdin has closed meanwhile, as one already on its way.
STAND_IN = '''#!PYTHON
import json, os, sys, time
from pathlib import Path
home, script, args = Path('HOME'), Path(sys.argv[1]).name, sys.argv[2:]
if script == 'library.py':
    answer = home / 'answers' / '-'.join([args[0], *args[2:3]])
    for _ in range(400):
        if answer.name != 'document-page-LONG' or (home / 'let-page').exists():
            break
        time.sleep(0.05)
    print(answer.read_text() if answer.exists() else '{"state": "unreachable", "error": "not in this test"}')
    sys.exit()
if script != 'paperless_reader.py':
    sys.exit(1)
id = int(args[2])
def note(**said):
    with (home / 'log').open('a') as log:
        log.write(json.dumps({'id': id, **said}) + '\\n')
def say(**answer):
    try:
        print(json.dumps(answer), flush=True)
    except OSError:
        pass
note(started=args)
nth = sum(1 for line in (home / 'log').read_text().splitlines() if json.loads(line)['id'] == id and 'started' in json.loads(line))
if id in (LONG, LEFT, NEXT):
    for _ in range(400):
        if (home / f'let-{id}').exists():
            break
        time.sleep(0.05)
states = STATES
state, error = states.get(id, ('ok', ''))
if state == 'dies':
    sys.exit(1)
if state == 'unreachable' and nth > 1:  # Try again reaches it
    state, error = 'ok', ''
pages = {LONG: [A4] * 150, LEFT: [A4] * 9, PICTURE: [[0, 0]], 16: [], GONE: [A4], LARGE: [A4]}.get(id, [A4] * 3)
say(state=state, error=error, **({'pages': pages} if state == 'ok' else {}))
if state == 'ok':
    for line in sys.stdin:
        asked = json.loads(line)
        note(want=asked['want'], width=asked['width'])
        for page in asked['want']:
            if id == BROKEN and page == 1:
                say(bad=page)
                continue
            if id == GONE:
                say(page=page, width=asked['width'], path=str(home / 'gone.ppm'))
                continue
            across, down = (40, 20) if id == PICTURE else (asked['width'], round(asked['width'] * 1.415)) if id == LARGE else (40, 57)
            path = home / f'{id}-{page}-{asked["width"]}.ppm'
            path.write_bytes(b'P6 %d %d 255\\n' % (across, down) + bytes([250]) * (across * down * 3))
            say(page=page, width=asked['width'], path=str(path))
        if id == DYING and nth == 1:
            sys.exit(1)
note(ended=True)
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.services
import qs.modules.ii.sidebarLeft
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    TestCase { id: test; when: false }
    FloatingWindow {
        implicitWidth: 750
        implicitHeight: 900
        Item {
            width: harness.wide
            height: 900
            HomeSidebarContent {
                id: content
                scopeRoot: harness
            }
        }
    }
    function find(item, name) {
        if (!item)
            return null;
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function here(name) { return harness.find(harness.find(content, "documentPage"), name); }
    function up(name) { return harness.here(name)?.visible === true; }
    function text(item) {
        if (!item?.visible)
            return [];
        const own = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        return own.concat(...item.children.map(harness.text));
    }
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function touch(name) { Quickshell.execDetached(["touch", "HOME/" + name]); }
    function list() { return harness.here("documentList"); } // Not a property: bound to the whole tree it would run at its every change
    function middle() { // What is in the middle of the view, by the pages' own places: the page, and how far down it
        const y = harness.list().contentY + harness.list().height / 2;
        const slot = harness.slots().find(slot => y >= slot.y && y < slot.y + slot.height);
        return slot ? [slot.modelData, (y - slot.y) / slot.height] : null;
    }
    // The pages made, by their number
    function slots() {
        return harness.list().contentItem.children.filter(item => item.objectName.startsWith("pageSlot"))
            .sort((a, b) => a.modelData - b.modelData);
    }
    function pages() { return harness.slots().map(slot => slot.modelData); }
    function drawn() { // Every page made has its picture, at the width it shows at
        const slots = harness.slots();
        return slots.length > 0 && slots.every(slot => slot.drawn && DocumentReader.pictures[slot.modelData]?.width === Math.round(slot.width * Screen.devicePixelRatio));
    }
    function at() { // Where the page's parts are in the view
        const y = item => item ? Math.round(item.mapToItem(content, 0, 0).y) : null;
        return [y(harness.here("documentHead")), y(harness.here("documentSections")), y(harness.slots()[0]), Math.round(harness.slots()[0]?.height)];
    }
    function open(id) { // Scrolled to first: the list makes only the rows near the view
        const list = harness.find(content, "documentsFlick");
        const row = Documents.all.value.findIndex(doc => doc.id === id);
        list.positionViewAtIndex(row, ListView.Contain);
        list.forceLayout();
        RowTurns.now(list.itemAtIndex(row));
        list.itemAtIndex(row).item.tapped();
    }
    function back() { harness.find(content, "documentPage").back(); }
    function pick(name) { harness.here(name).clicked(); }
    function key(code, modifiers) {
        harness.list().forceLayout();
        const from = [harness.list().contentY, harness.list().contentX, harness.list().zoom];
        test.keyClick(code, modifiers ?? Qt.NoModifier);
        harness.list().forceLayout();
        return [harness.list().contentY, harness.list().contentX, harness.list().zoom].map((now, i) => Math.round((now - from[i]) * 100) / 100);
    }
    function wheel(across, down, modifiers) {
        const from = [harness.list().contentX, harness.list().zoom];
        test.mouseWheel(harness.list(), 200, 400, across, down, Qt.NoButton, modifiers);
        return [harness.list().contentX - from[0], harness.list().zoom - from[1]];
    }
    function problem() {
        const callout = harness.here("documentProblem");
        return {text: callout.visible ? callout.text : "", red: callout.error, retry: harness.up("documentRetry"), made: harness.slots().length,
            open: harness.here("documentOpen").visible && harness.here("documentOpen").enabled, bar: harness.up("documentBar")};
    }
    function under() { // How far under the head the text or the details start
        const head = harness.list().headerItem;
        return harness.list().itemAtIndex(0).y - head.y - head.height;
    }
    function focused() { // By its own name, or that of what holds it
        let item = content.Window.activeFocusItem;
        while (item && !item.objectName)
            item = item.parent;
        return item?.objectName ?? "";
    }
    // One document whose pages can't be read: what it says, and that its text is still there
    function trouble(id) {
        return [
            [() => true, () => harness.open(id)],
            [() => DocumentReader.file.status !== "loading" && Documents.page.has, () => {
                const said = harness.problem();
                harness.pick("sectionText");
                said.text_shown = harness.here("documentText")?.text ?? "";
                said.problem_over_text = harness.here("documentProblem").visible;
                harness.say("state " + id, said);
                harness.back();
            }]];
    }
    property var log: []
    property int from: 0
    property int wide: 460

    // Each step: what must be so first, then what it does
    readonly property var steps: [
        [() => Config.ready && ForkConfig.ready, () => LeftSidebar.open("documents")],
        [() => Documents.all.has && harness.find(content, "document-1") !== null, () => {
            const start = Date.now();
            harness.open(1);
            harness.say("took", Date.now() - start);
            harness.say("at the click", {pages: harness.pages(), slot: harness.slots()[0]?.height / harness.slots()[0]?.width, status: DocumentReader.file.status,
                bar: harness.up("documentBar"), cover: String(harness.find(harness.slots()[0], "pageCover").source)});
        }],
        [() => harness.waited > 1, () => { // Laid out, as its first frame shows it
            harness.log = harness.at();
            harness.say("still waiting", [Documents.page.status, DocumentReader.file.status]);
            harness.touch("let-page");
        }],
        [() => Documents.page.has && harness.find(harness.slots()[0], "pageCover").status === Image.Ready, () => {
            harness.say("before the answer", [harness.log, harness.at(), harness.find(harness.slots()[0], "pageCover").visible, harness.pages().slice(0, 2)]);
            harness.log = harness.at();
            harness.touch("let-1");
        }],
        [() => DocumentReader.file.status === "ready" && harness.drawn(), () => {
            harness.say("answered", {at: [harness.log, harness.at()], count: harness.list().count, made: harness.pages(), bar: harness.up("documentBar"),
                place: harness.here("documentPlace").text, width: Math.round(harness.list().width * Screen.devicePixelRatio), sections: harness.text(harness.here("documentSections")),
                cover: harness.find(harness.slots()[0], "pageCover").visible});
            const picture = harness.find(harness.slots()[0], "pagePicture");
            harness.say("decoded", [picture.implicitWidth, picture.implicitHeight, picture.sourceSize.width]);
            const flow = harness.here("documentHead");
            harness.say("actions fit", ["documentOpen", "documentReviewed", "documentEdit", "documentSave", "documentInPaperless"].map(name => harness.here(name))
                .every(button => button.visible && button.mapToItem(flow, button.width, 0).x <= flow.width));
            harness.list().positionViewAtIndex(100, ListView.Center);
        }],
        [() => harness.drawn() && harness.pages().includes(100), () => {
            harness.say("scrolled far", {made: harness.pages(), place: harness.here("documentPlace").text, kept: Object.keys(DocumentReader.pictures).map(Number)});
            const middle = harness.middle();
            harness.log = [harness.key(Qt.Key_Plus), harness.key(Qt.Key_Plus, Qt.ControlModifier), middle, harness.middle()];
        }],
        [() => harness.drawn() && harness.list().zoom === 1.5, () => {
            const across = [harness.key(Qt.Key_Right)[1] > 0, harness.key(Qt.Key_Left)[1] < 0, harness.wheel(0, -120, Qt.ShiftModifier)[0] > 0, harness.wheel(0, 120, Qt.ShiftModifier)[0] < 0];
            harness.say("zoomed", {keys: harness.log, made: harness.pages(), slot: Math.round(harness.slots()[0].width), list: harness.list().width, across: across,
                wheel: [harness.wheel(0, 120, Qt.ControlModifier)[1], harness.wheel(0, -120, Qt.ControlModifier)[1]], place: harness.here("documentPlace").text});
            const out = [harness.key(Qt.Key_Minus)[2], harness.key(Qt.Key_0)[2], harness.key(Qt.Key_Minus)[2], harness.list().contentX, harness.here("documentPlace").text];
            harness.pick("documentZoomIn");
            const button = harness.list().zoom;
            harness.pick("documentZoomOut");
            harness.say("zoomed out", [...out, button, harness.list().zoom, harness.here("documentZoomOut").enabled]);
        }],
        [() => true, () => {
            const moved = {};
            for (const [name, code, modifiers] of [["home", Qt.Key_Home], ["down", Qt.Key_Down], ["up", Qt.Key_Up], ["page down", Qt.Key_PageDown], ["page up", Qt.Key_PageUp],
                    ["space", Qt.Key_Space], ["shift space", Qt.Key_Space, Qt.ShiftModifier], ["right", Qt.Key_Right], ["end", Qt.Key_End]])
                moved[name] = harness.key(code, modifiers)[name === "right" ? 1 : 0];
            harness.say("keys", [moved, harness.list().height, harness.here("documentPlace").text, harness.pages().includes(149)]);
            harness.key(Qt.Key_Home);
            harness.from = harness.list().contentY;
            test.mouseWheel(harness.list(), 200, 300, 0, -120, Qt.NoButton, Qt.NoModifier);
        }],
        [() => harness.waited > 3, () => {
            harness.say("wheel", [harness.list().contentY - harness.from, harness.from === harness.list().originY]);
            test.mouseWheel(harness.list(), 200, 300, 0, 120, Qt.NoButton, Qt.NoModifier);
        }],
        [() => harness.waited > 3, () => {
            harness.say("wheel back to the head", [harness.list().contentY, harness.list().originY]);
            harness.pick("sectionText");
            harness.list().forceLayout();
            harness.say("text", {under: harness.under(), made: harness.slots().length, bar: harness.up("documentBar"), text: harness.here("documentText").text, format: harness.here("documentText").textFormat === TextEdit.PlainText,
                cut: harness.up("documentTextCut"), head: harness.up("documentHead")});
            harness.pick("documentCopy");
            harness.say("copied", [Quickshell.clipboardText, harness.here("documentCopy").label]);
            harness.pick("sectionDetails");
            harness.say("details", [harness.text(harness.here("documentDetails")), harness.here("documentText") === null]);
            harness.pick("sectionPages");
            harness.list().forceLayout();
            harness.say("pages again", [harness.slots().length > 0, harness.here("documentDetails") === null]);
        }],
        // The pointer reaches what is under the pages' own stop for Tab
        [() => harness.waited > 1, () => test.mouseClick(harness.here("documentZoomIn"))],
        [() => harness.waited > 1, () => {
            harness.log = [harness.list().zoom];
            test.mouseClick(harness.here("sectionText"));
        }],
        [() => harness.waited > 1 && harness.here("documentText") !== null, () => {
            const text = harness.here("documentText");
            test.mousePress(text, 2, 6);
            test.mouseMove(text, 60, 6, -1, Qt.LeftButton);
            test.mouseMove(text, 90, 6, -1, Qt.LeftButton);
            test.mouseRelease(text, 90, 6);
            harness.say("the pointer", [...harness.log, text.selectedText.length > 0 && text.text.startsWith(text.selectedText)]);
            test.mouseClick(harness.here("sectionPages"));
        }],
        [() => harness.waited > 1 && harness.slots().length > 0, () => {
            harness.list().positionViewAtIndex(100, ListView.Center);
            harness.here("documentReader").forceActiveFocus(Qt.TabFocusReason);
            const stops = [];
            for (const [key, times] of [[Qt.Key_Tab, 2], [Qt.Key_Backtab, 10]])
                for (let i = 0; i < times; i++) {
                    test.keyClick(key, key === Qt.Key_Backtab ? Qt.ShiftModifier : Qt.NoModifier);
                    stops.push(harness.focused());
                }
            harness.say("tab", [stops, harness.list().contentY === harness.list().startY]);
            harness.wide = 750; // Ctrl+O's
        }],
        [() => harness.waited > 1 && harness.list().width > 600 && harness.drawn(), () => {
            harness.say("wider on the head", harness.list().contentY - harness.list().originY);
            harness.key(Qt.Key_Plus);
            harness.say("zoomed on the head", harness.list().contentY > harness.list().originY);
            harness.list().positionViewAtIndex(100, ListView.Center);
        }],
        [() => harness.waited > 1 && harness.drawn(), () => {
            harness.log = harness.middle();
            harness.wide = 460;
        }],
        [() => harness.waited > 1 && harness.list().width < 600 && harness.drawn(), () => {
            harness.say("narrower", [harness.log, harness.middle()]);
            harness.pick("sectionText");
            harness.list().forceLayout();
            harness.say("text from far down", harness.under());
            harness.back();
            harness.say("back", DocumentReader.documentId);
        }],
        [() => harness.waited > 3, () => {
            content.pageTrail.forward();
            harness.say("forward", [DocumentReader.documentId, harness.find(content, "documentPage").title]);
        }],
        [() => DocumentReader.file.status === "ready" && harness.drawn(), () => {
            harness.say("open again", harness.list().count);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => DocumentReader.documentId === 0, () => LeftSidebar.open("documents")],
        // An answer for the last document while the next one waits for its own
        [() => harness.waited > 1, () => harness.open(2)],
        [() => harness.waited > 1, () => { harness.back(); harness.open(3); harness.touch("let-2"); }],
        [() => harness.waited > 4, () => {
            harness.say("another's answer came", [DocumentReader.documentId, DocumentReader.file.status, harness.list().count]);
            harness.pick("sectionText");
            harness.say("no text", [harness.text(harness.here("documentTextSection")), harness.here("documentText") === null]);
            harness.pick("sectionPages");
            harness.touch("let-3");
        }],
        [() => DocumentReader.file.status === "ready", () => {
            harness.say("its own came", harness.list().count);
            harness.back();
        }],
        [() => true, () => harness.open(4)],
        [() => DocumentReader.file.status === "ready" && harness.slots()[0].drawn, () => {
            harness.say("a picture's shape", harness.slots()[0].height / harness.slots()[0].width);
            harness.back();
        }],
        // A picture another run let go while the text showed, and one that is never there
        [() => true, () => harness.open(LARGE)],
        [() => DocumentReader.file.status === "ready" && harness.drawn(), () => {
            for (let i = 0; i < 4; i++)
                harness.key(Qt.Key_Plus);
        }],
        [() => harness.list().zoom === 3 && harness.drawn(), () => {
            harness.pick("sectionText");
            Quickshell.execDetached(["sh", "-c", "rm HOME/LARGE-0-*.ppm"]);
        }],
        [() => harness.waited > 9, () => harness.pick("sectionPages")],
        [() => harness.waited > 1 && (harness.drawn() || DocumentReader.bad[0] === true), () => {
            harness.say("let go meanwhile", [harness.drawn(), DocumentReader.bad]);
            harness.back();
        }],
        [() => true, () => harness.open(GONE)],
        [() => DocumentReader.bad[0] === true, () => {}],
        [() => harness.waited > 9, () => {
            harness.say("never there", harness.text(harness.slots()[0]));
            harness.back();
        }],
        [() => true, () => harness.open(5)],
        [() => DocumentReader.bad[1] === true, () => {
            harness.say("a page that can't be drawn", harness.slots().slice(0, 2).map(slot => harness.text(slot)));
            harness.back();
        }],
        [() => true, () => harness.open(6)],
        [() => DocumentReader.file.status === "ready" && harness.slots().length > 0 && DocumentReader.pictures[0] !== undefined, () => {}],
        [() => harness.waited > 4 && harness.drawn(), () => {
            harness.key(Qt.Key_End);
        }],
        [() => harness.pages().includes(2) && harness.drawn(), () => {
            harness.say("one that died", [DocumentReader.file.status, harness.problem().text]);
            harness.back();
        }],
        ...[11, 12, 14, 15, 16, 17].reduce((all, id) => all.concat(harness.trouble(id)), []),
        [() => true, () => harness.open(13)],
        [() => DocumentReader.file.status === "error", () => {
            harness.say("state 13", harness.problem());
            harness.pick("documentRetry");
            harness.say("tried again", DocumentReader.file.status);
        }],
        [() => DocumentReader.file.status === "ready", () => {
            harness.say("reached", [harness.problem().text, harness.list().count]);
            harness.back();
            Fixture.active = true; // The demo's: nothing asked, its own pages
        }],
        [() => harness.waited > 2, () => harness.open(5)],
        [() => harness.slots().length > 1 && harness.drawn(), () => {
            const count = harness.list().count;
            harness.pick("sectionText");
            const text = harness.here("documentText").text;
            harness.say("demo", {pages: count, said: DocumentReader.file.value.pages.length, text: text.includes("Contoso Insurance"), empty: harness.slots().length});
            harness.back();
        }],
        [() => true, () => {
            harness.say("load ok", true);
            Qt.quit();
        }]
    ]
    property int step: 0
    property int waited: 0
    StepTimer {
        interval: 100
        running: true
        onFired: {
            const [ready, act] = harness.steps[harness.step];
            try {
                if (!(harness.waited > 0 && ready())) {
                    if (++harness.waited > 100) { // 10 s
                        console.log("step " + harness.step + " never came: " + ready);
                        Qt.exit(1);
                    }
                    return;
                }
                harness.step++;
                harness.waited = 0;
                act();
            } catch (e) {
                console.log("step " + harness.step + ": " + e + "\\n" + e.stack);
                Qt.exit(1);
            }
        }
    }
}
'''


class DocumentReaderTest(ShellHarnessTest):
    maxDiff = None
    CONFIG = {'library': {'documents': True, 'paperlessUrl': BASE, 'read': False, 'music': False}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Immich.qml', 'Documents.qml', 'Jellyfin.qml',
                                                      'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml', 'ShellPicker.qml')
    SHELL = HARNESS

    def run_once(self):
        cover = self.config / 'assets/demo/covers/alice-s-adventures-in-wonderland.jpg'
        self.cover = f'file://{cover}'
        documents = [{'id': id, 'title': title, 'correspondent': 'Contoso Insurance' if id == BROKEN else 'Proseware Rentals',
                      'type': 'Póliza' if id == BROKEN else 'Contrato', 'created': '2026-11-20', 'added': f'2026-12-20T10:00:{59 - id}+01:00',
                      'cover': str(cover) if id == LONG else '', 'url': f'{BASE}/documents/{id}/details'} for id, title in TITLES.items()]
        answers = self.home / 'answers'
        answers.mkdir()
        inbox = {'state': 'ok', 'error': '', 'inboxTags': [3], 'waiting': documents[:1], 'waitingCount': 1, 'latest': documents[:5], 'count': len(documents)}
        (answers / 'documents').write_text(json.dumps(inbox))
        (answers / 'document-list-1').write_text(json.dumps({'state': 'ok', 'error': '', 'documents': documents, 'count': len(documents), 'more': False,
                                                             'types': [], 'correspondents': []}))
        for document in documents:
            page = dict(document, pages={LONG: 150, 16: 0}.get(document['id'], 3), tags=['Hogar'], inbox=document['id'] == LONG, fileName='scan.pdf',
                        text='' if document['id'] == NEXT else TEXT, textCut=document['id'] == LONG)
            (answers / f'document-page-{document["id"]}').write_text(json.dumps({'state': 'ok', 'error': '', 'document': page}))
        named = {'PYTHON': sys.executable, 'HOME': str(self.home), 'STATES': repr(STATES), 'A4': repr(A4), 'LONG': str(LONG), 'LEFT': str(LEFT),
                 'NEXT': str(NEXT), 'PICTURE': str(PICTURE), 'BROKEN': str(BROKEN), 'DYING': str(DYING), 'GONE': str(GONE), 'LARGE': str(LARGE)}
        stand_in = STAND_IN
        for name, value in named.items():
            stand_in = stand_in.replace(name, value)
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'python3').write_text(stand_in)
        (bin_dir / 'python3').chmod(0o755)
        log = self.home / 'log'
        log.touch()
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('HOME/', f'{self.home}/').replace('GONE', str(GONE)).replace('LARGE', str(LARGE)))
        with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.calls = [json.loads(line) for line in log.read_text().splitlines()]

    def of(self, id, what):
        return [call for call in self.calls if call['id'] == id and what in call]

    def same_place(self, after, before):
        self.assertEqual(after[0], before[0], 'the page in the middle')
        self.assertAlmostEqual(after[1], before[1], places=2, msg='and how far down it')

    def test_the_click_shows_page_1s_place_with_the_cover(self):
        click = self.values['at the click']
        self.assertEqual([click['pages'], click['status'], click['bar'], click['cover']], [[0], 'loading', False, self.cover])
        self.assertAlmostEqual(click['slot'], 1.414, places=2, msg='an A4 page until its size is known')
        self.assertLess(self.values['took'], 1000, 'ms')

    def test_a_picture_is_never_decoded_larger_than_it_is(self):
        width, height, asked = self.values['decoded']
        self.assertGreater(asked, 40, 'wanted wider than the reader could draw it')
        self.assertEqual([width, height], [40, 57])

    def test_a_picture_let_go_meanwhile_is_asked_for_again(self):
        self.assertEqual(self.values['let go meanwhile'], [True, {}])
        self.assertEqual(self.of(LARGE, 'want')[-1], self.of(LARGE, 'want')[-2], 'the same page at the same width')

    def test_a_picture_that_is_never_there_is_asked_for_twice_and_no_more(self):
        self.assertEqual(self.values['never there'], ["This page can't be drawn"])
        self.assertEqual(len(self.of(GONE, 'want')), 2)

    def test_the_answers_move_nothing(self):
        self.assertEqual(self.values['still waiting'], ['loading', 'loading'])
        at_click, waiting, cover, pages = self.values['before the answer']
        self.assertEqual(waiting, at_click, "Paperless's words on the document")
        self.assertEqual([cover, pages], [True, [0, 1]], "the cover shows, and with Paperless's count the next page has its place")
        before, after = self.values['answered']['at']
        self.assertEqual(after[:3], before[:3], 'the pages')
        self.assertAlmostEqual(after[3], before[3], delta=1)

    def test_of_150_pages_a_few_are_made_and_only_those_are_wanted_at_the_width_they_show_at(self):
        first = self.values['answered']
        self.assertEqual([first['count'], first['bar'], first['place'], first['cover']], [150, True, '1 of 150', False])
        self.assertEqual(first['sections'], ['Pages', 'Text', 'Details'])
        self.assertLess(len(first['made']), 6)
        want = self.of(LONG, 'want')[0]
        self.assertEqual([want['want'], want['width']], [first['made'], first['width']], 'the first is the nearest')

    def test_scrolled_far_it_wants_the_pages_there_nearest_the_middle_first(self):
        far = self.values['scrolled far']
        self.assertEqual(far['place'], '101 of 150')
        self.assertLess(len(far['made']), 6)
        self.assertEqual(far['kept'], far['made'], 'the pictures of the pages left are let go')
        want = next(call['want'] for call in self.of(LONG, 'want') if 100 in call['want'])
        self.assertEqual(sorted(want), far['made'])
        self.assertEqual(want[0], 100)
        self.assertEqual([abs(page - 100) for page in want], sorted(abs(page - 100) for page in want))

    def test_a_zoom_asks_for_wider_pictures_and_keeps_the_page(self):
        zoomed = self.values['zoomed']
        plus, ctrl_plus, before, after = zoomed['keys']
        self.assertEqual([plus[2], ctrl_plus[2], zoomed['place']], [0.25, 0.25, '101 of 150'])
        self.same_place(after, before)
        self.assertEqual(zoomed['slot'], round(zoomed['list'] * 1.5))
        self.assertIn(self.values['answered']['width'] * 1.5, [call['width'] for call in self.of(LONG, 'want') if 100 in call['want']])
        self.assertEqual(zoomed['across'], [True] * 4, 'Right, Left, and the wheel with Shift')
        self.assertEqual(zoomed['wheel'], [0.5, -0.5], 'Ctrl and the wheel, to twice the width and back')
        self.assertEqual(self.values['zoomed out'], [-0.25, -0.25, 0, 0, '101 of 150', 1.25, 1, False],
                         '- and 0, no further, whole again across, then the two buttons')

    def test_the_sidebar_made_wider_or_narrower_keeps_the_place(self):
        before, after = self.values['narrower']
        self.assertEqual(before[0], 100)
        self.same_place(after, before)
        self.assertEqual(self.values['wider on the head'], 0, 'the head stays whole')
        self.assertTrue(self.values['zoomed on the head'], "a zoom keeps the middle there too")

    def test_tab_goes_from_the_heads_buttons_to_the_sections_the_pages_and_the_bar(self):
        stops, top = self.values['tab']
        self.assertEqual(stops, ['documentZoomOut', 'documentZoomIn', 'documentZoomOut', 'documentReader', 'sectionDetails', 'sectionText', 'sectionPages',
                                 'documentInPaperless', 'documentSave', 'documentEdit', 'documentReviewed', 'documentOpen'], 'on through the bar, then all the way back')
        self.assertTrue(top, 'from page 101, the head is in view')

    def test_the_pointer_reaches_the_bar_the_sections_and_the_text(self):
        self.assertEqual(self.values['the pointer'], [1.25, True])

    def test_the_keys_and_the_wheel_scroll(self):
        moved, height, place, last = self.values['keys']
        self.assertGreater(moved['down'], 0)
        self.assertEqual(moved['up'], -moved['down'])
        self.assertGreater(moved['page down'], height / 2)
        self.assertLess(moved['page down'], height, 'a line or two of the last view stay')
        self.assertEqual([moved['space'], moved['page up'], moved['shift space']], [moved['page down'], -moved['page down'], -moved['page down']])
        self.assertEqual(moved['right'], 0, 'whole across, there is nowhere to go')
        self.assertEqual([place, last], ['150 of 150', True])
        self.assertEqual([self.values['wheel'][0] > 0, self.values['wheel'][1]], [True, True], 'a notch down from the head, where Home goes')
        at, top = self.values['wheel back to the head']
        self.assertEqual(at, top, 'a notch down and one up again: the head is whole')

    def test_the_actions_fit_the_narrow_sidebar(self):
        self.assertTrue(self.values['actions fit'])

    def test_text_shows_the_whole_text_as_written_and_copy_takes_it(self):
        shown = self.values['text']
        self.assertEqual([shown['text'], shown['format'], shown['cut'], shown['head']], [TEXT, True, True, True])
        self.assertEqual([shown['made'], shown['bar'], shown['under']], [0, False, 0], "in the pages' place, under the head")
        self.assertEqual(self.values['text from far down'], 0, 'under the head as well')
        self.assertEqual(self.values['copied'], [TEXT, 'Copied'])
        said, none = self.values['no text']
        self.assertEqual([said, none], [['No text in this document'], True])

    def test_details_shows_the_tags_the_dates_and_the_file(self):
        details, text_gone = self.values['details']
        self.assertEqual(details, ['Hogar', 'Tags', '20/11/2026', 'Dated · added 20/12/2026', 'scan.pdf', 'Original file'])
        self.assertTrue(text_gone)
        self.assertEqual(self.values['pages again'], [True, True])

    def test_the_process_ends_as_the_page_or_the_sidebar_closes_and_forward_opens_it_again(self):
        self.assertEqual(self.of(LONG, 'started')[0]['started'], ['read', BASE, str(LONG)])
        self.assertEqual(self.values['back'], 0)
        self.assertEqual(self.values['forward'], [LONG, TITLES[LONG]])
        self.assertEqual(self.values['open again'], 150)
        ends = [next(iter(set(call) - {'id'})) for call in self.calls if call['id'] == LONG and 'want' not in call]
        self.assertEqual(ends, ['started', 'ended', 'started', 'ended'], 'by back, then by the sidebar closing')

    def test_an_answer_for_the_last_document_is_not_shown_for_the_next(self):
        self.assertTrue(self.of(LEFT, 'ended'), 'it did answer')
        self.assertEqual(self.values["another's answer came"], [NEXT, 'loading', 3])
        self.assertEqual(self.values['its own came'], 3)

    def test_a_page_of_no_known_size_takes_its_pictures_shape(self):
        self.assertAlmostEqual(self.values["a picture's shape"], 0.5, places=2)

    def test_a_page_that_cant_be_drawn_says_so_in_its_place(self):
        self.assertEqual(self.values["a page that can't be drawn"], [[], ["This page can't be drawn"]])

    def test_a_process_that_dies_while_it_is_read_comes_back(self):
        self.assertEqual(self.values['one that died'], ['ready', ''])
        self.assertEqual(len(self.of(DYING, 'started')), 2)

    def test_each_problem_says_what_it_is_and_leaves_the_text(self):
        said = {id: self.values[f'state {id}'] for id in STATES}
        self.assertEqual({id: [state['text'], state['red'], state['retry']] for id, state in said.items()}, {
            11: ["Paperless isn't set up: run bin/dots config set documents.token -", False, False],
            12: ['Paperless refused its token: make a new one in Paperless (My Profile, API Auth Token) and run bin/dots config set documents.token - --replace', True, True],
            13: ["Can't reach Paperless: no answer from docs.invalid", True, True],
            14: ['Install poppler to read documents here', False, False],
            15: ["Its pages can't be shown here: it's locked with a password", False, False],
            16: ['This document has no pages', False, False],
            17: ["Its pages didn't come", True, True]})
        for id, state in said.items():
            self.assertEqual([state['open'], state['made'], state['bar']], [True, 0, False], id)
            if id != 13:
                self.assertEqual([state['text_shown'], state['problem_over_text']], [TEXT, False], id)

    def test_try_again_asks_again(self):
        self.assertEqual(self.values['tried again'], 'loading')
        self.assertEqual(self.values['reached'], ['', 3])

    def test_the_demo_draws_its_own_pages_and_asks_nothing(self):
        demo = self.values['demo']
        self.assertEqual([demo['pages'], demo['said'], demo['text'], demo['empty']], [120, 120, True, 0])
        self.assertEqual(len(self.of(BROKEN, 'started')), 1, 'the one opened before the demo')


if __name__ == '__main__':
    unittest.main()
