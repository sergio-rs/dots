#!/usr/bin/env python3
"""Picking songs in the Music tab (sidebarLeft/music: SongSelection, SongRow, MusicTab's selection bar) in isolated,
offscreen Quickshell, over a made-up library with no helper: a pick by Ctrl+click and a range by Shift+click (as their
TapHandlers call them), a plain tap picking once some are picked instead of playing, the picks ending as another list
shows or once the sidebar has slid away, and Remove offered only in a playlist of their own. The look is for the running shell.

Run with: python3 tests/run.py music_selection
"""
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    function named(item, name) {
        const result = item.objectName === name ? [item] : [];
        for (const child of item.children)
            result.push(...harnessRoot.named(child, name));
        return result;
    }
    function texts(item) {
        const result = typeof item.text === "string" && item.visible ? [item.text] : [];
        for (const child of item.children)
            result.push(...harnessRoot.texts(child));
        return result;
    }
    function rowOf(item, label) {
        if (typeof item.forceLayout === "function")
            item.forceLayout(); // What a frame does: until then a list has the rows it had
        if (item.song !== undefined && item.label === label && item.visible)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.rowOf(child, label);
            if (found)
                return found;
        }
        return null;
    }
    function song(n) {
        return { id: "s" + n, title: "Track " + n, artist: "Orla", artistId: "Orla", album: "A", albumId: "al1", duration: 300, bpm: 0, cover: "",
            created: new Date(Date.UTC(2026, 11, 1, 0, 1000 - n)).toISOString() }; // Track 1 the newest
    }
    function picked() {
        return ["Track 1", "Track 2", "Track 3", "Track 4"].filter(label => harnessRoot.rowOf(page.item, label)?.selected);
    }
    // What a screen reader is told of each: one to pick, and picked
    function said() {
        return ["Track 1", "Track 4"].map(label => harnessRoot.rowOf(page.item, label).plate.Accessible).map(said => [said.selectable, said.selected]);
    }
    function log(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function bar() {
        const found = harnessRoot.named(page.item, "selectionBar")[0];
        return found.visible ? harnessRoot.texts(found) : [];
    }
    function menu(label) {
        harnessRoot.rowOf(page.item, label).menuRequested();
        return harnessRoot.texts(harnessRoot.named(page.item, "itemMenu")[0]);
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

    Timer {
        interval: 500
        running: Config.ready
        onTriggered: {
            Music.state = "ok";
            Music.songs = [1, 2, 3, 4].map(n => harnessRoot.song(n));
            Music.playlists = [{ id: "smart", name: "Hard Groove", songCount: 2, duration: 600, readonly: true },
                { id: "mine", name: "Warm-up", songCount: 3, duration: 900, readonly: false }];
            Music.section = "songs";
            LeftSidebar.open("music");
            page.active = true;
            steps.start();
        }
    }
    Timer {
        id: steps
        interval: 800
        property int step: 0
        onTriggered: {
            const row = label => harnessRoot.rowOf(page.item, label);
            if (steps.step === 0) {
                harnessRoot.log("none picked", [harnessRoot.picked(), harnessRoot.bar()]);
                harnessRoot.log("none picked said", harnessRoot.said());
                const first = row("Track 1");
                first.selection.toggle(first.scope, first.rows, first.place); // Ctrl+click
                const third = row("Track 3");
                third.selection.extend(third.scope, third.rows, third.place); // Shift+click
                harnessRoot.log("range", [harnessRoot.picked(), harnessRoot.bar()]);
                harnessRoot.log("range said", harnessRoot.said());
            } else if (steps.step === 1) { // Once the picked rows have taken their fill
                // Each row's corner, its cover's distance in from the row's nearest edge, and the cover's corner
                harnessRoot.log("cover corners", ["Track 2", "Track 4"].map(label => {
                    const cover = row(label).leading[0];
                    const at = cover.mapToItem(row(label), 0, 0);
                    return [row(label).segmentTopRadius, Math.min(at.x, at.y), cover.radius];
                }));
                harnessRoot.log("range corners", ["Track 1", "Track 2", "Track 3", "Track 4"].map(label => [row(label).segmentTopRadius, row(label).segmentBottomRadius]));
                row("Track 4").tapped(); // A plain tap while some are picked
                harnessRoot.log("tap picks", harnessRoot.picked());
                harnessRoot.log("songs menu", harnessRoot.menu("Track 2"));
                harnessRoot.named(page.item, "itemMenu")[0].close();
                harnessRoot.named(page.item, "page-songs")[0].filter = SongFilter.picked({}, "artist", { id: "ar1", name: "Orla" }); // As a search's artist does
                harnessRoot.log("narrowed to an artist", harnessRoot.bar());
                Music.section = "playlists";
            } else if (steps.step === 2) {
                harnessRoot.log("another section", Music.section === "playlists" && !harnessRoot.bar().length);
                Music.playlist = { id: "mine", name: "Warm-up", readonly: false, songs: [Music.songs[2], Music.songs[0], Music.songs[1]] };
            } else if (steps.step === 3) {
                const own = row("Track 3");
                own.selection.toggle(own.scope, own.rows, own.place);
                harnessRoot.log("own playlist", [harnessRoot.picked(), harnessRoot.bar()]);
                harnessRoot.log("own menu", harnessRoot.menu("Track 1"));
                harnessRoot.named(page.item, "musicSearch")[0].text = "track 1";
                harnessRoot.log("filtered", [harnessRoot.picked(), ["Track 1", "Track 2", "Track 3"].filter(label => harnessRoot.rowOf(page.item, label) !== null),
                    harnessRoot.named(page.item, "page-playlists")[0].visible]);
                harnessRoot.named(page.item, "musicSearch")[0].text = "";
                harnessRoot.named(page.item, "itemMenu")[0].close();
                harnessRoot.named(page.item, "orderPlaylist")[0].clicked();
                const menu = harnessRoot.named(page.item, "itemMenu")[0];
                menu.choose(menu.entries.find(entry => entry.text === "Title"));
                Music.playlist = { id: "mine", name: "Warm-up", readonly: false, songs: [Music.songs[2], Music.songs[0]] }; // Written again, one song out
            } else if (steps.step === 4) {
                harnessRoot.log("sort kept", [harnessRoot.texts(harnessRoot.named(page.item, "page-playlists")[0]).filter(text => text.endsWith("Title, A to Z")),
                    ["Track 1", "Track 3"].map(label => harnessRoot.rowOf(page.item, label)?.place)]);
                Music.playlist = { id: "smart", name: "Hard Groove", readonly: true, songs: [Music.songs[0], Music.songs[1]] };
            } else if (steps.step === 5) {
                harnessRoot.log("other playlist", harnessRoot.picked());
                const smart = row("Track 2");
                smart.selection.toggle(smart.scope, smart.rows, smart.place);
                harnessRoot.log("smart playlist", harnessRoot.bar());
                harnessRoot.log("smart menu", harnessRoot.menu("Track 1"));
                Music.change = { icon: "check_circle", text: "Added to Warm-up", detail: "", playlistId: "mine", previous: null, now: null };
                GlobalStates.sidebarLeftOpen = false;
                harnessRoot.log("as it closes", [harnessRoot.bar().includes("1 selected"), harnessRoot.named(page.item, "playlistChange")[0].visible]);
            } else {
                harnessRoot.log("once closed", [harnessRoot.bar(), harnessRoot.named(page.item, "playlistChange")[0].enabled]);
                console.log("TEST load ok: true");
                Qt.quit();
            }
            steps.step++;
            if (steps.step <= 6)
                steps.start();
        }
    }
}
'''


class MusicSelectionTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        self.values = self.run_harness()

    def value(self, key):
        return json.loads(self.values[key])

    def test_nothing_is_picked_until_asked(self):
        self.assertEqual(self.value('none picked'), [[], []])

    def test_shift_picks_the_range_and_the_bar_takes_the_chips_place(self):
        picked, bar = self.value('range')
        self.assertEqual(picked, ['Track 1', 'Track 2', 'Track 3'])
        self.assertIn('3 selected', bar)
        self.assertIn('Add to…', bar)
        self.assertNotIn('Remove', bar)

    def test_a_screen_reader_is_told_which_are_picked(self):
        self.assertEqual(self.value('none picked said'), [[False, False], [False, False]])
        self.assertEqual(self.value('range said'), [[True, True], [True, False]])

    def test_a_picked_row_keeps_its_place_in_the_group(self):
        self.assertEqual(self.value('range corners'), [[20, 4], [4, 4], [4, 4], [4, 20]],
                         'Tracks 1 to 3 picked: each keeps the corners its place gives it, as Track 4 does')

    def test_a_covers_corners_are_concentric_with_the_groups_ends(self):
        (picked_corner, picked_inset, picked_cover), (_, _, unpicked_cover) = self.value('cover corners')
        self.assertEqual(picked_corner, 4, 'Track 2, picked, keeps a middle row\'s corner')
        self.assertAlmostEqual(picked_cover, 20 - picked_inset, delta=1,
                               msg='the group\'s end corner less the cover\'s inset, so their curves run parallel')
        self.assertEqual(unpicked_cover, picked_cover, 'a cover\'s shape does not change with its row\'s')

    def test_a_tap_picks_once_some_are_picked_rather_than_playing(self):
        self.assertEqual(self.value('tap picks'), ['Track 1', 'Track 2', 'Track 3', 'Track 4'])

    def test_the_picks_end_with_their_list(self):
        self.assertTrue(self.value('another section'))
        self.assertEqual(self.value('other playlist'), [], 'opening another playlist starts afresh')

    def test_the_picks_end_as_songs_are_narrowed_to_an_artist(self):
        self.assertEqual(self.value('narrowed to an artist'), [], 'Select all would otherwise take songs that no longer show')

    def test_a_playlist_written_again_keeps_its_sort(self):
        line, places = self.value('sort kept')
        self.assertEqual(line, ['2 songs · Title, A to Z'], 'adding, removing or undoing writes the playlist again')
        self.assertEqual(places, [0, 1], 'Track 1 before Track 3, not its own order')

    def test_remove_only_in_a_playlist_of_his_own(self):
        picked, bar = self.value('own playlist')
        self.assertEqual(picked, ['Track 3'])
        self.assertIn('Remove', bar)
        self.assertIn('Remove from this playlist', self.value('own menu'))
        self.assertIn('Add to…', self.value('smart playlist'))
        self.assertNotIn('Remove from this playlist', self.value('smart menu'))
        self.assertNotIn('Remove from this playlist', self.value('songs menu'))

    def test_the_picks_and_the_last_change_stay_until_the_sidebar_has_slid_away(self):
        self.assertEqual(self.value('as it closes'), [True, True])
        self.assertEqual(self.value('once closed'), [[], False])

    def test_with_a_playlist_open_the_search_filters_it(self):
        picked, rows, playlists_shown = self.value('filtered')
        self.assertEqual(rows, ['Track 1'], 'only its matching song, in place of a search of the library')
        self.assertTrue(playlists_shown)
        self.assertEqual(picked, [], 'a new filter starts the picking afresh')

    def test_the_menu_picks_a_song_and_unpicks_a_picked_one(self):
        self.assertIn('Unselect', self.value('songs menu'), 'Track 2 is picked')
        self.assertIn('Select', self.value('own menu'), 'Track 1 is not')


if __name__ == '__main__':
    unittest.main()
