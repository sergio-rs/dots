#!/usr/bin/env python3
"""Documents' search and writes in its service (services/Documents.qml), against a stand-in library.py, in isolated,
offscreen Quickshell: a search asks library.py once the typing rests, the one before it stopped, and the same words again
ask nothing; a search answered late for words since changed is dropped, Reviewed takes a document out of the
inbox at once and puts it back when it doesn't go through, and each file sent shows its steps in `adding`, one that ends
added refreshing the lists.

Run with: python3 tests/run.py document_writes
"""
import json
import os

from shell_harness import ShellHarnessTest
from test_documents_service_qml import BASE, KEPT, document

SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({waiting: [], adding: []})
    property int step: 0
    readonly property var documents: Documents
    Connections {
        target: Documents
        function onWaitingChanged() {
            harnessRoot.seen.waiting.push(Documents.waiting.map(doc => doc.id));
        }
        function onAddingChanged() {
            const now = Documents.adding.map(entry => `${entry.name} ${entry.step}`).join(", ");
            if (harnessRoot.seen.adding[harnessRoot.seen.adding.length - 1] !== now)
                harnessRoot.seen.adding.push(now);
        }
    }
    StepTimer {
        interval: 700
        running: true
        onFired: {
            const s = harnessRoot.seen;
            switch (harnessRoot.step++) {
            case 0:
                s.keptWaiting = Documents.waiting.map(doc => doc.id);
                Documents.search("luz");
                s.searching = Documents.searchState;
                Documents.reviewed(9);
                s.reviewedAtOnce = {waiting: Documents.waiting.map(doc => doc.id), count: Documents.waitingCount};
                for (const name of ["factura.pdf", "duplicado.pdf", "roto.pdf"])
                    Documents.add(`/home/user/Downloads/${name}`);
                break;
            case 1: // Luz's answer is still out, and comes whole after póliza's
                Documents.search("póliza");
                break;
            case 3:
                s.query = Documents.query;
                s.searchState = Documents.searchState;
                s.found = Documents.found.map(doc => [doc.title, doc.highlights]);
                s.foundCount = Documents.foundCount;
                Documents.search("caído");
                break;
            case 5:
                s.failedSearch = [Documents.searchState, Documents.found.length];
                s.waitingCount = Documents.waitingCount;
                s.ended = Documents.adding;
                for (const words of ["f", "fa", "fac", "fact"]) // Typed quickly: a search at every key
                    Documents.search(words);
                break;
            case 6:
                s.typed = [Documents.searchState, Documents.found.map(doc => doc.title)];
                Documents.search("fact"); // The same words again, as a space typed and trimmed leaves them
                s.again = [Documents.searchState, Documents.found.map(doc => doc.title)];
                break;
            case 7:
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

POLICY = dict(document(4, 'Póliza del hogar', 'Contoso Insurance'), highlights='la póliza del hogar cubre')
DUPLICATE = 'Not consuming duplicado.pdf: It is a duplicate of Factura de la luz (#9).'

# Answers by command, slowly where a step or a late answer is what's tested, and writes down how it was called
FAKE = '''#!/usr/bin/env python3
import json, sys, time
with open(LOG, 'a') as log:
    log.write(' '.join(sys.argv[1:]) + '\\n')
def say(answer):
    print(json.dumps(answer), flush=True)
command = sys.argv[1]
if command == 'documents':  # Gone, as for Reviewed: only its undoing puts the document back
    say({'state': 'unreachable', 'error': 'no answer from docs.example'})
elif command == 'document-search':
    words = sys.argv[3]
    if words == 'luz':
        time.sleep(1.5)
    if words == 'caído':  # A failure names no words
        say({'state': 'unreachable', 'error': 'no answer from docs.example'})
        sys.exit()
    say({'state': 'ok', 'error': '', 'query': words, 'documents': [] if words == 'luz' else [POLICY], 'count': 0 if words == 'luz' else 1})
elif command == 'document-reviewed':
    say({'state': 'unreachable', 'error': 'no answer from docs.example'})
elif command == 'document-add':
    name = sys.argv[3].split('/')[-1]
    say({'step': 'uploading'})
    time.sleep(0.4)
    say({'step': 'reading'})
    time.sleep(0.4)
    if name == 'factura.pdf':
        say({'state': 'ok', 'error': '', 'step': 'added', 'id': 42})
    elif name == 'duplicado.pdf':
        say({'state': 'ok', 'error': '', 'step': 'refused', 'reason': DUPLICATE})
    else:
        sys.exit(1)  # Ended with no answer
'''


class DocumentWritesServiceTest(ShellHarnessTest):
    SHELL = SHELL
    CONFIG = {'library': {'documents': True, 'paperlessUrl': BASE}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Documents.qml', 'Library.qml', 'Jellyfin.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        kept = self.home / 'cache/quickshell/media/library'
        kept.mkdir(parents=True)
        (kept / 'documents.json').write_text(json.dumps(KEPT))
        log = self.home / 'library.log'
        fake = FAKE.replace('LOG', repr(str(log))).replace('KEPT', repr(KEPT)).replace('POLICY', repr(POLICY)).replace('DUPLICATE', repr(DUPLICATE))
        (self.config / 'scripts/homeserver/library.py').write_text(fake)
        # The refusal's notification goes to a stand-in, never the desktop's.
        bin = self.home / 'bin'
        bin.mkdir()
        (bin / 'notify-send').write_text(f'#!/bin/sh\necho "$@" >> {self.home / "notified"}\n')
        (bin / 'notify-send').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{bin}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.seen = json.loads(self.run_harness()['seen'])
        self.notified = (self.home / 'notified').read_text()
        self.calls = log.read_text().splitlines()

    def test_a_late_answer_for_words_since_changed_is_dropped(self):
        self.assertEqual(self.seen['searching'], 'searching')
        self.assertEqual((self.seen['query'], self.seen['searchState'], self.seen['foundCount']), ('póliza', 'ok', 1))
        self.assertEqual(self.seen['found'], [['Póliza del hogar', 'la póliza del hogar cubre']])
        self.assertIn(f'document-search {BASE} luz', self.calls)

    def test_typing_asks_once_the_typing_rests_and_the_same_words_again_ask_nothing(self):
        searches = [call for call in self.calls if call.startswith(f'document-search {BASE} f')]
        self.assertEqual(searches, [f'document-search {BASE} fact'], 'only the last words, once')
        self.assertEqual(self.seen['typed'], ['ok', ['Póliza del hogar']])
        self.assertEqual(self.seen['again'], self.seen['typed'], 'what came stays, with nothing asked')

    def test_a_failed_search_says_so(self):
        self.assertEqual(self.seen['failedSearch'], ['unreachable', 0])

    def test_reviewed_leaves_the_inbox_at_once_and_comes_back_when_it_fails(self):
        self.assertEqual(self.seen['keptWaiting'], [9])
        self.assertEqual(self.seen['reviewedAtOnce'], {'waiting': [], 'count': 0})
        self.assertEqual(self.seen['waiting'][-2:], [[], [9]], 'out, then back where it was')
        self.assertEqual(self.seen['waitingCount'], 1)
        self.assertIn(f'document-reviewed {BASE} 9', self.calls)
        self.assertIn('no answer from docs.example', self.notified)

    def test_each_file_shows_its_steps_and_one_added_refreshes_the_lists(self):
        steps = [line.split(', ') for line in self.seen['adding']]
        for i, name in enumerate(['factura.pdf', 'duplicado.pdf', 'roto.pdf']):
            seen = list(dict.fromkeys(line[i] for line in steps if len(line) > i))
            ending = {'factura.pdf': 'added', 'duplicado.pdf': 'refused', 'roto.pdf': 'failed'}[name]
            self.assertEqual(seen, [f'{name} uploading', f'{name} reading', f'{name} {ending}'], name)
        ended = {entry['name']: (entry['step'], entry['reason'], entry['id']) for entry in self.seen['ended']}
        self.assertEqual(ended, {'factura.pdf': ('added', '', 42), 'duplicado.pdf': ('refused', DUPLICATE, 0),
                                 'roto.pdf': ('failed', 'library.py gave no answer', 0)})
        self.assertEqual([entry['key'] for entry in self.seen['ended']], [1, 2, 3], 'in the order they went')
        self.assertEqual(sorted(call for call in self.calls if call.startswith('document-add')),
                         [f'document-add {BASE} /home/user/Downloads/{name}' for name in ('duplicado.pdf', 'factura.pdf', 'roto.pdf')])
        refreshes = [i for i, call in enumerate(self.calls) if call == f'documents {BASE}']
        self.assertEqual(refreshes[0], 0, 'the one as it starts, the module on')
        self.assertEqual(len(refreshes), 4, 'then after the failed Reviewed, the file added and the one that failed as Paperless '
                                            'read it (it may have added it); none for the one refused')


if __name__ == '__main__':
    import unittest
    unittest.main()
