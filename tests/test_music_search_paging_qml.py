#!/usr/bin/env python3
"""Music's search a page at a time (services/Music.qml's search and searchMore, and the search page's rows), in
isolated, offscreen Quickshell against a stand-in Navidrome helper: the first answer holds a page of each kind; a
further page asks only for the kinds that have more, from where each left off, once while it's on its way, and adds
its rows after the ones shown, with a spinner as the page's last row meanwhile; a short page is the end, and nothing
is asked after it. The scrolling that asks is EndlessScroll's (tests/test_endless_scroll_qml.py); how it feels is for
the running shell.

Run with: python3 tests/run.py music_search_paging
"""
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    // The page has the words only while it's read: offscreen, a list is never as tall as its rows, so its EndlessScroll
    // would ask for every page on its own.
    function rows() {
        page.words = "track";
        const kinds = [];
        for (let i = 0; i < page.count; i++)
            kinds.push(page.model.values[i].kind);
        page.words = "";
        return kinds;
    }

    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 900
        SearchPage {
            id: page
            anchors.fill: parent
        }
    }

    StepTimer {
        interval: 600
        running: Config.ready
        onFired: {
            const s = harnessRoot.seen;
            switch (harnessRoot.step++) {
            case 0:
                Music.load();
                break;
            case 1:
                s.login = Music.state;
                Music.search("track");
                break;
            case 2:
                s.first = [Music.found.songs.length, Music.found.albums.length, Music.found.artists.length];
                s.firstMore = Music.found.more;
                Music.searchMore();
                Music.searchMore();
                s.loadingRow = harnessRoot.rows().slice(-1)[0];
                break;
            case 3:
                s.second = [Music.found.songs.length, Music.found.albums.length, Music.found.artists.length];
                s.secondIds = Music.found.songs.slice(18, 22).map(song => song.id);
                const rows = harnessRoot.rows();
                s.afterPage = rows.slice(-1)[0];
                s.songRows = rows.filter(kind => kind === "song").length;
                Music.searchMore();
                break;
            case 4:
                s.third = Music.found.songs.length;
                s.thirdMore = Music.found.more;
                Music.searchMore();
                break;
            case 5:
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

HELPER = '''#!/usr/bin/env python3
import json, sys
SONGS = 45  # Of which a page holds 20
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'search':
        offsets = ask.get('from', {'song': 0, 'album': 0, 'artist': 0})
        with open(LOG, 'a') as log:
            log.write(json.dumps(offsets, sort_keys=True) + '\\n')
        start = offsets.get('song')
        songs = [] if start is None else [{'id': f's{n}', 'title': f'Track {n}', 'artist': 'Orla', 'artistId': 'ar1', 'album': '',
                                           'albumId': '', 'duration': 300, 'bpm': 0, 'cover': ''} for n in range(start, min(start + 20, SONGS))]
        first = offsets.get('album') == 0
        answer.update(words=ask['words'], songs=songs,
                      albums=[{'id': 'al1', 'name': 'Tracks', 'artist': 'Orla', 'songCount': 3, 'cover': ''}] if first else [],
                      artists=[{'id': 'ar1', 'name': 'Orla', 'songCount': 0}] if offsets.get('artist') == 0 else [],
                      more={'songs': len(songs) == 20, 'albums': False, 'artists': False})
    elif ask['command'] == 'library':
        answer.update(songs=[], albums=[], artists=[])
    elif ask['command'] == 'playlists':
        answer.update(playlists=[])
    elif ask['command'] == 'starred':
        answer.update(songs=[])
    print(json.dumps(answer), flush=True)
'''


class MusicSearchPagingTest(ShellHarnessTest):
    SHELL = SHELL
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        log = self.home / 'searched.log'
        (self.config / 'scripts/music/navidrome.py').write_text(HELPER.replace('LOG', repr(str(log))))
        self.seen = json.loads(self.run_harness()['seen'])
        self.asked = [json.loads(line) for line in log.read_text().splitlines()]

    def test_the_first_answer_holds_a_page_of_each_kind(self):
        self.assertEqual(self.seen['login'], 'ok', self.seen)
        self.assertEqual(self.seen['first'], [20, 1, 1])
        self.assertEqual(self.seen['firstMore'], {'songs': True, 'albums': False, 'artists': False})

    def test_a_page_adds_the_kinds_with_more_after_what_was_shown(self):
        self.assertEqual(self.seen['second'], [40, 1, 1], 'the album and the artist stay, once')
        self.assertEqual(self.seen['secondIds'], ['s18', 's19', 's20', 's21'])
        self.assertEqual(self.seen['songRows'], 40)
        self.assertEqual(self.seen['third'], 45)
        self.assertEqual(self.seen['thirdMore'], {'songs': False, 'albums': False, 'artists': False}, 'a short page is the end')

    def test_each_page_is_asked_for_once_from_where_it_left_off_with_a_spinner_meanwhile(self):
        self.assertEqual(self.seen['loadingRow'], 'loading')
        self.assertEqual(self.seen['afterPage'], 'artist', 'the spinner goes with the page')
        self.assertEqual(self.asked, [{'album': 0, 'artist': 0, 'song': 0}, {'song': 20}, {'song': 40}],
                         'one ask a page, only for the songs, and none past the end')


# A page asked for just before other words are typed: it lands a second later, while those words are on their way.
LATE_PAGE_SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: [] // Ten times a second from the new words on: whether it says it searches, and the songs held
    property int step: 0
    StepTimer {
        interval: 100
        running: harnessRoot.step >= 3
        onFired: harnessRoot.seen.push([Music.searchPending, (Music.found?.songs ?? []).map(song => song.title)])
    }
    StepTimer {
        interval: 3000 // Past the page's second and the new words' own
        running: Config.ready
        onFired: {
            switch (harnessRoot.step++) {
            case 0:
                return Music.load();
            case 1:
                return Music.search("track");
            case 2:
                Music.searchMore();
                return Music.search("tracks");
            default:
                console.log("TEST seen: " + JSON.stringify(harnessRoot.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

LATE_PAGE_HELPER = '''#!/usr/bin/env python3
import json, sys, time
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''}), flush=True)
def song(title):
    return {'id': title, 'title': title, 'artist': 'Orla', 'artistId': 'ar1', 'album': '', 'albumId': '', 'duration': 300, 'bpm': 0, 'cover': ''}
for line in sys.stdin:
    ask = json.loads(line)
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'search':
        first = 'from' not in ask and ask['words'] == 'track'
        if not first:
            time.sleep(1)
        titles = ['Track 3'] if 'from' in ask else ['Track 1', 'Track 2'] if first else ['Tracks A']
        answer.update(words=ask['words'], albums=[], artists=[], songs=[song(title) for title in titles],
                      more={'songs': first, 'albums': False, 'artists': False})
    elif ask['command'] == 'library':
        answer.update(songs=[], albums=[], artists=[])
    elif ask['command'] == 'playlists':
        answer.update(playlists=[])
    elif ask['command'] == 'starred':
        answer.update(songs=[])
    print(json.dumps(answer), flush=True)
'''


class MusicSearchLatePageTest(MusicSearchPagingTest):
    SHELL = LATE_PAGE_SHELL
    test_the_first_answer_holds_a_page_of_each_kind = test_a_page_adds_the_kinds_with_more_after_what_was_shown = None
    test_each_page_is_asked_for_once_from_where_it_left_off_with_a_spinner_meanwhile = None

    def run_once(self):
        (self.config / 'scripts/music/navidrome.py').write_text(LATE_PAGE_HELPER)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_a_page_for_the_last_words_does_not_land_once_other_words_are_asked(self):
        answered = next(i for i, (pending, songs) in enumerate(self.seen) if songs == ['Tracks A'])
        self.assertGreater(answered, 10, 'the page takes a second, and the new words another')
        for look in self.seen[:answered]:
            self.assertEqual(look, [True, ['Track 1', 'Track 2']], 'it searches, over the rows as they were, until the new answer')
        self.assertEqual(self.seen[-1], [False, ['Tracks A']])


if __name__ == '__main__':
    unittest.main()
