#!/usr/bin/env python3
"""Documents' service (services/Documents.qml) against a stand-in library.py, in isolated, offscreen Quickshell: the
last good answer library.py kept shows as the shell starts, asking nothing while the module is off; the module on, it
asks `library.py documents` with Paperless's address at once and shows its answer (one that changes nothing changes
nothing), then again on its own timer, never under the fixture; and a refused token says so and leaves what shows.

Run with: python3 tests/run.py documents_service
"""
import json

from shell_harness import ShellHarnessTest

BASE = 'https://docs.example'

SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    property int latestChanges: 0
    Connections {
        target: Documents
        function onLatestChanged() {
            harnessRoot.latestChanges++;
        }
    }
    readonly property var documents: Documents // Made as the shell starts, as the tab would be, so its kept answer is in before the timer
    function shown() {
        return {state: Documents.state, inboxTags: Documents.inboxTags, waiting: Documents.waiting.map(doc => doc.title),
            waitingCount: Documents.waitingCount, latest: Documents.latest.map(doc => doc.title), count: Documents.count};
    }
    StepTimer {
        interval: 700
        running: true
        onFired: {
            const s = harnessRoot.seen;
            switch (harnessRoot.step++) {
            case 0: // The module off
                s.kept = harnessRoot.shown();
                s.keptFetchedAt = Documents.fetchedAt;
                harnessRoot.latestChanges = 0;
                ForkConfig.options.library.documents = true; // Asks at once, on its own
                break;
            case 1:
                s.fresh = harnessRoot.shown();
                s.freshChanges = harnessRoot.latestChanges;
                Documents.refresh();
                break;
            case 2:
                s.sameChanges = harnessRoot.latestChanges;
                Documents.refresh();
                break;
            case 3:
                s.refused = harnessRoot.shown();
                s.refusedError = Documents.error;
                Documents.every = 300; // Its timer, sooner than the test's next step
                break;
            case 4:
                s.onItsTimer = harnessRoot.shown();
                Fixture.active = true;
                s.fixtureFrom = Documents.fetchedAt;
                break;
            case 5:
                s.fixtureFetched = Documents.fetchedAt !== s.fixtureFrom;
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

# Answers its nth run with ANSWERS[n - 1] (the last for any after), and writes down how it was called
FAKE = '''#!/usr/bin/env python3
import json, sys
answers = ANSWERS
with open(LOG, 'a') as log:
    log.write(' '.join(sys.argv[1:]) + '\\n')
with open(LOG) as log:
    runs = len(log.read().splitlines())
print(json.dumps(answers[min(runs, len(answers)) - 1]))
'''


def document(id, title, correspondent='Northwind Energy'):
    return {'id': id, 'title': title, 'correspondent': correspondent, 'type': 'Factura', 'created': '2026-12-01',
            'added': f'2026-12-{id:02d}T10:00:00+01:00', 'cover': '', 'url': f'{BASE}/documents/{id}/details'}


KEPT = {'state': 'ok', 'error': '', 'inboxTags': [3], 'waiting': [document(9, 'Factura de la luz')], 'waitingCount': 1,
        'latest': [document(9, 'Factura de la luz'), document(4, 'Póliza del hogar', 'Contoso Insurance')], 'count': 2}
FRESH = {'state': 'ok', 'error': '', 'inboxTags': [3], 'waiting': [document(11, 'Nómina de noviembre'), document(9, 'Factura de la luz')],
         'waitingCount': 2, 'latest': [document(11, 'Nómina de noviembre'), document(4, 'Póliza del hogar', 'Contoso Insurance')], 'count': 3}
REFUSED = {'state': 'rejected', 'error': 'the server refused the token (401)'}


class DocumentsServiceTest(ShellHarnessTest):
    SHELL = SHELL
    CONFIG = {'library': {'documents': False, 'paperlessUrl': BASE}}  # Turned on by the harness
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Documents.qml',)

    def run_once(self):
        kept = self.home / 'cache/quickshell/media/library'
        kept.mkdir(parents=True)
        (kept / 'documents.json').write_text(json.dumps(KEPT))
        log = self.home / 'library.log'
        self.script = self.config / 'scripts/homeserver/library.py'
        self.script.write_text(FAKE.replace('ANSWERS', repr([FRESH, FRESH, REFUSED, FRESH])).replace('LOG', repr(str(log))))
        self.seen = json.loads(self.run_harness()['seen'])
        self.calls = log.read_text().splitlines()

    def test_the_kept_answer_shows_as_the_shell_starts(self):
        self.assertEqual(self.seen['kept'], {'state': 'ok', 'inboxTags': [3], 'waiting': ['Factura de la luz'], 'waitingCount': 1,
                                             'latest': ['Factura de la luz', 'Póliza del hogar'], 'count': 2})
        self.assertEqual(self.seen['keptFetchedAt'], 0, 'still stale, so the next refreshStale fetches it again')

    def test_nothing_is_asked_while_the_module_is_off_and_the_module_on_asks_at_once(self):
        self.assertEqual(self.seen['kept']['state'], 'ok', 'what was kept, nothing fetched')
        self.assertEqual(self.calls[0], f'documents {BASE}')
        self.assertEqual(self.seen['freshChanges'], 1, 'the module on asked, with no refresh called')

    def test_it_asks_again_on_its_own_timer_and_never_under_the_fixture(self):
        self.assertEqual(self.seen['onItsTimer'], self.seen['fresh'], 'the answer after the refused one, asked by the timer')
        self.assertFalse(self.seen['fixtureFetched'])
        self.assertTrue(all(call == f'documents {BASE}' for call in self.calls))

    def test_a_refresh_asks_paperless_and_shows_its_answer(self):
        self.assertEqual(self.calls[0], f'documents {BASE}')
        self.assertEqual(self.seen['fresh'], {'state': 'ok', 'inboxTags': [3], 'waiting': ['Nómina de noviembre', 'Factura de la luz'],
                                              'waitingCount': 2, 'latest': ['Nómina de noviembre', 'Póliza del hogar'], 'count': 3})
        self.assertEqual(self.seen['freshChanges'], 1)
        self.assertEqual(self.seen['sameChanges'], 1, 'an answer that changes nothing leaves the lists as they are')

    def test_a_refused_token_says_so_and_leaves_what_shows(self):
        self.assertEqual(self.seen['refused'], dict(self.seen['fresh'], state='rejected'))
        self.assertEqual(self.seen['refusedError'], 'the server refused the token (401)')


if __name__ == '__main__':
    import unittest
    unittest.main()
