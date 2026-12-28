#!/usr/bin/env python3
"""What an edit leaves in the lists of services/Documents.qml, in isolated, offscreen Quickshell, against
test_document_edit_qml.py's stand-in for library.py, with 60 invented documents in pages of 25: one that leaves the list
as it is narrowed makes no other be skipped by the next page, and Reviewed pressed while a save is on its way still takes
the document out of the inbox, in its page too, counted once.

Run with: python3 tests/run.py document_edit_lists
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

ShellRoot {
    id: harness
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function run(command) { Quickshell.execDetached(["sh", "-c", "cd HOME/ && " + command]); }
    function ids() { return Documents.all.value.map(doc => doc.id); }
    function inbox() { const page = Documents.page.value; return [page.inbox, page.tags, Documents.waiting.length, Documents.waitingCount]; }
    readonly property bool quiet: Library.pendingActions.length === 0 && !Documents.listing && !Documents.editing && Documents.reviewing.length === 0
    property var log: []
    readonly property var steps: [
        [() => ForkConfig.ready && Documents.waiting.length > 0, () => Documents.list(2, 0)],
        [() => harness.quiet && Documents.all.has, () => Documents.moreList()],
        [() => harness.quiet && Documents.allPage === 2, () => { harness.log = [harness.ids().length]; Documents.openPage(55); }],
        [() => Documents.page.has, () => {
            DocumentDraft.set(Documents.page.value, "type", null);
            DocumentDraft.save(Documents.page.value);
            harness.log.push(harness.ids().length);
        }],
        [() => harness.waited > 5 && harness.quiet, () => Documents.moreList()],
        [() => harness.waited > 3 && harness.quiet, () => { if (Documents.allMore) Documents.moreList(); }],
        [() => harness.waited > 3 && harness.quiet, () => {
            harness.say("pages", [...harness.log, harness.ids()]);
            Documents.openPage(60);
            harness.run("touch hold-document-edit");
        }],
        [() => harness.waited > 3 && Documents.page.has, () => {
            harness.log = [harness.inbox()];
            DocumentDraft.toggle(Documents.page.value, {id: 3, name: "Coche"});
            DocumentDraft.save(Documents.page.value);
            Documents.reviewed(60);
            harness.log.push(harness.inbox());
            harness.run("touch hold-document-reviewed; rm hold-document-edit");
        }],
        [() => harness.waited > 5 && !Documents.editing, () => { harness.log.push(harness.inbox()); harness.run("rm hold-document-reviewed"); }],
        [() => harness.waited > 8 && harness.quiet, () => {
            harness.say("reviewed", [...harness.log, harness.inbox()]);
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
        }
    }
}
'''


class DocumentEditListsTest(ShellHarnessTest):
    CONFIG = {'library': {'documents': True, 'paperlessUrl': edit.BASE}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Documents.qml', 'Library.qml', 'Jellyfin.qml', 'DjMusic.qml', 'Vikunja.qml')
    SHELL = SHELL

    def run_once(self):
        documents = [dict(edit.document(id, f'Documento {id}', edit.NORTHWIND, edit.INVOICE, [edit.INBOX, edit.HOME] if id == 60 else [edit.HOME]),
                          added=f'2026-12-01T10:{id - 1:02d}:00+01:00') for id in range(60, 0, -1)]
        (self.home / 'paper.json').write_text(json.dumps({'documents': documents, 'choices': edit.CHOICES}))
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'python3').write_text(edit.STAND_IN.replace('PYTHON', sys.executable).replace('HOME', str(self.home)))
        (bin_dir / 'python3').chmod(0o755)
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('HOME/', f'{self.home}/'))
        with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_a_document_that_leaves_the_list_makes_no_other_be_skipped(self):
        held, left, ids = self.values['pages']
        self.assertEqual((held, left), (50, 49))
        self.assertEqual(ids, [id for id in range(60, 0, -1) if id != 55])

    def test_reviewed_as_a_save_is_on_its_way_shows_in_the_page_and_counts_once(self):
        before, *after = self.values['reviewed']
        self.assertEqual(before, [True, ['Inbox', 'Hogar'], 1, 1])
        self.assertEqual(after, [[False, ['Hogar', 'Coche'], 0, 0]] * 3, 'at once, as the edit is written, and once both are')


if __name__ == '__main__':
    import unittest
    unittest.main()
