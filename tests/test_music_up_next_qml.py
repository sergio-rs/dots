#!/usr/bin/env python3
"""The Music tab's Up next page (sidebarLeft/music/UpNextPage.qml) and the queue it shows (Music.upcoming), in
isolated, offscreen Quickshell: Music lists everything after the song playing and the music card its first three,
following mpv as it moves on; the pinned player's where-from chip opens the page in the tab, where the card's does
nothing, and the back arrow and a search leave it. On the page a tap plays that song, its ✕ takes only it out, Clear
takes out what follows the song playing and keeps what was played, the heading counts what is left, and Save as playlist names a new playlist of the songs
listed. A DJ set lists its tracks to come, a tap seeking there, with nothing to save, clear or take out; one song with
nothing after it, and nothing playing, each say so in one line. mpv is tests/fake_mpv.py, which speaks mpv's IPC and
plays nothing; Navidrome is a stand-in helper; the player on the bus is the tests' fake MPRIS one playing the stand-in's
stream. Nothing plays and nothing reaches a server. The look is for the running shell.
Run with: python3 tests/run.py music_up_next
"""
import json
import unittest

from test_music_report_plays_qml import MusicReportHarness

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.music
import qs.modules.ii.sidebarLeft.music
import QtQuick
import QtTest
import Quickshell
import Quickshell.Services.Mpris

ShellRoot {
    id: harness
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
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
    function named(item, name) {
        return harness.find(item, found => found.objectName === name);
    }
    function song(n) {
        return { id: "s" + n, title: "Song s" + n, artist: "Artist", duration: 200 + n, bpm: 140, cover: "", format: n === 3 ? "mp3" : "flac" };
    }
    readonly property var set: ({ name: "Closing set", path: "/nonexistent/closing.wav", recorded: 0, seconds: 900, tracks: [
        { time: 0, artist: "Artist", title: "Opener", bpm: 126, key: "7A", file: "" },
        { time: 400, artist: "Artist", title: "Middle", bpm: 128, key: "8A", file: "" },
        { time: 845, artist: "Artist", title: "Closer", bpm: 130, key: "9A", file: "" }] })
    function on(id) {
        return Music.queue[Music.queueIndex]?.filename === Music.proxy + "/stream/" + id;
    }
    function titles(rows) {
        return rows.map(row => row.title);
    }

    TestCase { id: pointer; when: false }
    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 900
        Loader {
            id: tab
            anchors.fill: parent
            active: false
            sourceComponent: MusicTab {}
        }
    }
    FloatingWindow {
        implicitWidth: 800
        implicitHeight: 900
        MusicPopup { id: popup; maxContentHeight: 800 }
    }
    readonly property Item page: tab.item ? harness.named(tab.item, "page-upNext") : null
    readonly property Item tabChip: tab.item ? harness.named(harness.named(tab.item, "musicTabPlayer"), "fromChip") : null
    readonly property Item cardPlayer: harness.find(popup.contentItem, item => item.coverSize !== undefined)
    property int cardAsked: 0
    // The page's rows, the list's delegates: those it shows top to bottom, and those it has let go (index -1)
    function slots() {
        const found = [];
        const collect = item => {
            if (item.popupRowsSegmented === true && item.row !== undefined && item.item)
                found.push(item);
            for (const child of item.children)
                collect(child);
        };
        collect(harness.page);
        return found;
    }
    function rows() {
        return harness.slots().filter(slot => slot.index >= 0).sort((a, b) => a.index - b.index).map(slot => slot.item);
    }
    function goneShown() { // A row taken out still drawn
        return harness.slots().filter(slot => slot.index < 0 && slot.visible).length;
    }
    // The rows taken out have slid away (StyledListView's remove), or 3 s passed and one is left drawn
    property int waited: 0
    function settled() {
        if (harness.goneShown() === 0 || harness.waited >= 30) {
            harness.waited = 0;
            return true;
        }
        harness.waited++;
        return false;
    }
    function row(label) {
        return harness.rows().find(row => row.label === label);
    }
    function shownRows() {
        return harness.rows().map(row => [row.song !== undefined ? "song" : "track", row.label, row.value,
            row.song !== undefined && harness.named(row, "removeSong").visible, row.selected]);
    }
    // What the page says around its rows: the heading's note, its two buttons, the one line in the list's place
    function about() {
        const empty = harness.named(harness.page, "upNextEmpty");
        return { visible: harness.page.visible, gone: harness.goneShown(), note: harness.named(harness.page, "upNextHeading").note,
            save: harness.named(harness.page, "saveQueue").visible, clear: harness.named(harness.page, "clearQueue").visible,
            line: empty.visible ? empty.text : "" };
    }
    function cardRows() { // The music card's Up next rows, as it draws them
        const rows = [];
        const walk = item => {
            if (item.entry !== undefined && item.label !== undefined)
                rows.push(item.label);
            for (const child of item.children)
                walk(child);
        };
        walk(popup.contentItem);
        return rows;
    }
    function shownPage() {
        return ["page-playlists", "page-albums", "page-songs", "page-sets", "page-search", "page-upNext"].filter(name => harness.named(tab.item, name).visible);
    }

    Component.onCompleted: {
        Music.load();
        LeftSidebar.open("music");
    }
    property int step: 0
    readonly property var steps: [
        [() => Music.state === "ok" && Mpris.players.values.length > 0, () => {
            tab.active = true;
            harness.cardPlayer.queueRequested.connect(() => harness.cardAsked++);
            Music.playSongs([1, 2, 3, 4, 5, 6, 7, 8].map(harness.song), 0, "Warm-up");
        }],
        [() => harness.on("s1") && Music.queue.length === 8, () => {
            harness.say("queue at the start", [harness.titles(Music.upcoming), harness.titles(Music.upNext)]);
            Music.next();
        }],
        [() => harness.on("s2"), () => {
            harness.say("queue after next", [harness.titles(Music.upcoming), harness.titles(Music.upNext)]);
            const cardChip = harness.named(harness.cardPlayer, "fromChip");
            harness.say("chips", [[cardChip.visible, cardChip.enabled], [harness.tabChip.visible, harness.tabChip.enabled]]);
            pointer.mouseClick(cardChip);
            harness.say("card chip clicked", [harness.cardAsked, harness.shownPage()]);
            pointer.mouseClick(harness.tabChip);
        }],
        [() => harness.page.visible && harness.rows().length === 6, () => {
            harness.say("opened", [harness.about(), harness.shownRows(), harness.named(tab.item, "sections").visible]);
            pointer.mouseClick(harness.row("Song s4"), 10, harness.row("Song s4").height / 2);
        }],
        [() => harness.on("s4") && harness.rows().length === 4, () => {
            harness.say("tapped", [Music.queue.length, harness.about(), harness.shownRows()]);
            pointer.mouseClick(harness.named(harness.row("Song s6"), "removeSong"));
        }],
        [() => Music.queue.length === 7 && harness.rows().length === 3, () => {
            harness.say("removed", [harness.on("s4"), Music.queue.map(entry => entry.filename.split("/stream/")[1]), harness.about(), harness.shownRows(),
                harness.cardRows()]);
            harness.row("Song s5").menuRequested();
            const menu = harness.named(tab.item, "itemMenu");
            harness.say("song menu", [menu.shown, menu.anchorItem === harness.row("Song s5")]);
            menu.close();
            pointer.mouseClick(harness.named(harness.page, "saveQueue"));
        }],
        [() => !harness.page.visible && harness.named(tab.item, "page-playlists").visible, () => {
            const playlists = harness.named(tab.item, "page-playlists");
            harness.say("saved", [Music.section, harness.shownPage(), playlists.naming, Array.from(playlists.namingSongs), Music.queue.length]);
            pointer.mouseClick(harness.tabChip);
        }],
        [() => harness.page.visible && harness.rows().length === 3, () => {
            pointer.mouseClick(harness.row("Song s7"), 10, harness.row("Song s7").height / 2); // Its place in mpv's playlist moved with the ✕
        }],
        [() => harness.on("s7") && harness.rows().length === 1, () => {
            harness.say("tapped after a removal", [harness.shownRows()]);
            Music.playNext(harness.song(2));
            Music.playNext(harness.song(1));
        }],
        [() => harness.rows().length === 3, () => {
            pointer.mouseClick(harness.named(harness.page, "clearQueue"));
        }],
        [() => Music.queue.length === 6 && harness.settled(), () => {
            harness.say("cleared", [harness.on("s7"), harness.about(), harness.rows().length, Music.queue.map(entry => entry.filename.split("/stream/")[1])]);
            pointer.mouseClick(harness.named(harness.page, "backButton"));
        }],
        [() => !harness.page.visible, () => {
            harness.say("back", [harness.shownPage(), harness.named(tab.item, "sections").visible]);
            pointer.mouseClick(harness.tabChip);
        }],
        [() => harness.page.visible, () => {
            harness.named(tab.item, "musicSearch").text = "song";
        }],
        [() => harness.named(tab.item, "page-search").visible, () => {
            harness.say("typed", harness.shownPage());
            harness.named(tab.item, "musicSearch").text = "";
            Music.sets = [harness.set];
            Music.playSet(harness.set, 0);
        }],
        [() => Music.set !== null && Music.queue[0]?.filename === harness.set.path, () => pointer.mouseClick(harness.tabChip)],
        [() => harness.page.visible && harness.rows().length === 2, () => {
            harness.say("set", [harness.about(), harness.shownRows()]);
            pointer.mouseClick(harness.row("Closer"), 10, harness.row("Closer").height / 2);
        }],
        [() => Music.position === 845 && harness.settled(), () => {
            harness.say("set tapped", [Music.setTrack, harness.about(), harness.rows().length]);
            Music.playSongs([harness.song(1)], 0, "");
        }],
        [() => harness.on("s1") && Music.source?.kind === "songs" && harness.settled(), () => {
            harness.say("one song", harness.about());
            Music.stop();
        }],
        [() => !Music.playing && Music.source === null && harness.settled(), () => {
            harness.say("nothing playing", harness.about());
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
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
}
'''


class MusicUpNextTest(MusicReportHarness):
    SHELL = HARNESS

    def run_once(self):
        super().run_once()
        self.asked = [json.loads(line) for line in self.helper_log.read_text().splitlines()]

    def test_music_lists_everything_after_the_song_playing_and_the_card_its_first_three(self):
        upcoming, up_next = self.values['queue at the start']
        self.assertEqual(upcoming, [f'Song s{n}' for n in range(2, 9)])
        self.assertEqual(up_next, ['Song s2', 'Song s3', 'Song s4'])

    def test_both_follow_the_queue_as_it_moves_on(self):
        upcoming, up_next = self.values['queue after next']
        self.assertEqual(upcoming, [f'Song s{n}' for n in range(3, 9)])
        self.assertEqual(up_next, ['Song s3', 'Song s4', 'Song s5'])

    def test_the_players_chip_opens_the_page_in_the_tab_and_the_cards_does_nothing(self):
        card, in_tab = self.values['chips']
        self.assertEqual(card, [True, False])
        self.assertEqual(in_tab, [True, True])
        self.assertEqual(self.values['card chip clicked'], [0, ['page-playlists']])
        page, rows, sections = self.values['opened']
        self.assertTrue(page['visible'])
        self.assertFalse(sections)  # Gone a level down, where the way back is

    def test_the_page_lists_the_queue_as_song_rows_with_a_cross_and_none_selected(self):
        page, rows, _ = self.values['opened']
        self.assertEqual(page, {'visible': True, 'gone': 0, 'note': '6 songs · from Warm-up', 'save': True, 'clear': True, 'line': ''})
        self.assertEqual(rows, [['song', f'Song s{n}', f'140 · 3:2{n}', True, False] for n in range(3, 9)])

    def test_a_tap_plays_that_song_and_the_count_follows(self):
        length, page, rows = self.values['tapped']
        self.assertEqual(length, 8)  # Nothing taken out: the songs before it stay behind it
        self.assertEqual(page['note'], '4 songs · from Warm-up')
        self.assertEqual([row[1] for row in rows], ['Song s5', 'Song s6', 'Song s7', 'Song s8'])

    def test_the_cross_takes_out_only_that_song(self):
        playing, queue, page, rows, card = self.values['removed']
        self.assertTrue(playing)
        self.assertEqual(queue, ['s1', 's2', 's3', 's4', 's5', 's7', 's8'])
        self.assertEqual(page['note'], '3 songs · from Warm-up')
        self.assertEqual([row[1] for row in rows], ['Song s5', 'Song s7', 'Song s8'])
        self.assertEqual(card, ['Song s5', 'Song s7', 'Song s8'])  # The music card's three follow it

    def test_a_tap_after_a_removal_plays_the_song_tapped(self):
        self.assertEqual(self.values['tapped after a removal'], [[['song', 'Song s8', '140 · 3:28', True, False]]])

    def test_a_right_click_opens_the_tabs_song_menu_beside_the_row(self):
        self.assertEqual(self.values['song menu'], [True, True])

    def test_save_as_playlist_names_a_new_playlist_of_the_songs_listed(self):
        section, shown, naming, songs, queue = self.values['saved']
        self.assertEqual((section, shown, naming), ('playlists', ['page-playlists'], True))
        self.assertEqual(songs, ['s5', 's7', 's8'])
        self.assertEqual(queue, 7)  # The queue itself stays as it was

    def test_clear_takes_out_what_follows_and_keeps_what_was_played(self):
        playing, page, rows, queue = self.values['cleared']
        self.assertTrue(playing)
        self.assertEqual(queue, ['s1', 's2', 's3', 's4', 's5', 's7'])  # Previous still has them
        self.assertEqual(rows, 0)
        self.assertEqual(page, {'visible': True, 'gone': 0, 'note': '', 'save': False, 'clear': False, 'line': 'Nothing queued after this song'})

    def test_the_back_arrow_returns_to_the_section(self):
        self.assertEqual(self.values['back'], [['page-playlists'], True])

    def test_typing_a_search_leaves_the_page_for_the_search(self):
        self.assertEqual(self.values['typed'], ['page-search'])

    def test_a_set_lists_its_tracks_to_come_with_nothing_to_save_clear_or_take_out(self):
        page, rows = self.values['set']
        self.assertEqual(page, {'visible': True, 'gone': 0, 'note': '2 tracks · from Closing set', 'save': False, 'clear': False, 'line': ''})
        self.assertEqual(rows, [['track', 'Middle', '6:40 · 128 · 8A', False, False], ['track', 'Closer', '14:05 · 130 · 9A', False, False]])

    def test_a_tap_on_a_sets_track_seeks_there(self):
        track, page, rows = self.values['set tapped']
        self.assertEqual((track, rows), (2, 0))
        self.assertEqual(page['line'], "This is the set's last track")

    def test_one_song_with_nothing_after_it_says_so_and_offers_nothing(self):
        self.assertEqual(self.values['one song'], {'visible': True, 'gone': 0, 'note': '', 'save': False, 'clear': False, 'line': 'Nothing queued after this song'})

    def test_with_nothing_playing_the_page_stays_and_says_so(self):
        self.assertEqual(self.values['nothing playing'], {'visible': True, 'gone': 0, 'note': '', 'save': False, 'clear': False, 'line': 'Nothing is playing'})

    def test_nothing_is_written_to_navidrome(self):
        writes = {'create', 'add', 'remove', 'save', 'delete', 'star'}
        self.assertEqual([ask for ask in self.asked if ask['command'] in writes], [])


if __name__ == '__main__':
    unittest.main()
