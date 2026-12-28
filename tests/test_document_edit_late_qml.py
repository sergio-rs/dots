#!/usr/bin/env python3
"""Answers asked for before a document's edit that come after it (services/Documents.qml, services/DocumentDraft.qml), in
isolated, offscreen Quickshell with its clock held still, against test_document_edit_qml.py's stand-in for library.py: a
page, a list and a search from before an edit show it, and from after it what Paperless says; a new tag whose save was
written but not read back has Paperless's number once its page is read again, so taking it off takes it off; a list from
before two edits shows the first, whether the second is on its way or was refused; and one from before an edit leaves the
counts that changed.

Run with: python3 tests/run.py document_edit_late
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
    function save(change) { change(Documents.page.value); DocumentDraft.save(Documents.page.value); }
    function title(words) { harness.save(doc => DocumentDraft.set(doc, "title", words)); }
    function tag(name) { harness.save(doc => DocumentDraft.toggle(doc, DocumentDraft.read(doc).tags.find(tag => tag.name === name) ?? {id: 0, name: name})); }
    function tags() { return DocumentDraft.read(Documents.page.value).tags; }
    property var titles: [] // Those document 9 has had in the list since watch, as each answer came
    function note() {
        const title = Documents.all.value?.find(doc => doc.id === 9)?.title;
        if (title && title !== harness.titles[harness.titles.length - 1])
            harness.titles.push(title);
    }
    function watch() { harness.titles = []; harness.note(); }
    Connections {
        target: Documents.all
        function onValueChanged() { harness.note(); }
    }
    function shown() { return {page: Documents.page.value.title, list: harness.titles, search: Documents.found.map(doc => doc.title)}; }
    function counts() { return [Documents.all.value.length, Documents.allCount, Documents.correspondents.find(kind => kind.id === 9)?.count]; }
    readonly property bool quiet: Library.pendingActions.length === 0 && !Documents.listing && !Documents.editing && Documents.page.status === "ready"
    property var log: []
    readonly property var steps: [
        [() => ForkConfig.ready && Documents.waiting.length > 0, () => { Documents.list(0, 0); Documents.openPage(9); }],

        // Its page, a list and a search asked for as the save is on its way, and answered after it
        [() => harness.quiet && Documents.all.has, () => harness.run("touch no-read-back hold-document-edit hold-document-page hold-document-list hold-document-search")],
        [() => harness.waited > 3, () => {
            DocumentDraft.set(Documents.page.value, "title", "Hogar nuevo");
            harness.tag("2027");
            Documents.closePage();
            Documents.openPage(9);
            Documents.ask(1);
            Documents.search("hogar");
        }],
        [() => harness.waited > 8, () => harness.run("rm hold-document-edit")],
        [() => harness.waited > 3 && !Documents.editing, () => { harness.watch(); harness.run("rm hold-document-page hold-document-list hold-document-search"); }],
        [() => harness.waited > 5 && harness.quiet, () => {
            harness.say("asked before", harness.shown());
            harness.log = [harness.tags()];
            harness.tag("2027");
        }],
        [() => harness.waited > 5 && harness.quiet, () => { harness.say("page on its way", [...harness.log, harness.tags()]); harness.tag("2028"); }],

        // Its page open: asked for again as the answer comes
        [() => harness.waited > 5 && harness.quiet, () => { harness.log = [harness.tags()]; harness.tag("2028"); }],
        [() => harness.waited > 5 && harness.quiet, () => {
            harness.say("page open", [...harness.log, harness.tags()]);
            harness.run("rm no-read-back; sed -i 's/Hogar nuevo/Hogar de luego/' paper.json"); // Changed in Paperless since
        }],
        [() => harness.waited > 3, () => { Documents.openPage(9); Documents.search(""); Documents.search("hogar"); Documents.ask(1); harness.watch(); }],
        [() => harness.waited > 8 && harness.quiet, () => {
            harness.say("asked after", harness.shown());
            harness.run("touch hold-document-list");
        }],

        // A list asked for before the first edit, answered during the second
        [() => harness.waited > 3 && harness.quiet, () => Documents.ask(1)],
        [() => harness.waited > 3, () => harness.title("First")],
        [() => harness.waited > 3 && !Documents.editing, () => harness.run("touch hold-document-edit")],
        [() => harness.waited > 3, () => { harness.save(doc => DocumentDraft.set(doc, "type", null)); harness.watch(); harness.run("rm hold-document-list"); }],
        [() => harness.waited > 5 && !Documents.listing, () => { harness.say("during another edit", harness.titles); harness.run("rm hold-document-edit"); }],
        [() => harness.waited > 5 && harness.quiet, () => harness.run("touch hold-document-list")],

        // And after the second was refused: the list is asked for again as that comes, so each title it shows is kept
        [() => harness.waited > 3 && harness.quiet, () => Documents.ask(1)],
        [() => harness.waited > 3, () => harness.title("Second")],
        [() => harness.waited > 3 && !Documents.editing, () => harness.title("No")],
        [() => harness.waited > 3 && !Documents.editing, () => { harness.watch(); harness.run("rm hold-document-list"); }],
        [() => harness.waited > 5 && harness.quiet, () => { harness.say("after a refused one", harness.titles); DocumentDraft.cancel(9); Documents.list(0, 9); }],

        // Out of what the list is narrowed to, and a list from before that
        [() => harness.waited > 3 && harness.quiet && Documents.all.value.length === 1, () => harness.run("touch hold-document-list hold-document-edit")],
        [() => harness.waited > 3, () => Documents.ask(1)],
        [() => harness.waited > 3, () => {
            harness.log = [harness.counts()];
            harness.save(doc => DocumentDraft.set(doc, "correspondent", null));
            harness.log.push(harness.counts());
            harness.run("rm hold-document-list");
        }],
        [() => harness.waited > 5 && !Documents.listing, () => { harness.log.push(harness.counts()); harness.run("rm hold-document-edit"); }],
        [() => harness.waited > 5 && harness.quiet, () => {
            harness.say("counts", [...harness.log, harness.counts()]);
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


class DocumentEditLateTest(ShellHarnessTest):
    CONFIG = {'library': {'documents': True, 'paperlessUrl': edit.BASE}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Documents.qml', 'Library.qml', 'Jellyfin.qml', 'DjMusic.qml', 'Vikunja.qml')
    SHELL = SHELL

    def run_once(self):
        (self.home / 'paper.json').write_text(json.dumps({'documents': edit.DOCUMENTS, 'choices': edit.CHOICES}))
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'python3').write_text(edit.STAND_IN.replace('PYTHON', sys.executable).replace('HOME', str(self.home)))
        (bin_dir / 'python3').chmod(0o755)
        for name in ('Documents.qml', 'DocumentDraft.qml'):  # A clock held still: what came first isn't its to say
            service = self.config / 'services' / name
            service.write_text(service.read_text().replace('Date.now()', '1e12'))
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('HOME/', f'{self.home}/'))
        with mock.patch.dict(os.environ, {'PATH': f'{bin_dir}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.edits = [json.loads(line)[1] for line in (self.home / 'edits').read_text().splitlines()]

    def assert_put_on_and_taken_off(self, key, name, edits):
        on, off = self.values[key]
        new = next(tag for tag in on if tag['name'] == name)
        self.assertGreater(new['id'], 0, "Paperless's number, not the draft's")
        self.assertEqual([(edit['addTags'], edit['removeTags']) for edit in edits], [([{'name': name}], []), ([], [new['id']])])
        self.assertEqual(off, [tag for tag in on if tag != new])

    def test_what_was_asked_for_before_an_edit_was_written_shows_it(self):
        self.assertEqual(self.values['asked before'], {'page': 'Hogar nuevo', 'list': ['Hogar nuevo'], 'search': ['Hogar nuevo']})

    def test_what_was_asked_for_after_an_edit_was_written_shows_what_paperless_says(self):
        self.assertEqual(self.values['asked after'], {'page': 'Hogar de luego', 'list': ['Hogar nuevo', 'Hogar de luego'], 'search': ['Hogar de luego']})

    def test_a_new_tag_not_read_back_comes_off_though_its_page_was_on_its_way(self):
        self.assert_put_on_and_taken_off('page on its way', '2027', self.edits[:2])

    def test_a_new_tag_not_read_back_comes_off_from_its_open_page(self):
        self.assert_put_on_and_taken_off('page open', '2028', self.edits[2:4])

    def test_a_list_from_before_two_edits_shows_the_first_during_the_second(self):
        self.assertEqual(self.values['during another edit'], ['First'])

    def test_a_list_from_before_two_edits_shows_the_first_once_the_second_is_refused(self):
        self.assertEqual(self.values['after a refused one'], ['Second'])

    def test_a_list_from_before_an_edit_leaves_the_counts_it_changed(self):
        self.assertEqual(self.values['counts'], [[1, 1, 1], [0, 0, 0], [0, 0, 0], [0, 0, 0]], 'before, at once, as the list comes, and counted again')


if __name__ == '__main__':
    import unittest
    unittest.main()
