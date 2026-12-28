#!/usr/bin/env python3
"""The counts of services/Documents.qml while the first list of a filter is on its way, in isolated, offscreen Quickshell,
against test_document_edit_qml.py's stand-in for library.py: a document edited meanwhile is never counted as it was,
whether its save ends before that list comes, after it or refused, nor in the types and companies to pick from; one
reviewed, or given another title, doesn't keep that list waiting; one reviewed that isn't among the few of To review that
show stays out of its count when an answer from before comes; and a refusal takes back just what was done: the only
company is there again, and a Reviewed forgotten with its Paperless isn't counted twice.

Run with: python3 tests/run.py document_first_list
"""
import json
import os
import sys
from unittest import mock

import test_document_edit_qml as edit
from shell_harness import ShellHarnessTest

SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    Process { id: shell }
    // The next step waits for it to end, so for what it says is there: a command held has read what it answers
    function run(command) {
        shell.command = ["sh", "-c", "cd HOME/ && " + command];
        shell.running = true;
    }
    function held(command) { harness.run(`until [ -e held-${command} ]; do sleep 0.02; done`); }
    function release(command) { harness.run(`rm hold-${command}`); }
    function edit(change) { change(Documents.page.value); DocumentDraft.save(Documents.page.value); }
    function untyped() { harness.edit(doc => DocumentDraft.set(doc, "type", null)); }
    function count(kinds, id) { return kinds.find(kind => kind.id === id)?.count ?? 0; }
    // What the list and its chips say: its state, its rows, its count (as the tab shows it, once the list is there) and the type's
    function shown() {
        return [Documents.all.status, Documents.all.value?.length ?? null, Documents.all.has ? Documents.allCount : null, harness.count(Documents.types, 5)];
    }
    property var log: []
    function note() { harness.log.push(harness.shown()); }
    Connections { // As each answer was taken in
        target: Documents.all
        function onStatusChanged() { Qt.callLater(harness.note); }
    }
    property var waiting: [] // The count of To review, as it goes
    property var companies: [] // The count of the company picked from, as it goes
    property real fetchedAt: 0
    readonly property bool quiet: Library.pendingActions.length === 0 && !Documents.listing && !Documents.editing && Documents.reviewing.length === 0
    readonly property var steps: [
        [() => ForkConfig.ready && Documents.waiting.length > 0, () => { Documents.list(0, 0); Documents.openPage(4); }],

        // Saved as the list is on its way, and still being saved as it comes
        [() => harness.quiet && Documents.all.has && Documents.page.has, () => harness.run("touch hold-document-list hold-document-edit")],
        [() => true, () => { Documents.list(5, 0); harness.held("document-list"); }],
        [() => true, () => { harness.untyped(); harness.log = [harness.shown()]; harness.held("document-edit"); }],
        [() => true, () => harness.release("document-list")],
        [() => !Documents.listing, () => { harness.say("saving", [...harness.log, harness.shown()]); harness.release("document-edit"); }],
        [() => harness.quiet && Documents.all.has, () => {
            harness.say("saved", harness.shown());
            harness.run("touch hold-document-list");
        }],

        // Saved before it comes
        [() => true, () => { Documents.list(0, 4); Documents.openPage(3); harness.held("document-list"); }],
        [() => Documents.page.has, () => { harness.companies = [harness.count(Documents.correspondents, 4)]; harness.edit(doc => DocumentDraft.set(doc, "correspondent", null)); harness.log = []; }],
        [() => !Documents.editing, () => { harness.companies.push(harness.count(Documents.correspondents, 4)); harness.release("document-list"); }],
        [() => harness.quiet && Documents.all.has, () => {
            harness.say("saved before", harness.log);
            harness.say("company", [...harness.companies, harness.count(Documents.correspondents, 4)]);
            harness.run("touch hold-document-list hold-document-edit");
        }],

        // Refused, once it came
        [() => true, () => { Documents.list(5, 0); harness.held("document-list"); }],
        [() => true, () => {
            harness.edit(doc => { DocumentDraft.set(doc, "type", null); DocumentDraft.set(doc, "title", "No"); });
            harness.log = [harness.shown()];
            harness.release("document-list");
        }],
        [() => !Documents.listing, () => { harness.log.push(harness.shown()); harness.release("document-edit"); }],
        [() => harness.quiet && Documents.all.has, () => {
            harness.say("refused", harness.log);
            DocumentDraft.cancel(3); // What it was refused is still in its form
            harness.run("touch hold-document-list");
        }],

        // Reviewed before it comes, which none of its counts depend on
        [() => true, () => { Documents.list(2, 0); harness.held("document-list"); }],
        [() => true, () => Documents.reviewed(20)],
        [() => Documents.reviewing.length === 0, () => { harness.log = []; harness.release("document-list"); }],
        [() => harness.quiet && Documents.all.has, () => {
            harness.say("reviewed", harness.log);
            harness.run("touch hold-document-list");
        }],

        // Only its title saved before it comes, though Paperless answers with the whole document
        [() => true, () => { Documents.list(2, 4); harness.held("document-list"); }],
        [() => true, () => harness.edit(doc => DocumentDraft.set(doc, "title", "Otro"))],
        [() => !Documents.editing, () => { harness.log = []; harness.release("document-list"); }],
        [() => harness.quiet && Documents.all.has, () => {
            harness.say("title", [Documents.page.value.title, harness.log]);
            harness.run("touch hold-documents hold-document-reviewed");
        }],

        // To review's own answer, asked for before the eldest of those it counts and doesn't show was reviewed
        [() => true, () => { Documents.refresh(); Documents.openPage(1); harness.held("documents"); }],
        [() => Documents.page.has, () => {
            harness.log = [Documents.waitingCount];
            Documents.reviewed(1);
            harness.log.push(Documents.waitingCount);
            harness.fetchedAt = Documents.fetchedAt;
            harness.release("documents");
        }],
        [() => Documents.fetchedAt > harness.fetchedAt, () => {
            harness.log.push(Documents.waitingCount);
            harness.fetchedAt = Documents.fetchedAt;
            harness.release("document-reviewed");
        }],
        [() => harness.quiet && Documents.fetchedAt > harness.fetchedAt, () => {
            harness.say("to review", [...harness.log, Documents.waitingCount]);
            harness.run("touch no-reviewed hold-document-reviewed");
        }],

        // Reviewed, refused once another Paperless was asked and this one again, which has it waiting
        [() => true, () => { Documents.reviewed(10); harness.waiting = [Documents.waitingCount]; harness.held("document-reviewed"); }],
        [() => true, () => {
            ForkConfig.options.library.paperlessUrl = "https://other.invalid";
            ForkConfig.options.library.paperlessUrl = "https://docs.invalid";
            harness.waiting.push(Documents.waitingCount);
        }],
        [() => Documents.waiting.length > 0, () => { harness.waiting.push(Documents.waitingCount); harness.run("touch hold-documents"); }],
        [() => true, () => harness.release("document-reviewed")],
        [() => true, () => harness.held("documents")], // Asked for again as the refusal ended
        [() => true, () => {
            harness.say("forgotten", [...harness.waiting, Documents.waitingCount]);
            harness.run("rm hold-documents; cp one.json paper.json");
        }],

        // The only company's only document out of it, refused as the first list with no filter is on its way
        [() => harness.quiet, () => Documents.list(0, 4)],
        [() => harness.quiet && Documents.all.has, () => { Documents.openPage(1); harness.run("touch hold-document-list hold-document-edit"); }],
        [() => Documents.page.has, () => { Documents.list(0, 0); harness.held("document-list"); }],
        [() => true, () => {
            harness.companies = [Documents.types.length, harness.count(Documents.correspondents, 4)];
            harness.edit(doc => { DocumentDraft.set(doc, "correspondent", null); DocumentDraft.set(doc, "title", "No"); });
            harness.companies.push(harness.count(Documents.correspondents, 4));
            harness.release("document-edit");
        }],
        [() => !Documents.editing, () => {
            harness.say("only company", [...harness.companies, harness.count(Documents.correspondents, 4)]);
            harness.release("document-list");
        }],
        [() => harness.quiet && Documents.all.has, () => {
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
            if (!(harness.waited > 0 && !shell.running && ready())) {
                if (++harness.waited > 100) { // 10 s
                    console.log("step " + harness.step + " never came: " + ready);
                    Qt.exit(1);
                }
                return;
            }
            harness.step++;
            harness.waited = 0;
            act();
        }
    }
}
'''


class DocumentFirstListTest(ShellHarnessTest):
    CONFIG = {'library': {'documents': True, 'paperlessUrl': edit.BASE}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Documents.qml', 'Library.qml', 'Jellyfin.qml', 'DjMusic.qml', 'Vikunja.qml')
    SHELL = SHELL

    def run_once(self):
        # All 20 wait; 3 and 4 are policies, the rest invoices
        documents = [edit.document(id, f'Documento {id}', edit.NORTHWIND, edit.POLICY if id in (3, 4) else edit.INVOICE, [edit.INBOX]) for id in range(20, 0, -1)]
        (self.home / 'paper.json').write_text(json.dumps({'documents': documents, 'choices': edit.CHOICES}))
        only = edit.document(1, 'Documento 1', edit.NORTHWIND, None, [])
        (self.home / 'one.json').write_text(json.dumps({'documents': [only], 'choices': edit.CHOICES}))
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'python3').write_text(edit.STAND_IN.replace('PYTHON', sys.executable).replace('HOME', str(self.home)))
        (bin_dir / 'notify-send').write_text('#!/bin/sh\n')  # A refusal's, never the desktop's
        for name in ('python3', 'notify-send'):
            (bin_dir / name).chmod(0o755)
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('HOME/', f'{self.home}/'))
        with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = [json.loads(line) for line in (self.home / 'log').read_text().splitlines()]

    def test_a_list_from_before_a_save_on_its_way_waits_for_it(self):
        self.assertEqual(self.values['saving'], [['loading', None, None, 1]] * 2, 'as it is saved, and as the list comes')
        self.assertEqual(self.values['saved'], ['ready', 1, 1, 1])

    def test_a_list_from_before_a_save_that_ended_first_never_shows_its_counts(self):
        self.assertEqual(self.values['saved before'], [['ready', 19, 19, 1]])

    def test_a_list_from_before_a_refused_save_comes_as_it_was(self):
        self.assertEqual(self.values['refused'], [['loading', None, None, 0]] * 2 + [['ready', 1, 1, 1]])

    def test_reviewed_leaves_the_list_on_its_way_as_it_comes(self):
        self.assertEqual(self.values['reviewed'], [['ready', 18, 18, 1]])
        self.assertEqual(self.asked.count(['document-list', '1', '2', '']), 1, 'and it is asked for once')

    def test_a_title_saved_leaves_the_list_on_its_way_as_it_comes(self):
        self.assertEqual(self.values['title'], ['Otro', [['ready', 18, 18, 1]]])
        self.assertEqual(self.asked.count(['document-list', '1', '2', '4']), 1, 'and it is asked for once')

    def test_the_company_to_pick_from_counts_an_edit_before_the_list_comes(self):
        self.assertEqual(self.values['company'], [20, 19, 19], 'before, saved with the list still on its way, and as it comes')

    def test_the_only_company_comes_back_as_its_only_documents_edit_is_refused(self):
        self.assertEqual(self.values['only company'], [0, 1, 0, 1], 'no types; before, at once, and refused')

    def test_a_refusal_of_a_reviewed_forgotten_with_its_paperless_adds_nothing(self):
        self.assertEqual(self.values['forgotten'], [17, 0, 18, 18], 'reviewed, another Paperless, this one again, and refused')

    def test_an_answer_from_before_reviewed_leaves_it_out_of_the_count_though_it_isnt_shown(self):
        self.assertEqual(self.values['to review'], [19, 18, 18, 18], 'before, at once, as the answer comes, and once written')


if __name__ == '__main__':
    import unittest
    unittest.main()
