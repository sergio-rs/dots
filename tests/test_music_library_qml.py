#!/usr/bin/env python3
"""The Music service's library (services/Music.qml) in isolated, offscreen Quickshell against a stand-in Navidrome
helper that logs what it is asked: each song holds its genre, year, format, track and disc and each album its year and
genre; an item that lacks a field holds its default and one with no id is left out; liked albums are read and
liked or unliked on the server, the heart flipping at once; and opening the tab asks again for the library a
minute apart at most, keeping the songs it holds until the new answer comes. The helper's own calls are
tests/test_navidrome_helper.py's.

Run with: python3 tests/run.py music_library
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
    property int rebuilt: 0 // Each time a list of the library or the liked albums is replaced
    Connections {
        target: Music
        function onSongsChanged() { harnessRoot.rebuilt++; }
        function onAlbumsChanged() { harnessRoot.rebuilt++; }
        function onArtistsChanged() { harnessRoot.rebuilt++; }
        function onLikedAlbumsChanged() { harnessRoot.rebuilt++; }
    }

    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 900
        Loader {
            id: page
            anchors.fill: parent
            active: false
            sourceComponent: MusicTab {}
        }
    }

    function reopen() { // The tab closed and opened again, as the sidebar does
        GlobalStates.sidebarLeftOpen = false;
        LeftSidebar.open("music");
    }

    StepTimer {
        interval: 600
        running: Config.ready
        onFired: {
            const s = harnessRoot.seen;
            const settled = () => Object.keys(Music.liking).length === 0 && !Music.favouritesBusy && Music.favouritesQueue.length === 0;
            const liked = () => Music.likedAlbums.map(album => album.id).join();
            const first = () => Music.songs.find(song => song.id === "s1");
            // Each step waits for the helper's answer it reads, as a slow machine takes longer than a tick
            const waits = [() => true, () => Music.songs.length > 0 && Music.favouritesLoaded && settled(),
                () => liked() === "al1,al2" && settled(), () => liked() === "al1" && settled(), () => Music.loading,
                () => !Music.loading && first()?.format === "flac", () => Music.loading, () => !Music.loading && settled()];
            if (!waits[harnessRoot.step]())
                return;
            switch (harnessRoot.step++) {
            case 0:
                Music.section = "songs";
                LeftSidebar.open("music");
                page.active = true;
                break;
            case 1:
                s.songs = JSON.parse(JSON.stringify(Music.songs)); // As they are now: the list is replaced later
                s.albums = JSON.parse(JSON.stringify(Music.albums));
                s.liked = [liked(), Music.isLikedAlbum({ id: "al1" }), Music.isLikedAlbum({ id: "al2" })];
                for (let i = 0; i < 3; i++) // Opened again at once: no second library
                    harnessRoot.reopen();
                s.loadingAfterReopening = Music.loading;
                Music.starAlbums(["al2"], true);
                s.likedAtOnce = Music.isLikedAlbum({ id: "al2" });
                break;
            case 2:
                s.likedAnswered = [liked(), Music.isLikedAlbum({ id: "al2" })];
                Music.starAlbums(["al2"], false);
                s.unlikedAtOnce = Music.isLikedAlbum({ id: "al2" });
                break;
            case 3:
                s.unlikedAnswered = [liked(), Music.isLikedAlbum({ id: "al2" })];
                Music.libraryRest = 0;
                harnessRoot.reopen();
                break;
            case 4: // The library asked again, its answer held back by the stand-in until a search comes
                s.whilePending = [Music.loading, Music.songs.map(song => song.id + ":" + song.format)];
                Music.search("release");
                break;
            case 5:
                s.afterAnswer = Music.songs.map(song => song.id + ":" + song.format);
                s.artists = JSON.parse(JSON.stringify(Music.artists));
                s.playlists = JSON.parse(JSON.stringify(Music.playlists));
                harnessRoot.rebuilt = 0;
                harnessRoot.reopen(); // The library asked a third time, and answered as the second
                break;
            case 6:
                Music.search("release again");
                break;
            case 7:
                s.rebuiltByTheSame = harnessRoot.rebuilt;
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

HELPER = '''#!/usr/bin/env python3
import json, sys, threading
printing = threading.Lock()
def say(answer):
    with printing:
        print(json.dumps(answer), flush=True)
WHOLE = {'id': 's1', 'title': 'Track 1', 'artist': 'Orla', 'artistId': 'ar1', 'album': 'Night', 'albumId': 'al1', 'duration': 301,
         'bpm': 140, 'cover': 'c1', 'created': '2026-12-01T10:00:00Z', 'genre': 'Techno', 'year': 2024, 'format': 'mp3', 'track': 3, 'disc': 2}
BARE = {'id': 's2'}  # No title, artist or anything else
ALBUMS = [{'id': 'al1', 'name': 'Night', 'artist': 'Orla', 'songCount': 1, 'cover': 'c1', 'created': '2026-12-01T09:00:00Z', 'year': 2024,
           'genre': 'Techno'},
          {'id': 'al2'}, {'name': 'No id'}]
libraries = 0
held = None
liked = ['al1']
say({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''})
for line in sys.stdin:
    ask = json.loads(line)
    with open(LOG, 'a') as log:
        log.write(json.dumps({key: value for key, value in ask.items() if key != 'id'}) + '\\n')
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'library':
        libraries += 1
        answer.update(songs=[dict(WHOLE, format='mp3' if libraries == 1 else 'flac'), BARE, {'title': 'Ghost'}], albums=ALBUMS,
                      artists=[{'id': 'ar1', 'name': 'Orla', 'songCount': 1}, {'id': 'ar2'}, {'name': 'No id'}])
        if libraries > 1:  # Held until the test says (a search), so it can read the service while the answer is on its way
            held = answer
            continue
    elif ask['command'] == 'search':
        if held:
            say(held)
            held = None
        answer.update(words=ask['words'], songs=[], albums=[], artists=[], more={'songs': False, 'albums': False, 'artists': False})
    elif ask['command'] in ('star', 'starred'):
        if ask['command'] == 'star':
            gone = ask.get('albums', [])
            liked = [id for id in liked if ask['on'] or id not in gone] + [id for id in gone if ask['on'] and id not in liked]
        answer.update(songs=[], albums=[album for album in ALBUMS if album.get('id') in liked])
    elif ask['command'] == 'playlists':
        answer.update(playlists=[{'id': 'p1', 'name': 'Warm-up', 'songCount': 2, 'duration': 600, 'readonly': False, 'cover': 'c1',
                                  'changed': '2026-12-20T09:00:00Z'}, {'id': 'p2'}, {'name': 'No id'}])
    say(answer)
'''

SONG = {'id': 's1', 'title': 'Track 1', 'artist': 'Orla', 'artistId': 'ar1', 'album': 'Night', 'albumId': 'al1', 'duration': 301, 'bpm': 140,
        'cover': 'c1', 'created': '2026-12-01T10:00:00Z', 'genre': 'Techno', 'year': 2024, 'format': 'mp3', 'track': 3, 'disc': 2}
UNTAGGED = {'id': 's2', 'title': 'Untitled', 'artist': '', 'artistId': '', 'album': '', 'albumId': '', 'duration': 0, 'bpm': 0, 'cover': '',
            'created': '', 'genre': '', 'year': 0, 'format': '', 'track': 0, 'disc': 0}
ALBUM = {'id': 'al1', 'name': 'Night', 'artist': 'Orla', 'songCount': 1, 'cover': 'c1', 'created': '2026-12-01T09:00:00Z', 'year': 2024,
         'genre': 'Techno'}
BARE_ALBUM = {'id': 'al2', 'name': 'Untitled', 'artist': '', 'songCount': 0, 'cover': '', 'created': '', 'year': 0, 'genre': ''}


class MusicLibraryTest(ShellHarnessTest):
    SHELL = SHELL
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        log = self.home / 'asked.log'
        (self.config / 'scripts/music/navidrome.py').write_text(HELPER.replace('LOG', repr(str(log))))
        self.seen = json.loads(self.run_harness()['seen'])
        self.asked = [json.loads(line) for line in log.read_text().splitlines()]

    def test_each_song_and_album_holds_its_new_fields_and_an_item_lacking_them_its_defaults(self):
        self.assertEqual(self.seen['songs'], [SONG, UNTAGGED], 'the song with no id is left out')
        self.assertEqual(self.seen['albums'], [ALBUM, BARE_ALBUM], 'the album with no id is left out')
        self.assertEqual(self.seen['artists'], [{'id': 'ar1', 'name': 'Orla', 'songCount': 1}, {'id': 'ar2', 'name': 'Untitled', 'songCount': 0}])
        self.assertEqual(self.seen['playlists'], [
            {'id': 'p1', 'name': 'Warm-up', 'songCount': 2, 'duration': 600, 'readonly': False, 'cover': 'c1', 'changed': '2026-12-20T09:00:00Z', 'smart': False, 'comment': ''},
            {'id': 'p2', 'name': 'Untitled', 'songCount': 0, 'duration': 0, 'readonly': False, 'cover': '', 'changed': '', 'smart': False, 'comment': ''}])

    def test_liked_albums_are_read_and_liked_and_unliked_on_the_server(self):
        self.assertEqual(self.seen['liked'], ['al1', True, False])
        self.assertTrue(self.seen['likedAtOnce'], 'the heart flips before the server answers')
        self.assertEqual(self.seen['likedAnswered'], ['al1,al2', True])
        self.assertFalse(self.seen['unlikedAtOnce'])
        self.assertEqual(self.seen['unlikedAnswered'], ['al1', False])
        stars = [ask for ask in self.asked if ask['command'] == 'star']
        self.assertEqual(stars, [{'command': 'star', 'albums': ['al2'], 'on': True}, {'command': 'star', 'albums': ['al2'], 'on': False}],
                         'albums alone, no songs')

    def test_opening_the_tab_asks_for_the_library_a_rest_apart_and_keeps_what_it_holds_meanwhile(self):
        commands = [ask['command'] for ask in self.asked]
        before = commands[:commands.index('star')]
        self.assertEqual(before.count('library'), 1, f'opened again at once, no second library: {commands}')
        self.assertEqual(before.count('playlists'), 4, 'each opening asks for the playlists')
        self.assertFalse(self.seen['loadingAfterReopening'])
        self.assertEqual(commands.count('library'), 3, 'past its rest, each opening asks again')
        self.assertEqual(self.seen['whilePending'], [True, ['s1:mp3', 's2:']], 'the songs held stay while the answer is on its way')
        self.assertEqual(self.seen['afterAnswer'], ['s1:flac', 's2:'])
        self.assertEqual(self.seen['rebuiltByTheSame'], 0, 'an answer that says the same replaces no list, so no row is made again')


if __name__ == '__main__':
    unittest.main()
