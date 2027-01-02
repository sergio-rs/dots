#!/usr/bin/env python3
"""The Music tab's filter chips (sidebarLeft/music/SongFilter.qml, SongFilterChips.qml) in isolated, offscreen
Quickshell, with a made-up library set on the services (no helper, no mpv: what would play is read from the service's
outbox). Over Songs and an open playlist, each chip narrows the list and its line's count, two kinds narrow together,
Lossless and Lossy exclude each other, the BPM and Genre chips open a menu of bands and genres with how many each
would show, and picking one narrows the list and names it on the chip; an artist picked shows as a chip a click clears; a list the chips empty says so with a way to
clear them; a tap on a row of a narrowed list plays what shows in the order shown, as does a playlist's Play; Songs
keeps its chips over a sidebar closed and opened, and a playlist's reset when another opens. The look and the gaps
are for the renders (AGENTS.md, "What not to test").

Run with: python3 tests/run.py music_filter
"""
import json
import os
import shutil
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft.music
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: h
    function named(item, name) {
        const result = item.objectName === name ? [item] : [];
        for (const child of item.children)
            result.push(...h.named(child, name));
        return result;
    }
    function in_(pageName, name) {
        return h.named(h.named(page.item, pageName)[0], name)[0];
    }
    function texts(item) {
        const result = typeof item.text === "string" && item.visible ? [item.text] : [];
        for (const child of item.children)
            result.push(...h.texts(child));
        return result;
    }
    // Offscreen there is no polish pass: a list lays out the rows it now holds when asked
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        item.now?.(); // A row whose turn to be built is to come (TurnLoader)
        for (const child of item.children)
            h.settle(child);
    }
    // A page's song rows top to bottom, by title; a row the list is taking out slides away at index -1
    function rows(pageName) {
        h.settle(page.item);
        const found = [];
        const walk = item => {
            if (item.song !== undefined && typeof item.played === "function" && item.visible && item.place >= 0) // Not one going (-1)
                found.push(item);
            for (const child of item.children)
                walk(child);
        };
        walk(h.named(page.item, pageName)[0]);
        return found.sort((a, b) => a.place - b.place).map(row => row.song.title);
    }
    function row(pageName, title) {
        h.settle(page.item);
        const found = [];
        const walk = item => {
            if (item.song?.title === title && typeof item.played === "function" && item.visible && item.place >= 0)
                found.push(item);
            for (const child of item.children)
                walk(child);
        };
        walk(h.named(page.item, pageName)[0]);
        return found[0];
    }
    function line(pageName) {
        return h.texts(h.named(page.item, pageName)[0]).filter(text => text.includes("songs · ") || text.includes("song · "));
    }
    // Each filter chip as it reads: its label, its count, whether it's on
    function chips(pageName) {
        return ["filterLiked", "filterLossless", "filterLossy", "filterBpm", "filterGenre"].map(name => {
            const chip = h.in_(pageName, name);
            return [chip.label, chip.count, chip.toggled];
        });
    }
    function click(item) {
        pointer.mouseClick(item, item.width / 2, item.height / 2, Qt.LeftButton);
    }
    function chip(pageName, name) {
        h.click(h.in_(pageName, name));
    }
    readonly property Item menu: page.item ? h.named(page.item, "itemMenu")[0] : null
    // The menu a chip opened: whether it's open beside that chip, its title, and each entry's icon, text and count
    function menuOf(pageName, name) {
        return [h.menu.shown, h.menu.anchorItem === h.in_(pageName, name), h.menu.title, h.menu.entries.map(entry => [entry.icon, entry.text, entry.note])];
    }
    function choose(text) {
        h.menu.choose(h.menu.entries.find(entry => entry.text === text));
    }
    function played() { // What the last list played: the song it starts with (replace), then those after it (append)
        return Music.outbox.filter(args => args[0] === "loadfile").map(args => [args[2], args[1].split("/stream/")[1]]);
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function song(id, title, bpm, format, genre, artist) {
        // s1 the newest; Charlie newer than Delta by a fraction of a second Navidrome trims (as text, Delta's sorts
        // after), and Echo and Foxtrot one moment, so by title
        const created = { s3: "2026-12-03T10:00:00.94Z", s4: "2026-12-03T10:00:00.9Z", s5: "2026-12-01T10:00:00Z", s6: "2026-12-01T10:00:00Z" };
        return { id, title, artist: artist ?? "Artist", artistId: artist ? "ar2" : "ar1", album: "Album", albumId: "al1", duration: 300, bpm, cover: "",
            created: created[id] ?? `2026-12-0${7 - Number(id.slice(1))}T10:00:00Z`, genre, year: 0, format, track: 0 };
    }
    readonly property var alpha: h.song("s1", "Alpha", 128, "flac", "Dub Techno")
    readonly property var bravo: h.song("s2", "Bravo", 132, "mp3", "Hard Techno")
    readonly property var charlie: h.song("s3", "Charlie", 140, "flac", "Hard Techno") // On a band's edge: 140 is 140–144's
    readonly property var delta: h.song("s4", "Delta", 0, "opus", "")
    readonly property var echo: h.song("s5", "Echo", 143, "mp3", "Hard Techno")
    readonly property var foxtrot: h.song("s6", "Foxtrot", 150, "", "Hypnotic Techno", "Nova")

    TestCase { id: pointer; when: false }
    FloatingWindow {
        implicitWidth: 640
        implicitHeight: 900
        Loader {
            id: page
            anchors.fill: parent
            active: false
            sourceComponent: MusicTab {}
        }
    }

    property int step: 0
    readonly property var steps: [
        () => {
            Music.state = "ok";
            Music.proxy = "http://proxy.invalid";
            Music.songs = [h.foxtrot, h.echo, h.delta, h.charlie, h.bravo, h.alpha]; // Not by title: the rows are sorted
            Music.favourites = [h.alpha, h.charlie];
            Music.section = "songs";
            LeftSidebar.open("music");
            page.active = true;
        },
        () => {
            h.say("songs at rest", [h.rows("page-songs"), h.line("page-songs"), h.chips("page-songs")]);
            const library = h.named(page.item, "page-songs")[0];
            library.selection.toggle("songs", Music.songs, 0);
            h.say("picked before a chip", library.selection.active);
            h.chip("page-songs", "filterLiked");
        },
        () => {
            h.say("picked after a chip", h.named(page.item, "page-songs")[0].selection.active);
            h.say("liked", [h.rows("page-songs"), h.line("page-songs"), h.chips("page-songs")]);
            h.chip("page-songs", "filterLiked");
        },
        () => {
            h.chip("page-songs", "filterLossy");
        },
        () => {
            h.say("lossy", [h.rows("page-songs"), h.line("page-songs"), h.chips("page-songs")]);
            h.chip("page-songs", "filterLossless");
        },
        () => {
            h.say("lossless after lossy", [h.rows("page-songs"), h.chips("page-songs")]);
            h.chip("page-songs", "filterLossless");
        },
        () => {
            h.say("lossless off", [h.rows("page-songs"), h.chips("page-songs")]);
            h.chip("page-songs", "filterBpm");
        },
        () => {
            h.say("bpm menu", h.menuOf("page-songs", "filterBpm"));
            h.choose("140–144");
        },
        () => {
            h.say("a band", [h.rows("page-songs"), h.line("page-songs"), h.chips("page-songs")]);
            h.chip("page-songs", "filterLossy");
        },
        () => {
            h.say("a band and lossy", [h.rows("page-songs"), h.line("page-songs"), h.chips("page-songs")]);
            h.chip("page-songs", "filterBpm");
        },
        () => {
            h.say("bpm menu narrowed", h.menuOf("page-songs", "filterBpm"));
            h.choose("Any BPM");
        },
        () => {
            h.say("any band", [h.rows("page-songs"), h.chips("page-songs")]);
            h.chip("page-songs", "filterLossy");
        },
        () => {
            h.chip("page-songs", "filterGenre");
        },
        () => {
            h.say("genre menu", h.menuOf("page-songs", "filterGenre"));
            h.choose("Hard Techno");
        },
        () => {
            h.say("a genre", [h.rows("page-songs"), h.line("page-songs"), h.chips("page-songs")]);
            h.say("a genre with no song left", SongFilter.genreEntries({ genre: "Hard Techno" }, [h.alpha], () => {})
                .map(entry => [entry.icon, entry.text, entry.note]));
            const written = ["hardgroove", "Hardgroove", "HARDGROOVE", "Hardgroove", "House"].map((genre, n) => h.song("s" + (n + 1), genre, 0, "", genre));
            const entries = filter => SongFilter.genreEntries(filter, written, () => {}).map(entry => [entry.icon, entry.text, entry.note]);
            h.say("one genre written three ways", [entries({}), entries({ genre: "HARDGROOVE" }), SongFilter.apply({ genre: "Hardgroove" }, written).length]);
            h.chip("page-songs", "filterLiked");
            h.chip("page-songs", "filterLossy");
        },
        () => {
            const empty = h.in_("page-songs", "filteredOut");
            h.say("emptied", [h.rows("page-songs"), h.line("page-songs"), empty.visible, empty.label]);
            h.click(h.in_("page-songs", "clearFilters"));
        },
        () => {
            h.say("cleared", [h.rows("page-songs"), h.line("page-songs"), h.chips("page-songs"), h.in_("page-songs", "filteredOut").visible]);
            h.named(page.item, "page-songs")[0].filter = SongFilter.picked({}, "artist", { id: "ar2", name: "Nova" }); // As the search's artist sets it
        },
        () => {
            const artist = h.in_("page-songs", "filterArtist");
            h.say("an artist", [h.rows("page-songs"), h.line("page-songs"), [artist.visible, artist.kind, artist.label]]);
            h.click(artist);
        },
        () => {
            h.say("artist cleared", [h.rows("page-songs"), h.in_("page-songs", "filterArtist").visible]);
            h.chip("page-songs", "filterLossy");
        },
        () => {
            GlobalStates.sidebarLeftOpen = false;
        },
        () => {
            LeftSidebar.open("music");
        },
        () => {
            h.say("reopened", [h.rows("page-songs"), h.chips("page-songs")]);
            Music.outbox = [];
            h.click(h.row("page-songs", "Delta"));
            h.say("tapped in songs", h.played()); // At once: with no mpv to take them, the player's end clears them
            Music.playlist = { id: "p1", name: "Warm-up", readonly: false, songs: [h.echo, h.alpha, h.bravo, h.charlie] };
            Music.section = "playlists";
        },
        () => {
            h.named(page.item, "musicSearch")[0].text = "ch";
        },
        () => {
            h.say("playlist typed", [h.rows("page-playlists"), h.line("page-playlists"), h.chips("page-playlists")]);
            h.chip("page-playlists", "filterLossy");
        },
        () => {
            h.say("playlist lossy", [h.rows("page-playlists"), h.line("page-playlists"), h.chips("page-playlists")]);
            h.chip("page-playlists", "filterLiked");
        },
        () => {
            const empty = h.in_("page-playlists", "filteredOut");
            h.say("playlist emptied", [h.rows("page-playlists"), empty.visible, empty.label, h.in_("page-playlists", "clearFilters").visible]);
            h.click(h.in_("page-playlists", "clearFilters"));
        },
        () => {
            h.say("playlist cleared", [h.rows("page-playlists"), h.named(page.item, "musicSearch")[0].text, h.chips("page-playlists")]);
            h.named(page.item, "musicSearch")[0].text = "zulu";
        },
        () => {
            const empty = h.in_("page-playlists", "filteredOut");
            h.say("playlist typed only", [empty.visible, empty.label, h.in_("page-playlists", "clearFilters").visible]);
            h.named(page.item, "musicSearch")[0].text = "";
            h.chip("page-playlists", "filterLossy");
        },
        () => {
            Music.outbox = [];
            // Called, not clicked: offscreen, the action row isn't laid out again once Shuffle comes back beside Play
            h.in_("page-playlists", "playPlaylist").clicked();
            h.say("playlist play", [h.rows("page-playlists"), h.played()]);
            Music.outbox = [];
            h.click(h.row("page-playlists", "Bravo"));
            h.say("tapped in a playlist", h.played());
            Music.playlist = { id: "p2", name: "Peak", readonly: false, songs: [h.alpha, h.bravo] };
        },
        () => {
            h.say("another playlist", [h.rows("page-playlists"), h.chips("page-playlists")]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 500
        running: Config.ready
        onFired: h.steps[h.step++]()
    }
}
'''

# Each chip as [label, count, on]: Liked, Lossless and Lossy with how many a tap would show, then BPM and Genre
AT_REST = [['Liked', '', False], ['Lossless', '2', False], ['Lossy', '3', False], ['BPM', '', False], ['Genre', '', False]]


class MusicFilterTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        # A player that ends at once in place of the machine's mpv, which could open its socket before a step read the
        # outbox, and take what that step played
        tools = self.home / 'bin'
        tools.mkdir()
        (tools / 'mpv').write_text('#!/bin/sh\nexit 0\n')
        (tools / 'mpv').chmod(0o755)
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'}):
            self.values = self.run_harness()

    def seen(self, key):
        return json.loads(self.values[key])

    def test_songs_show_all_at_rest_with_a_count_on_lossless_and_lossy(self):
        self.assertEqual(self.seen('songs at rest'), [['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot'],
                                                      ['6 songs · Recently added, newest first'], AT_REST],
                         'a song of unknown format (Foxtrot) is in neither count')

    def test_liked_narrows_the_songs_and_the_line(self):
        self.assertEqual(self.seen('liked'), [['Alpha', 'Charlie'], ['2 of 6 songs · Recently added, newest first'],
                                              [['Liked', '', True], ['Lossless', '2', False], ['Lossy', '0', False],
                                               ['BPM', '', False], ['Genre', '', False]]])

    def test_a_chip_ends_the_selection(self):
        self.assertEqual([self.seen('picked before a chip'), self.seen('picked after a chip')], [True, False])

    def test_lossy_narrows_and_lossless_takes_its_place(self):
        self.assertEqual(self.seen('lossy'), [['Bravo', 'Delta', 'Echo'], ['3 of 6 songs · Recently added, newest first'],
                                              [['Liked', '', False], ['Lossless', '2', False], ['Lossy', '3', True],
                                               ['BPM', '', False], ['Genre', '', False]]])
        self.assertEqual(self.seen('lossless after lossy'), [['Alpha', 'Charlie'],
                                                             [['Liked', '', False], ['Lossless', '2', True], ['Lossy', '3', False],
                                                              ['BPM', '', False], ['Genre', '', False]]])
        self.assertEqual(self.seen('lossless off'), [['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot'], AT_REST])

    def test_the_bpm_chip_opens_its_bands_with_counts_beside_it(self):
        self.assertEqual(self.seen('bpm menu'), [True, True, 'BPM', [
            ['check', 'Any BPM', '6'], ['', 'Under 130', '1'], ['', '130–134', '1'], ['', '140–144', '2'],
            ['', '150 and up', '1'], ['', 'No BPM tag', '1']]], 'only the bands that hold songs')

    def test_a_band_narrows_and_names_itself_on_the_chip(self):
        self.assertEqual(self.seen('a band'), [['Charlie', 'Echo'], ['2 of 6 songs · Recently added, newest first'],
                                               [['Liked', '', False], ['Lossless', '1', False], ['Lossy', '1', False],
                                                ['140–144 BPM', '', True], ['Genre', '', False]]])

    def test_two_kinds_narrow_together(self):
        self.assertEqual(self.seen('a band and lossy'), [['Echo'], ['1 of 6 songs · Recently added, newest first'],
                                                         [['Liked', '', False], ['Lossless', '1', False], ['Lossy', '1', True],
                                                          ['140–144 BPM', '', True], ['Genre', '', False]]])

    def test_the_bpm_menu_counts_with_the_other_chips_and_keeps_the_band_picked(self):
        self.assertEqual(self.seen('bpm menu narrowed'), [True, True, 'BPM', [
            ['', 'Any BPM', '3'], ['', '130–134', '1'], ['check', '140–144', '1'], ['', 'No BPM tag', '1']]])
        self.assertEqual(self.seen('any band'), [['Bravo', 'Delta', 'Echo'],
                                                 [['Liked', '', False], ['Lossless', '2', False], ['Lossy', '3', True],
                                                  ['BPM', '', False], ['Genre', '', False]]])

    def test_the_genre_chip_lists_the_genres_most_songs_first_then_by_name(self):
        self.assertEqual(self.seen('genre menu'), [True, True, 'Genre', [
            ['check', 'Any genre', '6'], ['', 'Hard Techno', '3'], ['', 'Dub Techno', '1'], ['', 'Hypnotic Techno', '1']]])
        self.assertEqual(self.seen('a genre'), [['Bravo', 'Charlie', 'Echo'], ['3 of 6 songs · Recently added, newest first'],
                                                [['Liked', '', False], ['Lossless', '1', False], ['Lossy', '2', False],
                                                 ['BPM', '', False], ['Hard Techno', '', True]]])

    def test_a_genre_written_several_ways_is_one(self):
        self.assertEqual(self.seen('one genre written three ways'), [
            [['check', 'Any genre', '5'], ['', 'Hardgroove', '4'], ['', 'House', '1']],
            [['', 'Any genre', '5'], ['check', 'HARDGROOVE', '4'], ['', 'House', '1']], 4])

    def test_the_genre_picked_stays_in_its_menu_with_no_song_left(self):
        self.assertEqual(self.seen('a genre with no song left'),
                         [['', 'Any genre', '1'], ['', 'Dub Techno', '1'], ['check', 'Hard Techno', '0']])

    def test_a_filter_that_empties_songs_says_so_and_clears(self):
        self.assertEqual(self.seen('emptied'), [[], ['0 of 6 songs · Recently added, newest first'], True, 'No song matches the filters'])
        self.assertEqual(self.seen('cleared'), [['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot'],
                                                ['6 songs · Recently added, newest first'], AT_REST, False])

    def test_an_artist_narrows_the_songs_as_an_input_chip_with_their_name_and_its_click_clears_it(self):
        self.assertEqual(self.seen('an artist'), [['Foxtrot'], ['1 of 6 songs · Recently added, newest first'], [True, 'input', 'Nova']])
        self.assertEqual(self.seen('artist cleared'), [['Alpha', 'Bravo', 'Charlie', 'Delta', 'Echo', 'Foxtrot'], False])

    def test_songs_keep_their_chips_over_a_sidebar_closed_and_opened(self):
        self.assertEqual(self.seen('reopened'), [['Bravo', 'Delta', 'Echo'],
                                                 [['Liked', '', False], ['Lossless', '2', False], ['Lossy', '3', True],
                                                  ['BPM', '', False], ['Genre', '', False]]])

    def test_a_tap_on_a_narrowed_song_plays_what_shows_in_its_order(self):
        self.assertEqual(self.seen('tapped in songs'), [['replace', 's4'], ['append', 's5']])

    def test_a_playlists_chips_count_and_narrow_what_is_typed(self):
        self.assertEqual(self.seen('playlist typed'), [['Echo', 'Charlie'], ['2 of 4 songs · Your order'],
                                                       [['Liked', '', False], ['Lossless', '1', False], ['Lossy', '1', False],
                                                        ['BPM', '', False], ['Genre', '', False]]])
        self.assertEqual(self.seen('playlist lossy'), [['Echo'], ['1 of 4 songs · Your order'],
                                                       [['Liked', '', False], ['Lossless', '1', False], ['Lossy', '1', True],
                                                        ['BPM', '', False], ['Genre', '', False]]])

    def test_a_playlist_the_chips_empty_says_both_and_clears_the_chips_only(self):
        self.assertEqual(self.seen('playlist emptied'), [[], True, 'No song in it has “ch” and matches the filters', True])
        self.assertEqual(self.seen('playlist cleared'), [['Echo', 'Charlie'], 'ch',
                                                         [['Liked', '', False], ['Lossless', '1', False], ['Lossy', '1', False],
                                                          ['BPM', '', False], ['Genre', '', False]]])
        self.assertEqual(self.seen('playlist typed only'), [True, 'No song in it has “zulu”', False], 'nothing to clear')

    def test_a_playlists_play_and_a_tap_play_what_shows(self):
        self.assertEqual(self.seen('playlist play'), [['Echo', 'Bravo'], [['replace', 's5'], ['append', 's2']]])
        self.assertEqual(self.seen('tapped in a playlist'), [['replace', 's2']])

    def test_another_playlist_opens_with_no_chip_on(self):
        self.assertEqual(self.seen('another playlist'), [['Alpha', 'Bravo'],
                                                         [['Liked', '', False], ['Lossless', '1', False], ['Lossy', '1', False],
                                                          ['BPM', '', False], ['Genre', '', False]]])


if __name__ == '__main__':
    unittest.main()
