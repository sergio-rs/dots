#!/usr/bin/env python3
"""The library's service (services/Library.qml) against a stand-in library.py, in isolated, offscreen Quickshell: the
last good answer library.py kept shows as the shell starts, a list shows while its run still fetches covers and takes
each as it comes without its rows being made again, a fresh answer changes only what changed (one that
changes nothing changes nothing), a menu's write shows at once and is taken back when the server refuses it, and
Watch's Recently added takes its next page once, after what it holds, and keeps it across a refresh.

Run with: python3 tests/run.py library_service
"""
import json
import os
import unittest
from pathlib import Path

from shell_harness import ShellHarnessTest

SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int seriesChanges: 0
    property int step: 0
    Connections {
        target: Library
        function onSeriesChanged() {
            harnessRoot.seriesChanges++;
        }
    }
    StepTimer {
        interval: 700
        running: true
        onFired: {
            const s = harnessRoot.seen;
            switch (harnessRoot.step++) {
            case 0:
                s.keptTitles = Library.series.map(item => item.title);
                s.keptState = [Library.read.status, Library.read.stale, Library.read.updatedAt];
                s.keptLater = Library.later;
                s.keptFetchedAt = Library.readFetchedAt;
                harnessRoot.seriesChanges = 0;
                Library.refreshRead();
                break;
            case 1:
                s.freshTitles = Library.series.map(item => item.title);
                s.freshChanges = harnessRoot.seriesChanges;
                Library.refreshRead();
                break;
            case 2:
                s.sameChanges = harnessRoot.seriesChanges;
                Library.book("later", 3);
                s.laterAtOnce = Library.later.includes(3);
                Library.book("off-deck", 1);
                s.offDeckAtOnce = Library.continueReading.map(item => item.seriesId);
                break;
            case 3:
            case 4:
                break;
            case 5:
                s.laterRefused = Library.later.includes(3);
                s.deckRefused = Library.continueReading.map(item => item.seriesId);
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

FAKE = '''#!/usr/bin/env python3
import json, sys
answers = ANSWERS
command = sys.argv[1]
with open(LOG, 'a') as log:
    log.write(' '.join(sys.argv[1:]) + '\\n')
if command in ('book', 'video', 'request'):
    print(json.dumps({'state': 'rejected', 'error': 'refused'}))
else:
    print(json.dumps(answers.get(command, {'state': 'unreachable', 'error': 'no'})))
'''


def item(id, title):
    return {'seriesId': id, 'libraryId': 1, 'title': title, 'subtitle': 'Manga', 'cover': '', 'progress': 0,
            'url': f'https://kavita.example/s/{id}'}


KEPT = {'state': 'ok', 'error': '', 'at': 1798000000000, 'continue': [item(1, 'Bleach')], 'libraries': [{'id': 1, 'name': 'Manga'}],
        'series': [item(1, 'Bleach'), item(2, 'Dune'), item(3, 'Monster')]}
FRESH = dict(KEPT, series=[item(1, 'Bleach'), item(2, 'Dune Messiah'), item(3, 'Monster')])
SHELVES = {'state': 'ok', 'error': '', 'collections': [], 'later': [2]}


LATE_SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    property int rowsMade: 0
    property var history: [] // The series' covers at each change of the list
    Connections {
        target: Library
        function onSeriesChanged() {
            harnessRoot.history.push(Library.series.map(item => item.cover));
            if (harnessRoot.history.length === 1)
                Qt.callLater(Library.refreshRead); // Asked again while its covers are still coming
        }
    }
    function rows() {
        const covers = [];
        for (let i = 0; i < rows.count; i++)
            covers.push(rows.itemAt(i).modelData.cover);
        return covers;
    }
    Item {
        Repeater { // Rows as the views have them: keyed by the series
            id: rows
            model: ScriptModel {
                values: Library.series
                objectProp: "seriesId"
            }
            delegate: Item {
                required property var modelData
                Component.onCompleted: harnessRoot.rowsMade++
            }
        }
    }
    StepTimer {
        interval: 100
        running: true
        onFired: {
            const s = harnessRoot.seen;
            if (harnessRoot.step === 0) {
                Library.refreshRead();
                Library.refreshShelves();
                harnessRoot.step = 1;
            } else if (harnessRoot.step === 1 && Library.series.length > 0 && Library.series[2].cover.length > 0 && Library.collections.length > 0 && Library.collections[0].cover.length > 0) {
                s.history = harnessRoot.history;
                s.deckCovers = Library.continueReading.map(item => item.cover);
                s.collectionCovers = Library.collections.map(item => item.cover);
                s.rowCovers = harnessRoot.rows();
                s.rowsMade = harnessRoot.rowsMade;
                s.state = Library.read.status;
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

# The list at once, then the covers a batch at a time, as library.py's read and shelves do.
LATE_FAKE = '''#!/usr/bin/env python3
import json, sys, time
answers = ANSWERS
with open(LOG, 'a') as log:
    log.write(sys.argv[1] + '\\n')
for line in answers.get(sys.argv[1], [{'state': 'unreachable', 'error': 'no'}]):
    print(json.dumps(line), flush=True)
    time.sleep(0.6)
'''


class LateCoversTest(ShellHarnessTest):
    SHELL = LATE_SHELL
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        read = [KEPT, {'covers': {'1': '/covers/bleach'}}, {'covers': {'3': '/covers/monster'}}]
        shelves = [{'state': 'ok', 'error': '', 'collections': [{'id': 7, 'title': 'Shōnen', 'cover': '', 'seriesIds': [1]}], 'later': []},
                   {'covers': {'7': '/covers/shonen'}}]
        script = self.config / 'scripts/homeserver/library.py'
        log = self.home / 'library.log'
        script.write_text(LATE_FAKE.replace('ANSWERS', repr({'read': read, 'shelves': shelves})).replace('LOG', repr(str(log))))
        self.seen = json.loads(self.run_harness()['seen'])
        self.log = log.read_text().split()

    def test_the_list_shows_before_its_covers_and_takes_them_a_batch_at_a_time(self):
        self.assertEqual(self.seen['history'], [['', '', ''], ['/covers/bleach', '', ''], ['/covers/bleach', '', '/covers/monster']])

    def test_a_refresh_asked_while_covers_come_starts_over_and_gets_them(self):
        self.assertEqual(self.log.count('read'), 2, 'the run still fetching covers gave way to the one asked for')

    def test_covers_that_come_later_reach_the_lists(self):
        self.assertEqual(self.seen['deckCovers'], ['/covers/bleach'], 'Continue reading has the same series')
        self.assertEqual(self.seen['collectionCovers'], ['/covers/shonen'])
        self.assertEqual(self.seen['state'], 'ready')

    def test_a_cover_reaches_its_row_without_the_rows_being_made_again(self):
        self.assertEqual(self.seen['rowCovers'], ['/covers/bleach', '', '/covers/monster'])
        self.assertEqual(self.seen['rowsMade'], 3, 'a row a series, made once')


class LibraryServiceTest(ShellHarnessTest):
    SHELL = SHELL
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        kept = self.home / 'cache/quickshell/media/library'
        kept.mkdir(parents=True)
        (kept / 'read.json').write_text(json.dumps(KEPT))
        (kept / 'shelves.json').write_text(json.dumps(SHELVES))
        log = self.home / 'library.log'
        script = self.config / 'scripts/homeserver/library.py'
        script.write_text(FAKE.replace('ANSWERS', repr({'read': FRESH, 'shelves': SHELVES})).replace('LOG', repr(str(log))))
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
        self.log = log.read_text().splitlines()

    def test_the_kept_answer_shows_as_the_shell_starts(self):
        self.assertEqual(self.seen['keptTitles'], ['Bleach', 'Dune', 'Monster'])
        self.assertEqual(self.seen['keptState'], ['ready', True, KEPT['at']], 'old until a fresh one comes, as old as it is')
        self.assertEqual(self.seen['keptLater'], [2])
        self.assertEqual(self.seen['keptFetchedAt'], 0, 'still stale, so opening the tab fetches it again')

    def test_a_fresh_answer_changes_only_what_changed(self):
        self.assertEqual(self.seen['freshTitles'], ['Bleach', 'Dune Messiah', 'Monster'])
        self.assertEqual(self.seen['freshChanges'], 1)
        self.assertEqual(self.seen['sameChanges'], 1, 'an answer that changes nothing leaves the list as it is')

    def test_a_write_shows_at_once_and_a_refusal_takes_it_back(self):
        self.assertTrue(self.seen['laterAtOnce'])
        self.assertEqual(self.seen['offDeckAtOnce'], [])
        self.assertFalse(self.seen['laterRefused'])
        self.assertEqual(self.seen['deckRefused'], [1])
        self.assertIn("That didn't go through", self.notified)
        self.assertIn('book  later 3', self.log)
        self.assertEqual(sorted(self.log[-2:]), ['read ', 'shelves '], "the refused write's refresh comes after it")


RACE_SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    readonly property var library: Library // Made as the shell starts, so its kept answer is in before the timer
    StepTimer {
        interval: 700
        running: true
        onFired: {
            const s = harnessRoot.seen;
            switch (harnessRoot.step++) {
            case 0:
                s.deckBefore = Library.continueReading.map(item => item.seriesId);
                break;
            case 1:
                Library.refreshRead();
                Library.book("off-deck", 1);
                s.deckAtOnce = Library.continueReading.map(item => item.seriesId);
                break;
            case 2:
                break;
            case 3:
                s.deckWhileWriting = Library.continueReading.map(item => item.seriesId);
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

SLOW = '''#!/usr/bin/env python3
import json, sys, time
answers = ANSWERS
command = sys.argv[1]
if command in ('book', 'video', 'request'):
    time.sleep(3)
    print(json.dumps({'state': 'ok', 'error': ''}))
else:
    time.sleep(0.3)
    print(json.dumps(answers.get(command, {'state': 'unreachable', 'error': 'no'})))
'''


class LibraryWriteRaceTest(ShellHarnessTest):
    SHELL = RACE_SHELL
    KEPT_SERVICES = LibraryServiceTest.KEPT_SERVICES

    def test_a_fetch_answering_while_a_write_runs_keeps_the_write_showing(self):
        kept = self.home / 'cache/quickshell/media/library'
        kept.mkdir(parents=True)
        (kept / 'read.json').write_text(json.dumps(KEPT))
        script = self.config / 'scripts/homeserver/library.py'
        script.write_text(SLOW.replace('ANSWERS', repr({'read': FRESH, 'shelves': SHELVES})))
        seen = json.loads(self.run_harness()['seen'])
        self.assertEqual(seen['deckBefore'], [1])
        self.assertEqual(seen['deckAtOnce'], [])
        self.assertEqual(seen['deckWhileWriting'], [], 'the read that started before the write answered while it ran')


LATEST_SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    readonly property var library: Library
    StepTimer {
        interval: 700
        running: true
        onFired: {
            const s = harnessRoot.seen;
            switch (harnessRoot.step++) {
            case 0:
                s.kept = Library.latest.map(item => item.title);
                s.keptMore = Library.moreLatestToCome;
                Library.moreLatest();
                Library.moreLatest();
                break;
            case 1:
                s.paged = Library.latest.map(item => item.title);
                s.pagedMore = Library.moreLatestToCome;
                Library.moreLatest();
                Library.refreshWatch();
                break;
            case 2:
                s.refreshed = Library.latest.map(item => item.title);
                s.refreshedNext = Library.latestNext;
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


def video(id, title, kind='Series'):
    return {'itemId': id, 'title': title, 'subtitle': '', 'cover': '', 'progress': 0, 'kind': kind,
            'url': f'https://jellyfin.example/{id}'}


def watched(latest, next, total):
    return {'state': 'ok', 'error': '', 'resume': [], 'nextUp': [], 'latest': latest, 'latestNext': next, 'latestTotal': total,
            'calendar': {'state': 'ok', 'error': '', 'items': []}, 'requests': {'state': 'ok', 'error': '', 'items': []}}


class LatestPagingTest(ShellHarnessTest):
    SHELL = LATEST_SHELL
    KEPT_SERVICES = LibraryServiceTest.KEPT_SERVICES

    def test_recently_added_takes_its_next_page_once_and_keeps_it_across_a_refresh(self):
        kept = self.home / 'cache/quickshell/media/library'
        kept.mkdir(parents=True)
        (kept / 'watch.json').write_text(json.dumps(watched([video('crown', 'The Crown'), video('film', 'Night Train', 'Movie')], [1, 1], [2, 2])))
        log = self.home / 'library.log'
        page = {'state': 'ok', 'error': '', 'items': [video('film', 'Night Train', 'Movie'), video('fargo', 'Fargo')], 'next': [2, 2], 'total': [2, 2]}
        fresh = watched([video('dune', 'Dune', 'Movie'), video('crown', 'The Crown')], [1, 1], [2, 3])
        script = self.config / 'scripts/homeserver/library.py'
        script.write_text(FAKE.replace('ANSWERS', repr({'latest': page, 'watch': fresh})).replace('LOG', repr(str(log))))
        seen = json.loads(self.run_harness()['seen'])
        self.assertEqual((seen['kept'], seen['keptMore']), (['The Crown', 'Night Train'], True))
        self.assertEqual((seen['paged'], seen['pagedMore']), (['The Crown', 'Night Train', 'Fargo'], False), 'after what it held, once each')
        self.assertEqual(seen['refreshed'], ['Dune', 'The Crown', 'Night Train', 'Fargo'], 'the refresh leads, the pages below stay')
        self.assertEqual(seen['refreshedNext'], [2, 3], 'a film came since, so the next page of films starts one later')
        asked = [line.split()[0] for line in log.read_text().splitlines()]
        self.assertEqual(asked.count('latest'), 1, 'asked once while on its way, and not past the end')
        self.assertIn('latest  1 1', log.read_text().splitlines(), 'from where each list left off')


# The search as a person types: each new search is asked while the last one's results still show.
SEARCH_SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    property int waits: 0
    property var shown: [] // What the list held at each of its changes since the last search was asked
    readonly property var words: ["dune", "dunes", "zzz", "down", "messiah", ""]
    function titles() {
        return Library.found.map(item => item.title);
    }
    function state() {
        return [Library.searched?.status, Library.searchPending];
    }
    Connections {
        target: Library
        function onFoundChanged() {
            harnessRoot.shown.push(harnessRoot.titles());
        }
    }
    StepTimer {
        interval: 500
        running: true
        // Each search is over before the next is asked, however slow the computer. After twenty seconds it goes on
        // without its answer, so the tests say what was there instead
        onFired: {
            if (Library.searchPending && ++harnessRoot.waits < 40)
                return;
            harnessRoot.waits = 0;
            const s = harnessRoot.seen;
            const at = harnessRoot.step++;
            if (at > 0)
                s[harnessRoot.words[at - 1]] = {shown: harnessRoot.shown, found: harnessRoot.titles(), state: harnessRoot.state()};
            if (at === harnessRoot.words.length) {
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            harnessRoot.shown = [];
            Library.search(harnessRoot.words[at]);
            s[harnessRoot.words[at] + " asked"] = {found: harnessRoot.titles(), state: harnessRoot.state()};
        }
    }
}
'''

# library.py's search, a second late: what it has for each of the words, nothing for others, and no server for "down"
LATE_SEARCH = '''#!/usr/bin/env python3
import json, sys, time
found = {'dune': ['Dune', 'Dune Messiah'], 'dunes': ['Dunes'], 'messiah': ['Dune Messiah']}
words = sys.argv[-1]
time.sleep(1)
if sys.argv[1] != 'search' or words == 'down':
    print(json.dumps({'state': 'unreachable', 'error': 'no'}))
else:
    print(json.dumps({'state': 'ok', 'error': '', 'words': words, 'videoTotal': 0, 'items': [
        {'title': title, 'subtitle': '', 'kind': 'book', 'seriesId': n, 'libraryId': 1, 'url': 'https://kavita.example/' + title}
        for n, title in enumerate(found.get(words, []))]}))
'''


class LibrarySearchTest(ShellHarnessTest):
    SHELL = SEARCH_SHELL
    KEPT_SERVICES = LibraryServiceTest.KEPT_SERVICES

    def run_once(self):
        (self.config / 'scripts/homeserver/library.py').write_text(LATE_SEARCH)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_a_first_search_waits_with_nothing_then_shows_what_it_found(self):
        self.assertEqual(self.seen['dune asked'], {'found': [], 'state': ['loading', True]}, 'pending from the first key')
        self.assertEqual(self.seen['dune'], {'shown': [['Dune', 'Dune Messiah']], 'found': ['Dune', 'Dune Messiah'], 'state': ['ready', False]})

    def test_the_last_results_stay_until_the_next_answer(self):
        self.assertEqual(self.seen['dunes asked'], {'found': ['Dune', 'Dune Messiah'], 'state': ['ready', True]})
        self.assertEqual(self.seen['dunes']['shown'], [['Dunes']], 'the list changed once, from the last answer to the new one: never empty between')
        self.assertEqual(self.seen['dunes']['state'], ['ready', False])

    def test_a_search_that_finds_nothing_says_so_once_it_has_answered(self):
        self.assertEqual(self.seen['zzz asked'], {'found': ['Dunes'], 'state': ['ready', True]}, 'not empty while the answer is on its way')
        self.assertEqual(self.seen['zzz'], {'shown': [[]], 'found': [], 'state': ['ready', False]}, 'an empty answer is an answer')

    def test_a_search_the_server_did_not_answer_holds_nothing(self):
        self.assertEqual((self.seen['down']['found'], self.seen['down']['state']), ([], ['error', False]))
        self.assertFalse([held for held in self.seen['down']['shown'] if held], 'and showed nothing on the way')

    def test_a_search_after_one_that_failed_is_pending_again(self):
        self.assertEqual(self.seen['messiah asked'], {'found': [], 'state': ['loading', True]}, "the failure was other words'")
        self.assertEqual((self.seen['messiah']['found'], self.seen['messiah']['state']), (['Dune Messiah'], ['ready', False]))

    def test_no_words_is_no_search(self):
        self.assertEqual((self.seen['']['found'], self.seen['']['state']), ([], ['idle', False]))


if __name__ == '__main__':
    unittest.main()
