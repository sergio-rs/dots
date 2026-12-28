#!/usr/bin/env python3
"""Editing a document in the left sidebar's Docs tab (sidebarLeft/documents/DocumentForm and DocumentPicker,
services/DocumentDraft), in isolated, offscreen Quickshell, against a stand-in for library.py that keeps a few invented
documents, changes them and writes down what it was asked: the form has the document's four fields, and the picker the
names Paperless has, found by any part whatever their accents, a new one offered only for words no name is; a draft
outlives back, the mouse's back and forward, Escape and the sidebar's closing; saving sends only what was changed and
shows at once in the page, the lists, the filters and the card's data, and an answer from before it doesn't undo it; a
refusal takes it back, says why there or in a notification, and keeps the draft; the keyboard does all of it; each state
says what it is; and the demo edits its own documents, asking nothing. What Paperless is sent is
test_library_document_writes.py's. The look is checked by eye.

Run with: python3 tests/run.py document_edit
"""
import json
import os
import sys
from unittest import mock

from shell_harness import ShellHarnessTest

BASE = 'https://docs.invalid'
INBOX, HOME, CAR = 1, 2, 3
INVOICE, POLICY = 2, 5
NORTHWIND, CONTOSO, ALPINE = 4, 9, 11
CHOICES = {'type': [{'id': INVOICE, 'name': 'Factura'}, {'id': POLICY, 'name': 'Póliza'}],
           'correspondent': [{'id': ALPINE, 'name': 'Compañía Alpina'}, {'id': CONTOSO, 'name': 'Contoso Insurance'}, {'id': NORTHWIND, 'name': 'Northwind Energy'}],
           'tags': [{'id': CAR, 'name': 'Coche'}, {'id': HOME, 'name': 'Hogar'}, {'id': INBOX, 'name': 'Inbox'}]}
LUZ, POLIZA, NOMINA, AGUA = 12, 9, 7, 3


def document(id, title, correspondent, kind, tags, can_change=True):
    return {'id': id, 'title': title, 'correspondentId': correspondent, 'typeId': kind, 'tagIds': tags, 'canChange': can_change,
            'created': f'2026-11-{id:02d}', 'added': f'2026-12-{id:02d}T10:00:00+01:00'}


DOCUMENTS = [document(LUZ, 'Factura de la luz', NORTHWIND, INVOICE, [INBOX, HOME]), document(POLIZA, 'Póliza del hogar', CONTOSO, POLICY, [HOME]),
             document(NOMINA, 'Nómina de noviembre', None, None, [], False), document(AGUA, 'Recibo del agua', NORTHWIND, INVOICE, [HOME])]

# Stands in for python3: library.py over home/paper.json. Each command waits while home/hold-<command> is there, having
# read what it answers before that, as an answer already on its way, and home/held-<command> is there meanwhile. A title of "No" is refused, of "Lost" isn't known to be
# written, and of "Silent" ends it with no answer; with home/no-read-back there, one written answers without its document. With home/no-reviewed there, Reviewed is refused. An edit's changes come through stdin, and are kept in home/edits.
STAND_IN = '''#!PYTHON
import json, sys, time
from pathlib import Path
home, script, args = Path('HOME'), Path(sys.argv[1]).name, sys.argv[2:]
if script != 'library.py':
    sys.exit(1)
command = args[0]
with (home / 'log').open('a') as log:
    log.write(json.dumps([command, *args[2:]]) + '\\n')
with (home / 'addresses').open('a') as addresses:
    addresses.write(f'{args[1]} {command}\\n')
if command == 'document-edit':
    changes = sys.stdin.read()
    with (home / 'edits').open('a') as edits:
        edits.write(json.dumps([int(args[2]), json.loads(changes)]) + '\\n')
paper = json.loads((home / 'paper.json').read_text())
documents, choices = paper['documents'], paper['choices']
def named(kind, id):
    return next((item['name'] for item in choices[kind] if item['id'] == id), '')
def row(doc):
    return {'id': doc['id'], 'title': doc['title'], 'correspondent': named('correspondent', doc['correspondentId']), 'type': named('type', doc['typeId']),
            'created': doc['created'], 'added': doc['added'], 'cover': '', 'url': 'https://docs.invalid/documents/%d/details' % doc['id']}
def page(doc):
    return dict(row(doc), pages=1, tags=[named('tags', id) for id in doc['tagIds']], tagIds=doc['tagIds'], typeId=doc['typeId'],
                correspondentId=doc['correspondentId'], canChange=doc['canChange'], inbox=1 in doc['tagIds'], fileName='scan.pdf', text='', textCut=False)
def counted(kind, field):
    kinds = [dict(item, count=sum(doc[field] == item['id'] for doc in documents)) for item in choices[kind]]
    return [kind for kind in kinds if kind['count']]
def edit(id, changes):
    if changes.get('title') == 'No':
        return {'state': 'refused', 'field': 'title', 'error': 'Not this one.'}
    if changes.get('title') == 'Lost':
        return {'state': 'unknown', 'error': ''}
    if changes.get('title') == 'Silent':
        sys.exit(1)
    doc = next(doc for doc in documents if doc['id'] == id)
    def one(kind, value):
        if isinstance(value, dict):
            choices[kind].append({'id': 50 + sum(map(len, choices.values())), 'name': value['name']})
            return choices[kind][-1]['id']
        return value
    if 'title' in changes:
        doc['title'] = changes['title']
    for kind in ('type', 'correspondent'):
        if kind in changes:
            doc[kind + 'Id'] = one(kind, changes[kind])
    doc['tagIds'] = [tag for tag in doc['tagIds'] if tag not in changes.get('removeTags', [])] + [one('tags', tag) for tag in changes.get('addTags', [])]
    (home / 'paper.json').write_text(json.dumps(paper))
    return {} if (home / 'no-read-back').exists() else {'document': page(doc)}
answer = {'state': 'unreachable', 'error': 'not in this test'}
if command == 'documents':
    waiting = [row(doc) for doc in documents if 1 in doc['tagIds']]
    answer = {'inboxTags': [1], 'waiting': waiting[:12], 'waitingCount': len(waiting), 'latest': [row(doc) for doc in documents][:3], 'count': len(documents)}
elif command == 'document-list':
    kind, sender = [int(value or 0) for value in args[3:5]]
    shown = [row(doc) for doc in documents if kind in (0, doc['typeId']) and sender in (0, doc['correspondentId'])]
    start = 25 * (int(args[2]) - 1)
    answer = {'documents': shown[start:start + 25], 'count': len(shown), 'more': len(shown) > start + 25, 'types': counted('type', 'typeId'), 'correspondents': counted('correspondent', 'correspondentId')}
elif command == 'document-page':
    answer = {'document': page(next(doc for doc in documents if doc['id'] == int(args[2])))}
elif command == 'document-search':
    answer = {'query': args[2], 'documents': [dict(row(doc), highlights='') for doc in documents if args[2] in doc['title'].lower()], 'count': 1}
elif command == 'document-choices' and not (home / 'no-choices').exists():
    answer = choices
for _ in range(400):
    if not (home / ('hold-' + command)).exists():
        break
    (home / ('held-' + command)).touch()
    time.sleep(0.05)
(home / ('held-' + command)).unlink(missing_ok=True)
if command == 'document-edit':
    answer = edit(int(args[2]), json.loads(changes))
if command == 'document-reviewed' and (home / 'no-reviewed').exists():
    answer = {'state': 'rejected', 'error': 'Not this one.'}
elif command == 'document-reviewed':
    paper = json.loads((home / 'paper.json').read_text()) # As an edit before it left it
    for doc in paper['documents']:
        if doc['id'] == int(args[2]):
            doc['tagIds'] = [tag for tag in doc['tagIds'] if tag != 1]
    (home / 'paper.json').write_text(json.dumps(paper))
    answer = {}
print(json.dumps(dict({'state': 'ok', 'error': ''}, **answer)))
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
        implicitWidth: 460
        implicitHeight: 900
        HomeSidebarContent {
            id: content
            anchors.fill: parent
            scopeRoot: harness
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
    function here(name) { return harness.find(content, name); }
    function showing(name) { // The tab's page in view: "documentPage", "documentFormPage" or "documentPickerPage"
        return harness.here(name)?.open === true;
    }
    function top() { return ["documentPickerPage", "documentFormPage", "documentPage"].find(harness.showing) ?? "list"; }
    function said(name) { const item = harness.here(name); return item?.visible ? item.text : null; }
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function run(command) { Quickshell.execDetached(["sh", "-c", "cd HOME/ && " + command]); }
    function field(name) { const row = harness.here("documentField-" + name); return [row.label, row.subtitle]; }
    function fields() { return [harness.here("documentTitle").text, ...["correspondent", "type", "tags"].map(name => harness.field(name)[0])]; }
    function edit() { const button = harness.here("documentEdit"); return button.label || button.tip; }
    function press(name) { harness.here(name).clicked(); }
    function key(code, modifiers) { test.keyClick(code, modifiers ?? Qt.NoModifier); }
    function type(words) { for (const letter of words) test.keyClick(letter); }
    function options() { // The picker's rows made, as they are drawn
        const list = harness.here("pickerList");
        list.forceLayout();
        return Array.from({length: list.count}, (_, i) => list.itemAtIndex(i)?.item).filter(row => row).map(row => (row.selected ? "*" : "") + row.label);
    }
    // Those a screen reader says are chosen or not
    function pickable() { const list = harness.here("pickerList"); return Array.from({length: list.count}, (_, i) => list.itemAtIndex(i).item).filter(row => row.picks).map(row => row.label); }
    function built() { const list = harness.here("pickerList"); return list?.count > 0 && harness.options().length === list.count; }
    function option(label) { // Tapped by what it says
        const list = harness.here("pickerList");
        for (let i = 0; i < list.count; i++)
            if (list.itemAtIndex(i)?.item?.label === label)
                return list.itemAtIndex(i).item.tapped();
        throw new Error("no option " + label);
    }
    function search(words) { harness.here("pickerSearch").text = words; }
    function focused() {
        let item = content.Window.activeFocusItem;
        while (item && !item.objectName)
            item = item.parent;
        return item?.objectName ?? "";
    }
    function lists() { // Everywhere the documents show, but their page
        return {all: Documents.all.value.map(doc => [doc.title, doc.correspondent, doc.type]), latest: Documents.latest.map(doc => doc.title),
            waiting: Documents.waiting.map(doc => doc.title), waitingCount: Documents.waitingCount, count: Documents.allCount,
            types: Documents.types.map(kind => `${kind.name} ${kind.count}`), from: Documents.correspondents.map(kind => `${kind.name} ${kind.count}`)};
    }
    function open(id) { harness.here("document-" + id).tapped(); }
    readonly property bool quiet: !Library.pendingActions?.length && !Documents.refreshing && Documents.all.status === "ready"
    property var log: []

    // Each step: what must be so first, then what it does
    readonly property var steps: [
        [() => Config.ready && ForkConfig.ready, () => { harness.run("touch hold-document-choices"); LeftSidebar.open("documents"); }],
        [() => Documents.all.has && Documents.waiting.length > 0 && harness.here("document-12") !== null, () => harness.open(12)],
        [() => Documents.page.has && harness.here("documentEdit")?.visible, () => harness.press("documentEdit")],
        [() => harness.waited > 2, () => {
            harness.say("form", {top: harness.top(), fields: harness.fields(), under: harness.field("type")[1], focus: harness.focused(), save: harness.here("documentSaveEdit").enabled});
            harness.here("documentField-correspondent").tapped();
        }],
        [() => harness.waited > 2, () => {
            harness.say("names on their way", [harness.here("documentPickerPage").title, harness.here("pickerState").visible, harness.here("pickerList").count, harness.focused(), harness.here("documentPickerPage").open]);
            harness.run("rm hold-document-choices");
        }],
        [() => harness.built(), () => {
            harness.say("companies", [harness.options(), harness.here("pickerState").visible]);
            harness.say("companies to pick", harness.pickable());
            harness.search("ENERGY");
        }],
        [() => harness.waited > 1 && harness.built(), () => { harness.log = [harness.options()]; harness.search("compania"); }],
        [() => harness.waited > 1 && harness.built(), () => { harness.log.push(harness.options()); harness.search("contoso insurance"); }],
        [() => harness.waited > 1 && harness.built(), () => {
            harness.say("found", [...harness.log, harness.options()]);
            harness.search("comp");
            harness.key(Qt.Key_Escape); // The words go first
            harness.say("escape clears", [harness.top(), harness.here("pickerSearch").text]);
            harness.type("alp");
            harness.key(Qt.Key_Return);
        }],
        [() => harness.waited > 2, () => {
            harness.say("picked", [harness.top(), harness.fields(), harness.focused(), harness.here("documentSaveEdit").enabled]);
            harness.key(Qt.Key_Down); // On to the type, all from the keyboard
            harness.key(Qt.Key_Return);
        }],
        [() => harness.showing("documentPickerPage") && harness.waited > 2, () => harness.type("Presupuesto")],
        [() => harness.waited > 1 && harness.built(), () => {
            harness.say("pickable", harness.pickable());
            harness.log = [harness.options()];
            harness.key(Qt.Key_Return); // Never makes one: goes to its row
            harness.log.push(harness.top(), harness.focused(), DocumentDraft.drafts[12].type ?? "unchanged");
            harness.key(Qt.Key_Return);
        }],
        [() => harness.waited > 2, () => {
            harness.say("a new type", [...harness.log, harness.top(), harness.field("type"), harness.focused()]);
            harness.here("documentField-tags").tapped();
        }],
        [() => harness.waited > 2 && harness.built(), () => {
            harness.log = [harness.options()];
            harness.key(Qt.Key_Down);
            harness.key(Qt.Key_Return); // Inbox, off
            harness.key(Qt.Key_Down);
            harness.key(Qt.Key_Down);
            harness.log.push(harness.focused());
            harness.key(Qt.Key_Up);
            harness.key(Qt.Key_Up);
            harness.key(Qt.Key_Up);
            harness.log.push(harness.focused());
            harness.option("Coche");
            harness.log.push(harness.options());
            harness.option("Coche");
            harness.log.push(harness.options());
            harness.option("Coche");
            harness.search("2027");
        }],
        [() => harness.waited > 1 && harness.built(), () => harness.option("Make “2027”")],
        [() => harness.waited > 1 && harness.built() && harness.options().length === 4, () => {
            harness.say("tags", [...harness.log, harness.options(), harness.here("pickerSearch").text, harness.top()]);
            harness.key(Qt.Key_Escape);
            harness.say("escape goes back", [harness.top(), harness.field("tags")]);
            const title = harness.here("documentTitle");
            title.forceActiveFocus();
            title.cursorPosition = title.text.length;
            harness.type(" 11");
            const stops = [];
            for (let i = 0; i < 3; i++) {
                harness.key(Qt.Key_Tab);
                stops.push(harness.focused());
            }
            harness.say("tab", stops);
            harness.log = [harness.fields()];
            harness.key(Qt.Key_Escape);
            harness.log.push(harness.top(), harness.edit(), harness.focused(), harness.here("documentPage").title);
            harness.press("documentEdit");
            harness.log.push(harness.top(), harness.fields());
            content.pageTrail.back();
            harness.log.push(harness.top());
            content.pageTrail.forward();
            harness.log.push(harness.top(), harness.fields());
            harness.here("documentField-type").tapped();
            content.pageTrail.back();
            content.pageTrail.forward();
            harness.log.push(harness.top(), harness.here("documentPickerPage").title);
            content.pageTrail.back();
            content.pageTrail.back();
            content.pageTrail.back();
            harness.log.push(harness.top());
            harness.open(3); // Another's, and back to this one
        }],
        [() => Documents.page.value?.id === 3, () => {
            harness.log.push(harness.edit());
            content.pageTrail.back();
            harness.open(12);
        }],
        [() => Documents.page.value?.id === 12, () => {
            harness.press("documentEdit");
            harness.say("kept", [...harness.log, harness.fields()]);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => harness.waited > 6, () => LeftSidebar.open("documents")],
        [() => harness.waited > 3, () => {
            if (harness.top() === "list")
                harness.open(12);
        }],
        [() => Documents.page.value?.id === 12, () => {
            if (harness.top() === "documentPage")
                harness.press("documentEdit");
        }],
        [() => harness.waited > 2, () => {
            harness.say("kept as the sidebar closed", harness.fields());
            harness.run("touch hold-document-page");
        }],
        [() => harness.waited > 3, () => { // Forward through all three as its page loads again
            harness.here("documentField-type").tapped();
            harness.log = [harness.top()];
            for (const way of ["back", "forward"])
                for (let i = 0; i < 3; i++)
                    content.pageTrail[way]();
            harness.log.push(Documents.page.has, harness.top());
        }],
        [() => harness.waited > 2, () => {
            if (harness.top() === "documentPickerPage") // A tap there
                harness.option("Factura");
            harness.say("forward as its page loads", harness.log);
            harness.run("rm hold-document-page");
        }],
        [() => Documents.page.has && harness.waited > 2, () => {
            if (harness.top() === "documentPickerPage")
                content.pageTrail.back();
            // A list asked for before the edit, answered after it
            harness.run("touch hold-document-list hold-documents hold-document-edit");
        }],
        [() => harness.waited > 3 && harness.quiet, () => { harness.say("before", harness.lists()); Documents.refresh(); Documents.ask(1); }],
        [() => harness.waited > 5, () => {
            harness.here("documentTitle").forceActiveFocus();
            harness.key(Qt.Key_Return);
            harness.say("saved at once", {top: harness.top(), title: harness.here("documentPage").title, tags: Documents.page.value.tags, from: Documents.page.value.correspondent,
                type: Documents.page.value.type, lists: harness.lists(), edit: harness.here("documentEdit").enabled, reviewed: harness.here("documentReviewed").visible});
            content.pageTrail.forward();
            harness.say("forward after a save", harness.top());
            harness.run("rm hold-document-list hold-documents");
        }],
        [() => harness.waited > 8, () => {
            harness.say("late answers", harness.lists());
            harness.run("rm hold-document-edit");
        }],
        [() => harness.waited > 8 && harness.quiet, () => {
            harness.say("saved", {draft: DocumentDraft.drafts[12] ?? null, ids: [Documents.page.value.typeId, Documents.page.value.tagIds], lists: harness.lists(),
                button: harness.edit(), choices: DocumentDraft.choices.value.type.map(kind => kind.name)});
            // A tag it has that the names, from before its save, don't: off, and looked for again
            const names = DocumentDraft.choices.value;
            DocumentDraft.choices.change(Object.assign({}, names, {tags: names.tags.filter(tag => tag.name !== "2027")}));
            harness.press("documentEdit");
            harness.here("documentField-tags").tapped();
        }],
        [() => harness.waited > 2 && harness.built(), () => { harness.option("2027"); harness.here("documentPickerPage").back(); }],
        [() => harness.waited > 5, () => harness.here("documentField-tags").tapped()],
        [() => harness.waited > 2 && harness.built(), () => { harness.log = [DocumentDraft.drafts[12]?.remove]; harness.search("2027"); }],
        [() => harness.waited > 1 && harness.built(), () => {
            harness.log.push(harness.options());
            harness.here("pickerList").itemAtIndex(harness.here("pickerList").count - 1).item.tapped();
            harness.say("its own tag again", [...harness.log, DocumentDraft.drafts[12] ?? null]);
            harness.here("documentPickerPage").back();
            harness.press("documentCancel");
            Documents.list(2, 0); // Facturas alone
        }],
        // Back and forward since its title was saved, as its page is slow
        [() => harness.quiet && Documents.all.value.length === 1, () => harness.run("touch hold-document-page")],
        [() => harness.waited > 3, () => {
            content.pageTrail.back();
            content.pageTrail.forward();
            harness.say("forward after a new title", [harness.top(), Documents.page.has, harness.here("documentPage").title]);
            harness.run("rm hold-document-page");
        }],
        // Out of what the list is narrowed to
        [() => harness.quiet && Documents.page.has, () => {
            harness.press("documentEdit");
            harness.here("documentFormPage").back();
            harness.here("documentPage").back();
            harness.open(3);
        }],
        [() => Documents.page.value?.id === 3, () => { harness.press("documentEdit"); harness.here("documentField-type").tapped(); }],
        [() => harness.waited > 2 && harness.built(), () => { harness.option("No type"); harness.run("touch no-read-back hold-document-page"); }],
        [() => harness.waited > 3, () => {
            harness.log = [Documents.all.value.length, Documents.allCount];
            harness.press("documentSaveEdit");
            harness.log.push(Documents.all.value.length, Documents.allCount, Documents.types.map(kind => `${kind.name} ${kind.count}`));
        }],
        [() => harness.waited > 5 && !Documents.editing, () => { // Its page asked for again: what its row said, with the edit
            harness.say("read again", [Documents.page.has, harness.here("documentPage").item.document.type]);
            harness.run("rm no-read-back hold-document-page");
        }],
        [() => harness.waited > 5 && harness.quiet && Documents.page.has, () => {
            harness.say("out of the filter", [...harness.log, Documents.all.value.length, Documents.page.value.type]);
            Documents.ask(1);
        }],
        [() => harness.waited > 3 && harness.quiet && !Documents.listing, () => {
            harness.say("its filter still shows", [Documents.all.value.length, harness.here("type-2")?.label ?? "", harness.here("type-2")?.toggled ?? false]);
            Documents.list(0, 11); // Compañía Alpina's one
        }],
        [() => harness.waited > 3 && harness.quiet && Documents.all.value.length === 1, () => {
            const doc = {id: 12, title: "Factura de la luz 11", typeId: null, type: "", correspondentId: 11, correspondent: "Compañía Alpina", tagIds: [2, 3], tags: ["Hogar", "Coche"], added: "2026-12-12T10:00:00+01:00", inbox: false};
            DocumentDraft.set(doc, "correspondent", null);
            DocumentDraft.save(doc);
        }],
        [() => harness.waited > 5 && harness.quiet && !Documents.editing, () => Documents.ask(1)],
        [() => harness.waited > 3 && harness.quiet && !Documents.listing, () => {
            const chip = harness.here("typeFrom");
            harness.log = [Documents.all.value.length, chip.label, chip.toggled, harness.here("typeAll").toggled, Documents.correspondents.map(kind => `${kind.name} ${kind.count}`)];
            Documents.list(0, 0);
        }],
        [() => harness.waited > 3 && harness.quiet && !Documents.listing, () => {
            harness.say("a company with none left", [...harness.log, harness.here("typeFrom").label, Documents.correspondents.map(kind => `${kind.name} ${kind.count}`)]);
            harness.here("documentPage").back();
            Documents.list(0, 0);
        }],
        // Refused, its page open
        [() => harness.quiet && Documents.all.value.length === 4 && harness.here("document-9") !== null, () => harness.open(9)],
        [() => Documents.page.value?.id === 9, () => {
            harness.press("documentEdit");
            const title = harness.here("documentTitle");
            title.forceActiveFocus();
            title.selectAll();
            harness.key(Qt.Key_Backspace);
            harness.log = [harness.said("documentFailure"), harness.here("documentSaveEdit").enabled];
            harness.key(Qt.Key_Return);
            harness.log.push(harness.top());
            harness.type("No");
            harness.press("documentSaveEdit");
            harness.log.push(harness.here("documentPage").title, Documents.all.value[1].title);
        }],
        [() => (DocumentDraft.drafts[9]?.failure ?? "") !== "", () => {
            harness.log.push(harness.here("documentPage").title, Documents.all.value[1].title, harness.said("documentRefused"), harness.edit());
            harness.press("documentEdit");
            harness.log.push(harness.fields()[0], harness.said("documentFailure"));
            harness.press("documentCancel");
            harness.say("refused", [...harness.log, harness.top(), DocumentDraft.drafts[9] ?? null, harness.said("documentRefused"), harness.edit()]);
            content.pageTrail.forward();
            harness.say("forward after Cancel", harness.top());
            // And with the page left before the answer
            harness.press("documentEdit");
            harness.run("touch hold-document-edit");
        }],
        [() => harness.waited > 3, () => {
            DocumentDraft.set(Documents.page.value, "title", "No");
            harness.press("documentSaveEdit");
            harness.here("documentPage").back();
            harness.run("rm hold-document-edit");
        }],
        [() => (DocumentDraft.drafts[9]?.failure ?? "") !== "", () => {
            harness.say("refused behind", Documents.all.value[1].title);
            harness.open(9);
        }],
        [() => Documents.page.value?.id === 9 && harness.quiet, () => {
            harness.say("its page again", harness.said("documentRefused"));
            harness.press("documentEdit");
            harness.press("documentCancel");
            harness.press("documentEdit");
            DocumentDraft.set(Documents.page.value, "title", "Lost");
            harness.press("documentSaveEdit");
        }],
        [() => harness.waited > 5 && DocumentDraft.drafts[9]?.saving === false, () => {
            harness.log = [harness.here("documentPage").title, harness.said("documentRefused"), harness.edit(), DocumentDraft.drafts[9].title];
            harness.press("documentEdit");
            DocumentDraft.set(Documents.page.value, "title", "Silent");
            harness.press("documentSaveEdit");
        }],
        [() => harness.waited > 5 && DocumentDraft.drafts[9]?.saving === false, () => {
            harness.say("not known", [...harness.log, harness.said("documentRefused") === harness.log[1], DocumentDraft.drafts[9].title]);
            DocumentDraft.cancel(9);
            harness.here("documentPage").back();
            harness.open(7); // One this account may only read
        }],
        [() => Documents.page.value?.id === 7, () => {
            harness.press("documentEdit");
        }],
        [() => harness.waited > 2, () => {
            harness.say("only to read", [harness.said("documentReadOnly") !== null, harness.here("documentFields").visible, harness.here("documentTitle").visible, harness.here("documentSaveEdit").visible]);
            harness.here("documentFormPage").back();
            harness.here("documentPage").back();
            harness.run("touch no-choices");
            harness.open(3);
        }],
        [() => Documents.page.value?.id === 3, () => {
            DocumentDraft.choices.clear();
            harness.press("documentEdit");
            harness.here("documentField-tags").tapped();
        }],
        [() => DocumentDraft.choices.status === "error" && harness.here("pickerRetry").visible, () => {
            harness.log = [harness.here("pickerState").visible, harness.here("pickerList").count];
            harness.run("rm no-choices");
        }],
        [() => harness.waited > 2, () => harness.press("pickerRetry")],
        [() => DocumentDraft.choices.status === "ready" && harness.built(), () => {
            harness.say("names that didn't come", [...harness.log, harness.here("pickerRetry").visible, harness.options().length]);
            harness.here("documentPickerPage").back();
            // Another Paperless, with a save on its way, a draft open and a document that forward would open again
            DocumentDraft.set({id: 9, title: "Póliza del hogar", tagIds: [2], tags: ["Hogar"]}, "title", "No");
            harness.run("touch hold-document-edit hold-document-choices");
        }],
        [() => harness.waited > 2, () => {
            DocumentDraft.ask(true);
            DocumentDraft.save({id: 9, title: "Póliza del hogar", tagIds: [2], tags: ["Hogar"], added: "2026-12-09T10:00:00+01:00", inbox: false});
            DocumentDraft.set(Documents.page.value, "title", "For the old one");
            ForkConfig.options.library.paperlessUrl = "https://other.invalid";
            harness.log = [Object.keys(DocumentDraft.drafts).length, DocumentDraft.choices.has, Documents.all.has, Documents.waiting.length + Documents.latest.length, Documents.count];
        }],
        [() => harness.waited > 1, () => {
            harness.log.push(harness.top(), Documents.pageId, DocumentReader.documentId);
            content.pageTrail.forward();
            harness.log.push(harness.top());
            harness.run("rm hold-document-edit hold-document-choices");
        }],
        [() => harness.waited > 8 && harness.quiet && Documents.latest.length > 0, () => {
            harness.say("another address", [...harness.log, Object.keys(DocumentDraft.drafts).length, Documents.all.value.length, DocumentDraft.choices.has]);
            harness.run("cp log asked");
        }],
        [() => harness.waited > 4 && harness.quiet, () => {
            Fixture.active = true;
        }],
        [() => harness.waited > 3 && Documents.all.has, () => {
            harness.log = [Documents.all.value[0].id];
            harness.open(harness.log[0]);
            harness.press("documentEdit");
            DocumentDraft.toggle(Documents.page.value, DocumentDraft.choices.value.tags.find(tag => tag.name === "Banco"));
            harness.here("documentTitle").forceActiveFocus();
            harness.type("!");
            harness.key(Qt.Key_Return);
            harness.log = [harness.here("documentPage").title.includes("!"), Documents.all.value[0].title === harness.here("documentPage").title];
        }],
        [() => harness.waited > 2, () => {
            harness.log.push(Object.keys(DocumentDraft.drafts).length, Documents.editing);
            harness.press("documentEdit");
            harness.here("documentTitle").text = "";
            DocumentDraft.set(Documents.page.value, "title", "n".repeat(129));
            harness.press("documentSaveEdit");
        }],
        [() => harness.waited > 2, () => {
            const refused = harness.said("documentRefused");
            Documents.openPage(Documents.pageId);
            harness.say("demo", [...harness.log, refused, Documents.page.value.tags.includes("Banco")]);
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


class DocumentEditTest(ShellHarnessTest):
    maxDiff = None
    CONFIG = {'library': {'documents': True, 'paperlessUrl': BASE, 'read': False, 'music': False}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Immich.qml', 'Documents.qml', 'Jellyfin.qml',
                                                      'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml', 'ShellPicker.qml')
    SHELL = HARNESS

    def run_once(self):
        (self.home / 'paper.json').write_text(json.dumps({'documents': DOCUMENTS, 'choices': CHOICES}))
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'python3').write_text(STAND_IN.replace('PYTHON', sys.executable).replace('HOME', str(self.home)))
        (bin_dir / 'notify-send').write_text(f'#!/bin/sh\nprintf "%s|" "$@" >> "{self.home}/notified"\n')
        for name in ('python3', 'notify-send'):
            (bin_dir / name).chmod(0o755)
        for name in ('log', 'notified'):
            (self.home / name).touch()
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('HOME/', f'{self.home}/'))
        with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.calls = [json.loads(line) for line in (self.home / 'asked').read_text().splitlines()]
        self.late = [json.loads(line) for line in (self.home / 'log').read_text().splitlines()][len(self.calls):]
        self.notified = (self.home / 'notified').read_text()
        self.edits = [tuple(json.loads(line)) for line in (self.home / 'edits').read_text().splitlines()]
        self.addresses = (self.home / 'addresses').read_text().splitlines()

    def test_the_form_opens_with_what_the_document_says(self):
        self.assertEqual(self.values['form'], {'top': 'documentFormPage', 'fields': ['Factura de la luz', 'Northwind Energy', 'Factura', 'Inbox, Hogar'],
                                               'under': 'Type', 'focus': 'documentTitle', 'save': False})

    def test_the_names_show_as_they_come_the_documents_own_first(self):
        self.assertEqual(self.values['names on their way'], ['Company', True, 0, 'pickerSearch', True], 'their rows to come, the search ready')
        self.assertEqual(self.values['companies'], [['No company', '*Northwind Energy', 'Compañía Alpina', 'Contoso Insurance'], False])

    def test_a_search_finds_any_part_whatever_its_accents_and_offers_a_new_one_only_for_no_name_there_is(self):
        self.assertEqual(self.values['found'], [['*Northwind Energy', 'Make “ENERGY”'], ['Compañía Alpina', 'Make “compania”'], ['Contoso Insurance']])

    def test_only_a_choice_says_whether_it_is_chosen(self):
        self.assertEqual(self.values['companies to pick'], self.values['companies'][0][:1] + ['Northwind Energy', 'Compañía Alpina', 'Contoso Insurance'])
        self.assertEqual(self.values['pickable'], [], 'neither the row that says nothing matches nor the one that makes a new one')

    def test_enter_picks_the_first_match_and_goes_back_to_its_field(self):
        self.assertEqual(self.values['picked'], ['documentFormPage', ['Factura de la luz', 'Compañía Alpina', 'Factura', 'Inbox, Hogar'],
                                                 'documentField-correspondent', True])

    def test_enter_in_the_search_never_makes_a_new_one_its_row_does_and_the_form_says_so(self):
        options, *entered, top, field, focus = self.values['a new type']
        self.assertEqual(options, ['Nothing matches', 'Make “Presupuesto”'])
        self.assertEqual(entered, ['documentPickerPage', 'option-new', 'unchanged'])
        self.assertEqual((top, field, focus), ('documentFormPage', ['Presupuesto', 'Type · new in Paperless: Presupuesto'], 'documentField-type'))

    def test_tags_go_on_and_off_in_place(self):
        before, last, search, both, off, made, words, top = self.values['tags']
        self.assertEqual(before, ['*Inbox', '*Hogar', 'Coche'])
        self.assertEqual((last, search), (f'option-{CAR}-Coche', 'pickerSearch'), 'the arrows go down the list and back up to the search')
        self.assertEqual([both, off], [['Inbox', '*Hogar', '*Coche'], ['Inbox', '*Hogar', 'Coche']])
        self.assertEqual((made, words, top), (['Inbox', '*Hogar', '*2027', '*Coche'], '', 'documentPickerPage'), 'a new one shows among its own')

    def test_escape_clears_the_words_then_goes_back(self):
        self.assertEqual(self.values['escape clears'], ['documentPickerPage', ''])
        self.assertEqual(self.values['escape goes back'], ['documentFormPage', ['Hogar, Coche, 2027', 'Tags · new in Paperless: 2027']])

    def test_tab_goes_through_the_form(self):
        self.assertEqual(self.values['tab'], ['documentField-correspondent', 'documentCancel', 'documentSaveEdit'], 'its rows are one stop')

    def test_a_half_made_edit_outlives_every_way_out(self):
        edit = ['Factura de la luz 11', 'Compañía Alpina', 'Presupuesto', 'Hogar, Coche, 2027']
        self.assertEqual(self.values['kept'], [
            edit, 'documentPage', 'Keep editing', 'documentEdit', 'Factura de la luz',  # Escape: its page is as Paperless has it
            'documentFormPage', edit, 'documentPage', 'documentFormPage', edit,  # The button, then the mouse's back and forward
            'documentPickerPage', 'Type', 'list', 'Edit', edit])  # And over the picker, to the list, and by another document
        self.assertEqual(self.values['kept as the sidebar closed'], edit)

    def test_a_save_sends_only_what_was_changed(self):
        self.assertEqual(self.edits, [(LUZ, {'title': 'Factura de la luz 11', 'type': {'name': 'Presupuesto'}, 'correspondent': ALPINE,
                                        'addTags': [CAR, {'name': '2027'}], 'removeTags': [INBOX]}),
                                 (AGUA, {'type': None}), (LUZ, {'correspondent': None}), (POLIZA, {'title': 'No'}), (POLIZA, {'title': 'No'}),
                                 (POLIZA, {'title': 'Lost'}), (POLIZA, {'title': 'Silent'}), (POLIZA, {'title': 'No'})], 'and each once')

    def test_no_title_is_an_argument_any_user_of_the_computer_can_read(self):
        self.assertEqual([call for call in self.calls if call[0] == 'document-edit'], [['document-edit', str(id)] for id, _ in self.edits])
        for title in ('Factura', 'Póliza', 'For the old one'):
            self.assertNotIn(title, self.notified)

    def test_a_save_shows_everywhere_before_paperless_answers(self):
        saved = self.values['saved at once']
        lists = saved.pop('lists')
        self.assertEqual(saved, {'top': 'documentPage', 'title': 'Factura de la luz 11', 'tags': ['Hogar', 'Coche', '2027'], 'from': 'Compañía Alpina',
                                 'type': 'Presupuesto', 'edit': False, 'reviewed': False})
        self.assertEqual(lists, {**self.values['before'], 'all': [['Factura de la luz 11', 'Compañía Alpina', 'Presupuesto'], *self.values['before']['all'][1:]],
                                 'latest': ['Factura de la luz 11', 'Póliza del hogar', 'Nómina de noviembre'], 'waiting': [], 'waitingCount': 0,
                                 'types': ['Factura 1', 'Póliza 1'], 'from': ['Contoso Insurance 1', 'Northwind Energy 1', 'Compañía Alpina 1']})

    def test_an_answer_from_before_the_edit_doesnt_undo_it(self):
        for name in ('all', 'latest', 'waiting', 'waitingCount'):
            self.assertEqual(self.values['late answers'][name], self.values['saved']['lists'][name], name)
        self.assertEqual(self.values['saved']['lists']['types'], ['Factura 1', 'Póliza 1', 'Presupuesto 1'], 'counted again once it is written')

    def test_once_saved_the_draft_is_gone_and_new_names_are_there_to_pick(self):
        self.assertEqual({name: value for name, value in self.values['saved'].items() if name != 'lists'},
                         {'draft': None, 'ids': [58, [HOME, CAR, 59]], 'button': 'Edit', 'choices': ['Factura', 'Póliza', 'Presupuesto']})

    def test_a_tag_of_its_own_taken_off_is_there_to_put_back_before_the_names_have_it(self):
        self.assertEqual(self.values['its own tag again'], [[{'id': 59, 'name': '2027'}], ['2027'], None], 'found, not a new one, and nothing left to save')

    def test_a_document_edited_out_of_the_filter_leaves_the_list(self):
        self.assertEqual(self.values['out of the filter'], [1, 1, 0, 0, ['Factura 0', 'Póliza 1', 'Presupuesto 1'], 0, ''])

    def test_a_page_read_again_after_an_edit_shows_it_meanwhile(self):
        self.assertEqual(self.values['read again'], [False, ''])

    def test_a_filter_with_no_document_left_still_shows_until_it_is_cleared(self):
        self.assertEqual(self.values['its filter still shows'], [0, 'Factura', True])
        self.assertEqual(self.values['a company with none left'], [0, 'Compañía Alpina', True, True,
                                                                   ['Contoso Insurance 1', 'Northwind Energy 1', 'Compañía Alpina 0'],
                                                                   'From', ['Contoso Insurance 1', 'Northwind Energy 1']])

    def test_a_save_whose_answer_never_came_says_it_isnt_known_and_keeps_the_draft(self):
        self.assertEqual(self.values['not known'], ['Póliza del hogar', "Paperless's answer never came, so it isn't known if your changes were saved. "
                                                    'Check the document there before you save them again.', 'Keep editing', 'Lost', True, 'Silent'])

    def test_another_address_drops_the_drafts_and_all_of_the_old_ones(self):
        self.assertEqual(self.values['another address'], [0, False, False, 0, 0, 'list', 0, 0, 'list', 0, 4, False])
        self.assertEqual({line for line in self.addresses if line.endswith('document-edit')}, {f'{BASE} document-edit'})
        self.assertIn('https://other.invalid documents', self.addresses)

    def test_no_title_isnt_saved(self):
        self.assertEqual(self.values['refused'][:3], ['Write a title', False, 'documentFormPage'])

    def test_a_refusal_takes_it_back_says_why_and_keeps_the_draft_until_cancel(self):
        self.assertEqual(self.values['refused'][3:], ['No', 'No', 'Póliza del hogar', 'Póliza del hogar', "Your changes aren't saved. Title: Not this one.",
                                                      'Keep editing', 'No', 'Title: Not this one.', 'documentPage', None, None, 'Edit'])

    def test_a_refusal_with_its_page_left_is_a_notification(self):
        self.assertEqual(self.values['refused behind'], 'Póliza del hogar')
        self.assertEqual(self.notified, "-a|Shell|A document isn't changed|Title: Not this one. What you wrote is still in its Edit page.|"
                                        "-a|Shell|A document isn't changed|Title: Not this one.|", 'the second as its address was left')
        self.assertEqual(self.values['its page again'], "Your changes aren't saved. Title: Not this one.")

    def test_forward_doesnt_reopen_a_form_that_was_saved_or_cancelled(self):
        self.assertEqual([self.values['forward after a save'], self.values['forward after Cancel']], ['documentPage'] * 2)

    def test_forward_shows_the_title_saved_before_its_page_comes(self):
        self.assertEqual(self.values['forward after a new title'], ['documentPage', False, 'Factura de la luz 11'])

    def test_forward_opens_no_picker_until_its_document_is_here(self):
        self.assertEqual(self.values['forward as its page loads'], ['documentPickerPage', False, 'documentFormPage'])

    def test_a_document_this_account_may_only_read_says_so(self):
        self.assertEqual(self.values['only to read'], [True, False, False, False])

    def test_names_that_didnt_come_are_asked_for_again(self):
        self.assertEqual(self.values["names that didn't come"], [True, 0, False, 4])

    def test_the_demo_edits_its_own_and_asks_nothing(self):
        self.assertEqual(self.values['demo'], [True, True, 0, False, "Your changes aren't saved. Title: Ensure this field has no more than 128 characters.", True],
                         'no edit still on its way, and at the end the first one still there as it is opened again')
        self.assertEqual(self.late, [])


if __name__ == '__main__':
    import unittest
    unittest.main()
