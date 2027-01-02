#!/usr/bin/env python3
"""What the shell's own player played last is kept (Music.last), and the player's row carries on with it while nothing
plays (CoverPlayer), in isolated, offscreen Quickshell: the row's words for a playlist, an album, a song of no list, a
set and nothing yet; the same songs from the same one after the shell starts again; a set from where it was; a list, a
set or a song that is gone said so, and let go of; one Navidrome can't be asked about kept for later; another app's
player never kept. The player stays open from one of its songs to the next, and folds once it ends. Each class runs the
shell twice over one home, so what the first one kept is what the second one read. Navidrome and the sets' folder are
stand-ins that answer from a file the test changes between the two; mpv is tests/fake_mpv.py and notify-send a stand-in
that logs. Nothing plays and nothing reaches a server.
Run with: python3 tests/run.py carry_on
"""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from test_bar_popup_window_qml import offscreen_popup_window
from test_music_player_qml import MusicPlayerHarness

PROXY = 'http://127.0.0.1:9'

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.bar.music
import QtQuick
import Quickshell
import Quickshell.Services.Mpris

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 300
        CoverPlayer {
            id: card
            player: MprisController.activePlayer
        }
        %(card)s
    }
    function find(item, name) {
        for (const child of item.children) {
            const found = child.objectName === name ? child : harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    readonly property Item row: harness.find(card, "carryOn")
    property var opens: []
    Connections {
        target: card
        function onOpenChanged() { harness.opens.push(card.open); }
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function words() {
        return [harness.row.label, harness.row.subtitle, harness.row.tappable];
    }
    function queue() { // The songs of mpv's playlist, from the one that plays on
        return Music.queue.slice(Music.queueIndex).map(entry => entry.filename.split("/stream/")[1]);
    }
    function songs(...ids) {
        return ids.map(id => Music.songs.find(song => song.id === id));
    }
    function onShow(title) { // As the shell's mpv says what it plays on the bus, where the stand-in isn't
        MprisController.track = {trackTitle: title, trackArtist: "", trackArtUrl: "", length: 200, metadata: {}};
    }
    readonly property bool ready: Music.state === "ok" && Music.library.status === "ready" && Music.listing.status === "ready" && Music.sets.length > 0
    readonly property bool quiet: !Music.playing && !Music.carrying
    readonly property var warmUp: ({kind: "playlist", id: "p1"})

    property int step: 0
    readonly property var steps: [%(steps)s,
        [() => true, () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }]
    ]
    StepTimer {
        interval: 100
        running: Config.ready && ForkConfig.ready && Persistent.ready && harness.step < harness.steps.length
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
}
'''

# The second song of a playlist of four, as the shell is closed
PLAY = '''
        [() => true, () => Music.load()],
        [() => harness.ready, () => Music.playSongs(harness.songs("s1", "s2", "s3", "s4"), 0, "Warm-up", harness.warmUp)],
        [() => Music.last?.place === 1, () => Music.next()],
        [() => Music.last?.place === 2, () => {}]'''
# The second shell: what the row says, then a click on it
CLICK = '''
        [() => Music.last !== null, () => {
            harness.say("kept", harness.words());
            harness.row.tapped();
            harness.say("waits", harness.row.label);
        }]'''

SONGS = [{'id': f's{n}', 'title': f'Song {n}', 'artist': 'Paper Lanterns', 'artistId': '', 'album': '', 'albumId': '', 'duration': 200,
          'bpm': 0, 'cover': '', 'created': ''} for n in range(1, 5)]
SET = {'name': 'Evening', 'path': '/nonexistent/evening.wav', 'recorded': 0, 'seconds': 3600, 'tracks': [
    {'time': 0, 'artist': 'Artist', 'title': 'Opener', 'bpm': 126, 'key': '7A', 'file': ''},
    {'time': 400, 'artist': 'Artist', 'title': 'Second', 'bpm': 128, 'key': '8A', 'file': ''}]}
WORLD = {
    'library': {'state': 'ok', 'error': '', 'songs': SONGS, 'artists': [],
                'albums': [{'id': 'a1', 'name': 'First light', 'artist': 'Paper Lanterns', 'songCount': 2, 'cover': '', 'duration': 400}]},
    'playlists': {'state': 'ok', 'error': '', 'playlists': [{'id': 'p1', 'name': 'Warm-up', 'songCount': 4, 'duration': 800,
                                                             'readonly': False, 'cover': '', 'changed': ''}]},
    'sets': {'state': 'ok', 'error': '', 'sets': [SET]},
}
HELPER = '''#!/usr/bin/env python3
import json, sys
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': %(proxy)r}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    answer = json.load(open(%(world)r)).get(ask['command'], {'state': 'ok', 'error': '', 'songs': []})
    print(json.dumps(dict(answer, id=ask['id'])), flush=True)
'''
# With "sets then" in the world, that is its answer from the second time on
LIBRARY = '''#!/usr/bin/env python3
import json, sys
world = json.load(open(%(world)r))
print(json.dumps(world['sets'] if sys.argv[1] == 'sets' else {'state': 'unreachable', 'error': ''}))
if sys.argv[1] == 'sets' and 'sets then' in world:
    json.dump(dict(world, sets=world['sets then']), open(%(world)r, 'w'))
'''
MPV = '#!/bin/sh\nexec python3 %s "$@"\n'
NOTIFY = '#!/usr/bin/env python3\nimport json, sys\nopen(%r, "a").write(json.dumps(sys.argv[1:]) + "\\n")\n'


class CarryOnHarness(MusicPlayerHarness):
    CONFIG = {'library': {'music': True, 'navidromeUrl': 'http://navidrome.invalid'}}
    PLAYER = False
    TIMEOUT = 40  # Each of its two shells
    FIRST = PLAY
    THEN = None
    CARD = ''

    @classmethod
    def setUpClass(cls):
        if cls.THEN is None:
            raise unittest.SkipTest('the harness alone')
        cls.SHELL = HARNESS % {'steps': cls.FIRST, 'card': cls.CARD}
        super().setUpClass()

    def runtime_dir(self):  # Its own, as the player's socket is in it
        own = self.home / 'runtime'
        own.mkdir(mode=0o700, exist_ok=True)
        return own

    def change(self, world):  # What is different by the time the shell starts again
        pass

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        world, notify_log = tools / 'world.json', tools / 'notify.log'
        world.write_text(json.dumps(WORLD))
        notify_log.touch()
        (tools / 'mpv').write_text(MPV % (Path(__file__).parent / 'fake_mpv.py'))
        (tools / 'notify-send').write_text(NOTIFY % str(notify_log))
        for tool in ('mpv', 'notify-send'):
            (tools / tool).chmod(0o755)
        (self.config / 'scripts/music/navidrome.py').write_text(HELPER % {'proxy': PROXY, 'world': str(world)})
        (self.config / 'scripts/homeserver/library.py').write_text(LIBRARY % {'world': str(world)})
        self.enterContext(mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': ''}))
        super().run_once()
        first = self.values
        changed = json.loads(json.dumps(WORLD))
        self.change(changed)
        world.write_text(json.dumps(changed))
        (self.config / 'shell.qml').write_text(HARNESS % {'steps': self.THEN, 'card': self.CARD})
        self.values = {key: json.loads(value) for key, value in {**first, **self.run_harness()}.items()}
        self.notified = [json.loads(line)[2:] for line in notify_log.read_text().splitlines()]


class CarryOnTest(CarryOnHarness):
    FIRST = '''
        [() => true, () => {
            harness.say("nothing yet", harness.words());
            harness.row.tapped();
            harness.say("nothing to do", Music.carrying);
            Music.load();
        }],''' + PLAY.split('\n', 2)[2]
    THEN = CLICK + ''',
        [() => harness.queue().length === 3, () => {
            harness.say("carried on", [harness.queue(), Music.source]);
            Music.next();
        }],
        [() => Music.last.place === 3, () => {
            harness.say("as it plays", harness.row.label);
            Music.stop();
        }],
        [() => harness.quiet, () => {
            harness.say("after the next", harness.words());
            Music.playSongs(harness.songs("s3", "s4"), 1, "First light", {kind: "album", id: "a1"});
        }],
        [() => Music.last.name === "First light", () => Music.stop()],
        [() => harness.quiet, () => {
            harness.say("album", harness.words());
            Music.playSongs(harness.songs("s4"), 0, "");
        }],
        [() => Music.last.list === null, () => Music.stop()],
        [() => harness.quiet, () => {
            harness.say("song", harness.words());
            Music.playSet(Music.sets[0], 0);
        }],
        [() => Music.last.kind === "set", () => Music.command(["seek", 2530, "absolute"])],
        [() => Music.position === 2530 && Music.last.place === 2, () => Music.command(["advance", 30])],
        [() => Music.position === 2560, () => Music.togglePause()],
        [() => Music.last.at === 2560, () => Music.stop()],
        [() => harness.quiet, () => {
            harness.say("set", harness.words());
            harness.row.tapped();
        }],
        [() => Music.outbox.length > 0, () => {
            harness.say("set carried on", Music.outbox[0]);
            Music.stop();
        }]'''

    def test_with_nothing_ever_played_the_row_says_so_and_does_nothing(self):
        self.assertEqual(self.values['nothing yet'], ['Nothing playing', '', False])
        self.assertFalse(self.values['nothing to do'])

    def test_after_a_restart_a_click_plays_the_same_list_on_from_the_same_song(self):
        self.assertEqual(self.values['kept'], ['Carry on with Warm-up', 'Song 2 of 4', True])
        queue, source = self.values['carried on']
        self.assertEqual(queue, ['s2', 's3', 's4'])
        self.assertEqual((source['name'], source['list']), ('Warm-up', {'kind': 'playlist', 'id': 'p1'}))
        self.assertEqual(self.notified, [])

    def test_its_place_in_the_list_goes_on_and_its_words_hold_until_the_player_has_taken_over(self):
        self.assertEqual(self.values['waits'], 'Carry on with Warm-up')
        self.assertEqual(self.values['as it plays'], 'Carry on with Warm-up')
        self.assertEqual(self.values['after the next'], ['Carry on with Warm-up', 'Song 3 of 4', True])

    def test_an_album_is_named_and_a_song_of_no_list_by_its_own_title(self):
        self.assertEqual(self.values['album'], ['Carry on with First light', 'Song 2 of 2', True])
        self.assertEqual(self.values['song'], ['Carry on with Song 4', 'Paper Lanterns', True])

    def test_a_set_carries_on_from_where_it_was(self):
        self.assertEqual(self.values['set'], ['Carry on with the Evening set', 'Track 2 of 2 · at 42:40', True])
        self.assertEqual(self.values['set carried on'], ['loadfile', '/nonexistent/evening.wav', 'replace', -1, 'start=%4%2560'])


class GoneListTest(CarryOnHarness):
    THEN = CLICK + ''',
        [() => harness.quiet, () => harness.say("after", [harness.words(), Persistent.states.music.last])]'''

    def change(self, world):
        world['playlists']['playlists'] = []

    def test_a_list_that_is_gone_says_so_and_the_row_lets_go_of_it(self):
        self.assertEqual(self.notified, [["Couldn't play Warm-up", 'It is no longer there']])
        self.assertEqual(self.values['after'], [['Nothing playing', '', False], {}])


class GoneSongTest(CarryOnHarness):
    THEN = CLICK + ''',
        [() => harness.queue().length === 2, () => harness.say("carried on", harness.queue())]'''

    def change(self, world):
        del world['library']['songs'][1]

    def test_a_song_that_is_gone_says_so_and_the_next_one_plays(self):
        self.assertEqual(self.notified, [["Couldn't play Song 2", 'It is no longer there']])
        self.assertEqual(self.values['carried on'], ['s3', 's4'])


class GoneSetTest(CarryOnHarness):
    FIRST = '''
        [() => true, () => Music.load()],
        [() => harness.ready, () => Music.playSet(Music.sets[0], 0)],
        [() => Music.last?.kind === "set", () => {}]'''
    THEN = CLICK + ''',
        [() => harness.quiet, () => harness.say("after", harness.words())]'''

    def change(self, world):
        world['sets']['sets'] = []

    def test_a_set_that_is_gone_says_so_and_the_row_lets_go_of_it(self):
        self.assertEqual(self.values['kept'], ['Carry on with the Evening set', 'Track 1 of 2', True])
        self.assertEqual(self.notified, [["Couldn't play Evening", 'It is no longer there']])
        self.assertEqual(self.values['after'], ['Nothing playing', '', False])


class GoneFolderTest(CarryOnHarness):
    FIRST = GoneSetTest.FIRST
    THEN = '''
        [() => true, () => Music.load()],
        [() => Music.sets.length > 0, () => harness.row.tapped()],
        [() => !Music.carrying, () => harness.say("after", [harness.words(), Music.playing])]'''

    def change(self, world):  # Its drive goes once the shell has listed it
        world['sets then'] = {'state': 'not_configured', 'error': 'no sets folder at ~/Sets'}

    def test_a_set_whose_folder_has_gone_says_so_and_the_row_keeps_it_for_when_it_is_back(self):
        self.assertEqual(self.notified, [["Couldn't play Evening", 'no sets folder at ~/Sets']])
        self.assertEqual(self.values['after'], [['Carry on with the Evening set', 'Track 1 of 2', True], False])


class QuickRestartTest(CarryOnHarness):
    CARD = '''Connections {
            target: Music
            function onPositionChanged() { // The shell goes as mpv says the second song began
                if (Music.current?.id !== "s2" || Music.position !== 0)
                    return;
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }'''
    FIRST = '''
        [() => true, () => Music.load()],
        [() => harness.ready, () => Music.playSongs(harness.songs("s1", "s2", "s3", "s4"), 0, "Warm-up", harness.warmUp)],
        [() => Music.last?.place === 1, () => Music.command(["advance", 5])],
        [() => Music.position === 5, () => Music.next()],
        [() => false, () => {}]'''
    THEN = '''
        [() => Music.last !== null, () => harness.say("kept", harness.words())]'''

    def test_a_shell_closed_as_the_next_song_begins_offers_that_song(self):
        self.assertEqual(self.values['kept'], ['Carry on with Warm-up', 'Song 2 of 4', True])


class FailedStreamTest(CarryOnHarness):
    FIRST = PLAY + ''',
        [() => true, () => Music.playSongs([Object.assign({}, Music.songs[0], {id: "404", title: "Lost song"})], 0, "")],
        [() => Music.current?.id === "404", () => {}],
        [() => harness.quiet, () => {
            harness.say("after", harness.words());
            Music.playSongs(harness.songs("s1", "s2", "s3", "s4"), 2, "Warm-up", harness.warmUp);
        }],
        [() => Music.last.place === 3 && Music.last.count === 4, () => { // From a song into a set that can't be read
            Music.sets = [Object.assign({}, Music.sets[0], {path: "/nonexistent/404"})];
            Music.playSet(Music.sets[0], 0);
            harness.say("as the set is asked for", Music.last.kind);
        }],
        [() => harness.quiet, () => harness.say("after the set", harness.words())]'''
    THEN = '''
        [() => Music.last !== null, () => harness.say("kept", harness.words())]'''

    def test_a_song_that_never_began_leaves_the_last_one_that_did(self):
        for when, song in (('after', 2), ('after the set', 3), ('kept', 3)):
            self.assertEqual(self.values[when], ['Carry on with Warm-up', f'Song {song} of 4', True], when)
        self.assertEqual(self.values['as the set is asked for'], 'songs')


class CardHeightTest(CarryOnHarness):
    CARD = '''MusicPopup {
            id: popup
            hoverTarget: pill
        }
        MouseArea { id: pill }
        Connections {
            id: watch
            property var heights: []
            target: popup.item?.cardBackground ?? null
            function onHeightChanged() { watch.heights.push(popup.item.cardBackground.height); }
        }'''
    # The card's heights on the way, as something starts and then ends: with the keys driving, then with the pointer
    FIRST = '''
        [() => true, () => popup.togglePin()],
        [() => popup.item?.shown && popup.item.travel === 1, () => {
            KeyNav.focus(harness.find(popup.contentItem, "carryOn").plate);
            watch.heights = [];
            harness.onShow("Song 1");
        }],
        [() => card.open, () => {}], [() => true, () => {}], [() => true, () => {}], [() => true, () => {}],
        [() => true, () => {
            harness.say("keys", watch.heights);
            harness.say("focus", harness.find(popup.contentItem, "playButton").activeFocus);
            KeyNav.shown = false;
            watch.heights = [];
            harness.onShow("");
        }],
        [() => !card.open, () => {}], [() => true, () => {}], [() => true, () => {}], [() => true, () => {}],
        [() => true, () => harness.say("pointer", watch.heights)]'''
    THEN = '''
        [() => true, () => {}]'''

    def stub_bar_popups(self):  # The card's own frame, as its height is what is asked
        offscreen_popup_window(self.config)

    def test_from_the_keys_the_card_takes_the_players_height_at_once_as_the_player_does(self):
        self.assertEqual(len(self.values['keys']), 1, self.values)
        self.assertTrue(self.values['focus'], 'the play button has the keys the row had')

    def test_from_the_pointer_it_eases_there(self):
        self.assertGreater(len(self.values['pointer']), 2, self.values)


class OutOfReachTest(CarryOnHarness):
    THEN = CLICK + ''',
        [() => harness.quiet, () => harness.say("after", harness.words())]'''

    def change(self, world):
        world['library'] = {'state': 'unreachable', 'error': 'Navidrome is out of reach'}

    def test_with_navidrome_out_of_reach_it_says_why_and_the_row_keeps_it(self):
        self.assertEqual(self.notified, [["Couldn't play Warm-up", 'Navidrome is out of reach']])
        self.assertEqual(self.values['after'], ['Carry on with Warm-up', 'Song 2 of 4', True])


class OpenPlayerTest(CarryOnHarness):
    FIRST = PLAY + ''',
        [() => true, () => {
            harness.onShow("Song 2");
            harness.opens = [];
            harness.onShow(""); // Between two songs, its mpv still there
            Music.next();
        }],
        [() => Music.last.place === 3, () => {
            harness.onShow("Song 3");
            Music.togglePause();
            harness.say("the next song, then a pause", [card.open, harness.opens]);
            Music.stop();
            harness.onShow("");
        }],
        [() => harness.quiet, () => harness.say("ended", [card.open, harness.opens, harness.words()])]'''
    THEN = '''
        [() => true, () => {}]'''

    def test_the_player_stays_open_from_a_song_to_the_next_and_through_a_pause(self):
        self.assertEqual(self.values['the next song, then a pause'], [True, []])

    def test_it_folds_to_the_row_once_its_queue_ends(self):
        self.assertEqual(self.values['ended'], [False, [False], ['Carry on with Warm-up', 'Song 3 of 4', True]])


class OutsidePlayerTest(CarryOnHarness):
    PLAYER = True  # Another app's, playing its own song
    FIRST = '''
        [() => card.open, () => Music.load()],
        [() => harness.ready, () => {
            MprisController.activePlayer.next();
        }],
        [() => MprisController.track.trackTitle === "Wait", () => harness.say("outside", [card.open, Music.last, Persistent.states.music.last])]'''
    THEN = '''
        [() => card.open, () => harness.say("row behind it", harness.words())]'''

    def test_another_apps_player_shows_while_it_plays_and_is_never_kept(self):
        self.assertEqual(self.values['outside'], [True, None, {}])
        self.assertEqual(self.values['row behind it'], ['Nothing playing', '', False])


if __name__ == '__main__':
    unittest.main()
