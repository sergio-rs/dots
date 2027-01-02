#!/usr/bin/env python3
"""The music pill's card acts in place (MusicPopup, CoverPlayer), in isolated, offscreen Quickshell: its Playlists row
opens a page of Liked songs and their playlists in the card, one played from there (in order, or shuffled) starts in the
shell's player and the card comes back to it, one Navidrome refuses says so, and the player's heart likes the song of
their library that plays, and Up next shows each coming track with its cover (a song's own, a set's track the library's
song of its name), keeps its rows through a refresh and jumps to the one tapped. Navidrome is a stand-in helper that
logs what it's asked; mpv and notify-send are stand-ins on PATH, so nothing plays and nothing reaches a server. The
player is the tests' fake MPRIS one (tests/fake_mpris.py), playing the stand-in's stream. Offscreen, a list view builds no rows, so the page's rows are read from its model and
played through the page, as a row's tap does; the tap itself is for the running shell. The card ends in rows, with
no chip of its own: while something plays only Playlists, and with nothing playing (no player on the bus) one more
that plays the latest set from its start.
Run with: python3 tests/run.py music_card
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_music_player_qml import MusicPlayerHarness

PROXY = 'http://127.0.0.1:9'

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.music
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 800
        implicitHeight: 900
        MusicPopup { id: popup; maxContentHeight: 800 }
    }
    function find(item, test) {
        if (test(item))
            return item;
        for (const child of item.children) {
            const found = harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    readonly property Item pages: harness.find(popup.contentItem, item => typeof item.openPage === "function")
    readonly property Item like: harness.find(popup.contentItem, item => item.objectName === "likeButton")
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    // The songs the last list played: the one it starts with (replace), then those after it (append)
    function played() {
        return Music.outbox.filter(args => args[0] === "loadfile").map(args => [args[2], args[1].split("/stream/")[1]]);
    }
    property var page: null
    // Up next's rows as they stand, and what one shows: its texts and the cover its tile asks for
    function nextRows() {
        const section = harness.find(popup.contentItem, item => item.objectName === "upNext");
        const rows = [];
        const collect = item => {
            if (item.modelData !== undefined && typeof item.tapped === "function")
                rows.push(item);
            else
                for (const child of item.children)
                    collect(child);
        };
        collect(section);
        return rows;
    }
    function shown(row) {
        const tile = harness.find(row, item => typeof item.cover === "string" && item.icon === "music_note");
        return [row.label, row.subtitle, row.value, tile ? String(tile.source) : null];
    }
    // The card's rows after Up next, those shown, and its chips other than the player's own two
    function endRows() {
        return ["latestSet", "playlists"].map(name => harness.find(popup.contentItem, item => item.objectName === name))
            .filter(row => row.visible).map(row => row.label);
    }
    function chips() {
        const labels = [];
        const collect = item => {
            if (typeof item.kind === "string" && typeof item.toggled === "boolean" && !["fromChip", "playerChip"].includes(item.objectName))
                labels.push(item.label);
            for (const child of item.children)
                collect(child);
        };
        collect(popup.contentItem);
        return labels;
    }
    readonly property var sets: [
        {name: "Closing set", path: "/nonexistent/closing.wav", recorded: 1795478400, seconds: 3720, tracks: []},
        {name: "Warm-up", path: "/nonexistent/warm-up.wav", recorded: 1795046400, seconds: 5400, tracks: []}]
    function queue() { // s2 plays; s4 has a cover, s5 has none, and the last is no song of the library
        return [{filename: "%PROXY%/stream/s2", current: true, id: 1}, {filename: "%PROXY%/stream/s4", id: 2},
            {filename: "%PROXY%/stream/s5", id: 3}, {filename: "/somewhere/else.flac", id: 4}];
    }

    Component.onCompleted: Music.load()
    property int step: 0
    readonly property var steps: [
        [() => Music.state === "ok" && Music.playlists.length > 0, () => {
            Music.sets = harness.sets;
            harness.say("while playing", [harness.endRows(), harness.chips()]);
            const row = harness.find(popup.contentItem, item => item.objectName === "playlists");
            harness.say("playlists row", [row.tappable, row.showChevron]);
            row.tapped();
            harness.page = harness.pages.source;
            harness.say("page", [popup.canGoBack, harness.page.pageTitle, harness.page.pageRows.map(row => row.name)]);
            harness.page.play("p1", false);
        }],
        [() => harness.played().length > 0, () => {
            harness.say("played", [harness.played(), Music.source?.name, popup.canGoBack]);
            Music.outbox = [];
            harness.page.play("p1", false); // Two taps in a row: only the second plays
            harness.page.play("favourites", true);
        }],
        [() => harness.played().length > 0, () => {
            harness.say("shuffled", [harness.played(), Music.source?.name]);
            Music.outbox = [];
            harness.page.play("p2", false);
        }],
        [() => harness.notices === 1, () => {
            harness.say("refused played", harness.played());
            harness.page.play("p3", false);
        }],
        [() => harness.notices === 2, () => {
            harness.say("empty played", harness.played());
            Music.queue = [{filename: "%PROXY%/stream/s1", current: true}];
        }],
        [() => harness.like?.visible ?? false, () => {
            harness.say("liked from the start", harness.like.symbolFilled); // s1 is liked: read as Navidrome logged in
            Music.queue = [{filename: "%PROXY%/stream/s2", current: true}];
        }],
        [() => harness.like.song?.id === "s2", () => {
            const before = [harness.like.symbolFilled, harness.like.tip];
            harness.like.clicked();
            harness.say("like", [before, [harness.like.symbolFilled, harness.like.tip]]);
        }],
        [() => harness.starred, () => {
            harness.say("liked", [harness.like.symbolFilled, Music.favourites.map(song => song.id)]);
            Music.queue = harness.queue();
        }],
        [() => harness.nextRows().length === 3, () => {
            const rows = harness.nextRows();
            harness.say("next songs", rows.map(harness.shown));
            Music.queue = harness.queue(); // mpv says its playlist again: the same rows, not new ones
            harness.say("rows kept", harness.nextRows().every((row, i) => row === rows[i]));
            Music.outbox = [];
            rows[1].tapped();
            harness.say("song tapped", Music.outbox);
            Music.songs = [{id: "s4", title: "Song s4", artist: "Artist", duration: 200, bpm: 0, cover: "c4"}];
            Music.sets = [{name: "Set", path: "/nonexistent/set.wav", recorded: 0, seconds: 900, tracks: [
                {time: 0, artist: "Artist", title: "Opener", bpm: 126, key: "7A", file: ""},
                {time: 400, artist: "ARTIST", title: "song S4", bpm: 128, key: "8A", file: ""},
                {time: 845, artist: "Nobody", title: "Not in the library", bpm: null, key: "", file: ""}]}];
            Music.source = {kind: "set", name: "Set", path: "/nonexistent/set.wav"};
        }],
        [() => harness.nextRows().length === 2, () => {
            const rows = harness.nextRows();
            harness.say("next in set", rows.map(harness.shown));
            Music.outbox = [];
            rows[0].tapped();
            harness.say("track tapped", Music.outbox);
            Music.source = {kind: "songs", name: "", path: ""};
            Music.proxy = "http://elsewhere.invalid"; // The same song, but the player isn't playing the shell's stream
        }],
        [() => !harness.like.visible, () => {
            harness.say("not ours", harness.like.visible);
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    property int notices: 0
    property bool starred: false
    StepTimer {
        interval: 100
        running: harness.step < harness.steps.length
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
    FileView { // What the stand-ins logged, read as it grows
        path: Quickshell.env("NOTIFY_LOG")
        watchChanges: true
        onFileChanged: reload()
        onLoaded: harness.notices = text().split("\n").filter(line => line.length > 0).length
        onLoadFailed: {}
    }
    FileView {
        path: Quickshell.env("HELPER_LOG")
        watchChanges: true
        onFileChanged: reload()
        onLoaded: harness.starred = text().includes('"command": "star"')
        onLoadFailed: {}
    }
}
'''.replace('%PROXY%', PROXY)

# With nothing playing: the card's rows, and what a tap on the first asks of the player
IDLE_STEPS = '''    function play(title) {
        MprisController.track = {trackTitle: title, trackArtist: "", trackArtUrl: "", length: 200, metadata: {}, desktopEntry: ""};
    }
    readonly property var steps: [
        [() => Music.state === "ok", () => {
            harness.say("no sets", harness.endRows());
            Music.sets = harness.sets;
        }],
        [() => harness.endRows().length === 2, () => {
            const row = harness.find(popup.contentItem, item => item.objectName === "latestSet");
            harness.say("idle", [harness.endRows(), harness.chips(), row.subtitle, row.showChevron]);
            row.tapped();
            harness.say("set asked", [Music.outbox, Music.source?.path]);
        }],
        [() => Music.playing, () => {
            const before = harness.endRows();
            harness.play("Closing set"); // As its mpv comes on the bus
            harness.say("rows once it plays", [before, harness.endRows()]);
            Music.stop();
            harness.play("");
        }],
        [() => !Music.playing, () => {
            harness.say("rows once it ends", harness.endRows());
            harness.find(popup.contentItem, item => item.objectName === "playlists").tapped();
            harness.page = harness.pages.source;
            harness.page.play("p2", false);
        }],
        [() => harness.notices === 1, () => {
            harness.say("page after a refusal", popup.canGoBack);
            Music.outbox = [];
            harness.page.play("p1", false);
        }],
        [() => harness.played().length > 0, () => {
            const waiting = popup.canGoBack;
            harness.play("Song s2");
            harness.say("page as one starts", [waiting, popup.canGoBack]);
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
'''
start = HARNESS.index('    readonly property var steps: [')
IDLE_HARNESS = HARNESS[:start] + IDLE_STEPS + HARNESS[HARNESS.index('    property int notices: 0'):]

SONGS = {sid: {'id': sid, 'title': f'Song {sid}', 'artist': 'Artist', 'artistId': '', 'album': '', 'albumId': '',
               'duration': 200, 'bpm': 0, 'cover': 'c4' if sid == 's4' else '', 'created': ''} for sid in ('s1', 's2', 's3', 's4', 's5')}

# The helper's protocol (scripts/music/navidrome.py), answered from made-up data; every request is logged. Playlist p2
# is refused, as a server out of reach would be. Only Liked songs' star changes anything, in this process's memory.
HELPER = '''#!/usr/bin/env python3
import json, sys
songs = %(songs)r
starred = ['s1', 's3']
log = open(%(log)r, 'a')
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': %(proxy)r}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    log.write(json.dumps(ask) + '\\n'); log.flush()
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    command = ask['command']
    if command == 'library':
        answer.update(songs=[], albums=[], artists=[])
    elif command == 'playlists':
        answer['playlists'] = [{'id': 'p1', 'name': 'Warm-up', 'songCount': 3, 'duration': 600, 'readonly': False, 'cover': '', 'changed': ''},
                               {'id': 'p2', 'name': 'Gone', 'songCount': 1, 'duration': 200, 'readonly': False, 'cover': '', 'changed': ''},
                               {'id': 'p3', 'name': 'Empty', 'songCount': 0, 'duration': 0, 'readonly': False, 'cover': '', 'changed': ''}]
    elif command == 'playlist' and ask['playlistId'] == 'p1':
        answer['playlist'] = {'id': 'p1', 'name': 'Warm-up', 'readonly': False, 'cover': '', 'duration': 600,
                              'songs': [songs['s2'], songs['s4'], songs['s5']]}
    elif command == 'playlist' and ask['playlistId'] == 'p3':
        answer['playlist'] = {'id': 'p3', 'name': 'Empty', 'readonly': False, 'cover': '', 'duration': 0, 'songs': []}
    elif command == 'playlist':
        answer.update(state='unreachable', error='Navidrome is out of reach')
    elif command == 'starred':
        answer['songs'] = [songs[s] for s in starred]
    elif command == 'star':
        for s in ask['songs']:
            if ask['on'] and s not in starred:
                starred.append(s)
            elif not ask['on'] and s in starred:
                starred.remove(s)
        answer['songs'] = [songs[s] for s in starred]
    print(json.dumps(answer), flush=True)
'''

# Stand-ins that log their arguments: mpv waits as a player would (so the shell's player counts as running), without
# opening its socket, so what it's told stays in Music's outbox
MPV = '#!/usr/bin/env python3\nimport time\ntime.sleep(60)\n'
NOTIFY = '#!/usr/bin/env python3\nimport json, sys\nopen(%r, "a").write(json.dumps(sys.argv[1:]) + "\\n")\n'


class MusicCardHarness(MusicPlayerHarness):
    CONFIG = {'library': {'music': True, 'navidromeUrl': 'http://navidrome.invalid'}}

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='music-card-bin-'))
        self.helper_log = tools / 'helper.log'
        self.notify_log = tools / 'notify.log'
        self.helper_log.touch()
        self.notify_log.touch()
        (tools / 'mpv').write_text(MPV)
        (tools / 'notify-send').write_text(NOTIFY % str(self.notify_log))
        for tool in ('mpv', 'notify-send'):
            (tools / tool).chmod(0o755)
        (self.config / 'scripts/music/navidrome.py').write_text(
            HELPER % {'songs': SONGS, 'log': str(self.helper_log), 'proxy': PROXY})
        patch = mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': '',
                                             'FAKE_MPRIS_URL': f'{PROXY}/stream/s2',
                                             'HELPER_LOG': str(self.helper_log), 'NOTIFY_LOG': str(self.notify_log)})
        patch.start()
        self.addCleanup(patch.stop)
        super().run_once()
        self.values = {key: json.loads(value) for key, value in self.values.items() if key != 'load ok'}
        self.asked = [json.loads(line) for line in self.helper_log.read_text().splitlines()]
        self.notified = [json.loads(line) for line in self.notify_log.read_text().splitlines()]


class MusicCardActsTest(MusicCardHarness):
    SHELL = HARNESS

    def test_while_something_plays_the_card_ends_in_the_playlists_row_alone_and_has_no_chips(self):
        rows, chips = self.values['while playing']  # Two sets are known, and neither is offered
        self.assertEqual(rows, ['Playlists'])
        self.assertEqual(chips, [])

    def test_the_playlists_row_opens_a_page_of_them_in_the_card(self):
        self.assertEqual(self.values['playlists row'], [True, True])  # A row that opens a page says so with a chevron
        open_, title, names = self.values['page']
        self.assertTrue(open_)
        self.assertEqual(title, 'Playlists')
        self.assertEqual(names, ['Liked songs', 'Warm-up', 'Gone', 'Empty'])

    def test_a_playlist_plays_in_order_and_the_card_comes_back_to_the_player(self):
        played, source, page_open = self.values['played']
        self.assertEqual(played, [['replace', 's2'], ['append', 's4'], ['append', 's5']])
        self.assertEqual(source, 'Warm-up')
        self.assertFalse(page_open)
        self.assertIn(('playlist', 'p1'), [(ask['command'], ask.get('playlistId')) for ask in self.asked])

    def test_liked_songs_shuffled_plays_each_liked_song_once_even_after_another_tap(self):
        played, source = self.values['shuffled']  # Warm-up, tapped just before, never plays
        self.assertEqual([mode for mode, _ in played], ['replace', 'append'])
        self.assertEqual(sorted(song for _, song in played), ['s1', 's3'])
        self.assertEqual(source, 'Liked songs')

    def test_a_playlist_navidrome_refuses_plays_nothing_and_says_so(self):
        self.assertEqual(self.values['refused played'], [])
        self.assertIn("Couldn't play Gone", self.notified[0])
        self.assertIn('Navidrome is out of reach', self.notified[0])

    def test_an_empty_playlist_plays_nothing_and_says_so(self):
        self.assertEqual(self.values['empty played'], [])
        self.assertIn("Couldn't play Empty", self.notified[1])
        self.assertIn('It has no songs', self.notified[1])
        self.assertEqual(len(self.notified), 2)

    def test_the_heart_likes_the_song_of_his_library_that_plays(self):
        self.assertTrue(self.values['liked from the start'])
        before, after = self.values['like']
        self.assertEqual(before, [False, 'Add to Liked songs'])
        self.assertEqual(after, [True, 'Remove from Liked songs'])  # At once, before Navidrome answers
        stars = [ask for ask in self.asked if ask['command'] == 'star']
        self.assertEqual([(ask['songs'], ask['on']) for ask in stars], [(['s2'], True)])
        filled, favourites = self.values['liked']
        self.assertTrue(filled)
        self.assertIn('s2', favourites)

    def test_up_next_shows_each_song_with_its_cover_or_the_placeholder(self):
        self.assertEqual(self.values['next songs'], [
            ['Song s4', 'Artist', '3:20', f'{PROXY}/cover/c4?size=80'],
            ['Song s5', 'Artist', '3:20', ''],  # No cover: the tile's note stands
            ['/somewhere/else.flac', '', '', '']])

    def test_up_next_keeps_its_rows_through_a_refresh_and_a_tap_jumps_to_the_song(self):
        self.assertTrue(self.values['rows kept'])
        self.assertEqual(self.values['song tapped'], [['playlist-play-index', 2]])

    def test_a_sets_track_says_when_it_comes_in_and_borrows_the_librarys_cover(self):
        self.assertEqual(self.values['next in set'], [
            ['song S4', 'ARTIST', '6:40 · 128 · 8A', f'{PROXY}/cover/c4?size=80'],
            ['Not in the library', 'Nobody', '14:05', '']])
        self.assertEqual(self.values['track tapped'], [['seek', 400, 'absolute']])

    def test_no_heart_for_what_isnt_his_library(self):
        self.assertFalse(self.values['not ours'])

    def test_nothing_else_is_written_to_navidrome(self):
        writes = {'create', 'add', 'remove', 'save', 'delete', 'star'}
        self.assertEqual([ask['command'] for ask in self.asked if ask['command'] in writes], ['star'])


class MusicCardIdleTest(MusicCardHarness):
    SHELL = IDLE_HARNESS
    PLAYER = False

    def test_with_no_sets_nothing_offers_one(self):
        self.assertEqual(self.values['no sets'], ['Playlists'])

    def test_with_nothing_playing_a_row_names_the_latest_set_and_there_are_no_chips(self):
        rows, chips, subtitle, chevron = self.values['idle']
        self.assertEqual(rows, ['Play the latest set', 'Playlists'])
        self.assertEqual(chips, [])
        parts = subtitle.split(' · ')  # Its name, the day it was recorded (in the machine's words), its length
        self.assertEqual((parts[0], parts[-1], len(parts)), ('Closing set', '62 min', 3))
        self.assertFalse(chevron)  # It plays, it opens nothing

    def test_the_row_plays_the_latest_set_from_its_start_and_goes(self):
        asked, source = self.values['set asked']
        self.assertEqual(asked, [['loadfile', '/nonexistent/closing.wav', 'replace', -1, 'start=%1%0']])
        self.assertEqual(source, '/nonexistent/closing.wav')
        idle = ['Play the latest set', 'Playlists']  # It goes as the player opens, so the card changes its height once
        self.assertEqual(self.values['rows once it plays'], [idle, ['Playlists']])
        self.assertEqual(self.values['rows once it ends'], idle)

    def test_a_playlist_played_with_nothing_playing_leaves_the_page_once_the_player_is_there(self):
        self.assertTrue(self.values['page after a refusal'])  # Nothing to go back to: another can be picked
        self.assertEqual(self.values['page as one starts'], [True, False])


if __name__ == '__main__':
    unittest.main()
