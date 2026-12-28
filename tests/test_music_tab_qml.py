#!/usr/bin/env python3
"""The left sidebar's Music tab (sidebarLeft/music/MusicTab.qml) in isolated, offscreen Quickshell, with made-up sets
and a made-up Navidrome library set on the services (no helper, no mpv): it loads, opens on the playlists, shows the
four sections (Playlists, Albums, Songs, DJ sets), the picked one with its glyph only where its share holds it, the
DJ sets with the newest unfolded into its tracks and each other section's list, lets only their own playlists be edited, finds a track in
their sets as they type, and pins the player at the bottom; a lossy song's row says its format, the songs order by BPM
with the ones with none last, and the line over a list counts what shows; a playlist's menu downloads it to a folder, its row
says where the download is and how it ended, and a search with few songs offers Soulbeet's. The look, the scrolling and the drag are for the running
shell (AGENTS.md, "What not to test").

Run with: python3 tests/run.py music_tab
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
import QtTest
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
        if (item.song !== undefined && item.label === label)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.rowOf(child, label);
            if (found)
                return found;
        }
        return null;
    }
    function row(item, label) {
        if (item.popupSegment === true && item.visible && item.label === label)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.row(child, label);
            if (found)
                return found;
        }
        return null;
    }
    // Each container of a segmented group a page shows, top to bottom: its label and its top and bottom corners
    function groups(name) {
        const shownPage = harnessRoot.named(page.item, name)[0];
        const found = [];
        const walk = item => {
            if (!item.visible)
                return;
            if (typeof item.forceLayout === "function")
                item.forceLayout(); // What a frame does: until then a list has the rows it had
            if (item.popupSegment === true && item.segmented)
                found.push([item.mapToItem(shownPage, 0, 0).y, item.label, item.segmentTopRadius, item.segmentBottomRadius]);
            for (const child of item.children)
                walk(child);
        };
        walk(shownPage);
        return found.sort((a, b) => a[0] - b[0]).map(entry => entry.slice(1));
    }
    function logGroups(key, name) {
        console.log("TEST " + key + ": " + JSON.stringify(harnessRoot.groups(name)));
    }
    // Each section's segment: picked, what it shows (its icon only while it is), its corners left and right, its width
    function sections() {
        return ["section-playlists", "section-albums", "section-songs", "section-sets"].map(name => {
            const segment = harnessRoot.named(page.item, name)[0];
            return [name, segment.selected, harnessRoot.texts(segment).filter(text => text.length > 0), Math.round(segment.background.topLeftRadius),
                Math.round(segment.background.topRightRadius), Math.round(segment.width)];
        });
    }
    // The section switch: whether it shows, and which part is picked
    function pickedSection() {
        const group = harnessRoot.named(page.item, "sections")[0];
        return [group.visible, group.children.filter(child => child.selected).map(child => child.objectName)];
    }
    function shown(name) {
        return harnessRoot.texts(harnessRoot.named(page.item, name)[0]);
    }
    function song(n, artist, playlist) {
        return { id: "s" + n, title: "Track " + n, artist: artist, artistId: artist, album: "[Unknown Album]", albumId: "al1",
            duration: 300 + n, bpm: n === 1 || n === 4 ? 140 : n === 2 ? 128 : 0, cover: "",
            format: n === 1 ? "mp3" : n === 2 ? "flac" : n === 4 ? "opus" : "",
            created: new Date(Date.UTC(2026, 11, 1, 0, 1000 - n)).toISOString() }; // Track 1 the newest
    }
    property int leftOver: 0 // Rows of the last order still drawn over the new ones
    // The library's songs top to bottom, and the line over them
    function libraryOrder() {
        const view = harnessRoot.rowOf(page.item, "Track 1").parent.parent; // Its rows by their place: those of the last order go a moment later
        view.forceLayout();
        harnessRoot.leftOver = view.contentItem.children.filter(row => row.song !== undefined && row.visible).length - view.count;
        return [Array.from({ length: view.count }, (_, place) => view.itemAtIndex(place).label), harnessRoot.shown("page-songs").filter(text => text.includes("songs · "))];
    }
    function pickOrder(label) {
        harnessRoot.named(harnessRoot.named(page.item, "page-songs")[0], "orderButton")[0].clicked();
        const menu = harnessRoot.named(page.item, "itemMenu")[0];
        menu.choose(menu.entries.find(entry => entry.text === label));
    }

    property real tabWidth: 440 // Under the narrowed sidebar's
    TestCase { id: pointer; when: false }
    FloatingWindow {
        implicitWidth: 750
        implicitHeight: 900
        Loader {
            id: page
            width: harnessRoot.tabWidth
            height: parent.height
            active: false
            sourceComponent: MusicTab {}
        }
    }

    Timer {
        interval: 500
        running: Config.ready
        onTriggered: {
            Music.setsState = "ok";
            Music.sets = [
                { name: "REC-2026-11-11", path: "/nonexistent/REC-2026-11-11.wav", recorded: 1762819200, seconds: 3085, tracks: [
                    { time: 0, artist: "Orla", title: "Paper Boats (Original Mix)", bpm: 149, key: "Eb", file: "" },
                    { time: 55, artist: "Tessel", title: "Slow Signal (Original Mix)", bpm: 140, key: "A", file: "" },
                    { time: 267, artist: "Marrow", title: "Low Tide (Original Mix)", bpm: 145, key: "Am", file: "" }] },
                { name: "REC-2026-11-10", path: "/nonexistent/REC-2026-11-10.wav", recorded: 1762732800, seconds: 3180, tracks: [
                    { time: 0, artist: "Vesper (UK)", title: "Copper Field (Original Mix)", bpm: 105, key: "Am", file: "" }] }];
            Music.state = "ok";
            Persistent.states.music.downloadFolder = "/nonexistent/Dj Music";
            ForkConfig.options.library.soulbeetUrl = "https://soulbeet.test/";
            Music.downloaded = { smart: { folder: "Hard Groove", missing: 0, stale: 0 }, mine: { folder: "Warm-up", missing: 2, stale: 1 } };
            Music.songs = [harnessRoot.song(1, "Orla"), harnessRoot.song(2, "Tessel"), harnessRoot.song(3, "Orla")];
            Music.albums = [{ id: "al1", name: "[Unknown Album]", artist: "Various", songCount: 3, cover: "" }];
            Music.artists = [{ id: "Orla", name: "Orla", songCount: 2 }, { id: "Tessel", name: "Tessel", songCount: 1 }];
            Music.playlists = [{ id: "smart", name: "Hard Groove", songCount: 2, duration: 600, readonly: true },
                { id: "mine", name: "Warm-up", songCount: 1, duration: 301, readonly: false }];
            harnessRoot.tabWidth = 750; // The sidebar as it opens
            page.active = true;
            opened.start();
        }
    }
    Timer {
        id: opened
        interval: 500
        onTriggered: {
            const pages = ["page-playlists", "page-albums", "page-songs", "page-sets", "page-search"];
            console.log("TEST opened on: " + JSON.stringify([Music.section, pages.filter(name => harnessRoot.named(page.item, name)[0].visible)]));
            console.log("TEST sections wide: " + JSON.stringify(harnessRoot.sections()));
            console.log("TEST encodings: " + JSON.stringify(["flac", "mp3", "opus", "m4a", "wav", ""].map(format => Music.encoding({ format }))));
            harnessRoot.tabWidth = 440;
            narrowed.start();
        }
    }
    Timer {
        id: narrowed
        interval: 800 // Past the glyph's fade
        onTriggered: {
            console.log("TEST sections at open: " + JSON.stringify(harnessRoot.sections()));
            harnessRoot.named(page.item, "section-sets")[0].clicked();
            look.start();
        }
    }
    Timer {
        id: look
        interval: 1500
        onTriggered: {
            console.log("TEST sets: " + harnessRoot.shown("page-sets").join("|"));
            harnessRoot.logGroups("set groups", "page-sets");
            console.log("TEST sections on sets: " + JSON.stringify(harnessRoot.sections()));
            harnessRoot.named(page.item, "section-songs")[0].down = true;
            harnessRoot.row(page.item, Music.setName(Music.sets[1])).tapped(); // The last set unfolds
            later.start();
        }
    }
    Timer {
        id: later
        interval: 800
        property int step: 0
        onTriggered: {
            const playlists = harnessRoot.named(page.item, "page-playlists")[0];
            if (later.step === 0) {
                harnessRoot.logGroups("unfolded set groups", "page-sets");
                console.log("TEST sections held: " + JSON.stringify(harnessRoot.sections()));
                harnessRoot.named(page.item, "section-songs")[0].down = false;
                LeftSidebar.open("music");
                const split = harnessRoot.named(page.item, "setSplit")[0];
                split.menuButton.clicked();
                console.log("TEST set split: " + JSON.stringify([split.menuOpen,
                    harnessRoot.texts(harnessRoot.named(page.item, "itemMenu")[0]).includes("Play from the start")]));
                harnessRoot.named(page.item, "itemMenu")[0].close();
                console.log("TEST set split closed: " + split.menuOpen);
                Music.section = "songs";
            } else if (later.step === 1) {
                console.log("TEST songs: " + harnessRoot.shown("page-songs").join("|"));
                harnessRoot.logGroups("songs groups", "page-songs");
                LeftSidebar.open("music");
                harnessRoot.rowOf(page.item, "Track 1").menuRequested();
                console.log("TEST song menu: " + harnessRoot.texts(harnessRoot.named(page.item, "itemMenu")[0]).join("|"));
                const menu = harnessRoot.named(page.item, "itemMenu")[0];
                const first = harnessRoot.rowOf(page.item, "Track 1");
                const second = harnessRoot.rowOf(page.item, "Track 2");
                let played = 0;
                second.played.connect(() => played++);
                menu.close();
                pointer.mouseClick(first, first.width / 2, first.height / 2, Qt.RightButton);
                const rightClicked = [menu.shown, menu.anchorItem === first];
                pointer.mouseClick(second, 10, second.height / 2, Qt.LeftButton); // Left of the menu, which opened at the row's middle
                console.log("TEST clicks on the songs: " + JSON.stringify([rightClicked, menu.shown, played]));
                Music.songs = [...Music.songs, harnessRoot.song(4, "Tessel")];
            } else if (later.step === 2) {
                harnessRoot.logGroups("appended songs groups", "page-songs");
                console.log("TEST format tags: " + JSON.stringify(["Track 1", "Track 2", "Track 3", "Track 4"].map(label => harnessRoot.texts(harnessRoot.rowOf(page.item, label)))));
                LeftSidebar.open("music");
                harnessRoot.pickOrder("BPM");
                const slowest = harnessRoot.libraryOrder();
                harnessRoot.pickOrder("BPM");
                console.log("TEST bpm order: " + JSON.stringify([slowest, harnessRoot.libraryOrder()]));
                console.log("TEST left over: " + harnessRoot.leftOver);
                Music.section = "playlists";
            } else if (later.step === 3) {
                console.log("TEST playlists at: " + playlists.y);
                console.log("TEST playlists: " + harnessRoot.shown("page-playlists").join("|"));
                harnessRoot.logGroups("playlist groups", "page-playlists");
                LeftSidebar.open("music");
                const menu = harnessRoot.named(page.item, "itemMenu")[0];
                harnessRoot.row(page.item, "Warm-up").menuRequested();
                console.log("TEST playlist menu: " + harnessRoot.texts(menu).join("|"));
                menu.close();
                harnessRoot.row(page.item, "Liked songs").menuRequested();
                console.log("TEST favourites menu: " + menu.shown);
                Music.pulling = { id: "mine", name: "Warm-up", index: 2, total: 4, file: "Orla - Track 2.aiff" };
                harnessRoot.row(page.item, "Hard Groove").menuRequested();
                console.log("TEST another's menu meanwhile: " + menu.shown);
                harnessRoot.row(page.item, "Warm-up").menuRequested();
                console.log("TEST its menu meanwhile: " + harnessRoot.texts(menu).join("|"));
                menu.close();
                const download = harnessRoot.named(page.item, "download")[0];
                console.log("TEST downloading: " + JSON.stringify([download.visible, download.label, download.subtitle, download.progress,
                    harnessRoot.named(page.item, "downloadResult")[0].enabled]));
                Music.pulled = { id: "mine", name: "Warm-up", state: "ok", error: "", added: 3, removed: 1, stopped: false,
                    folder: "/nonexistent/Dj Music/Warm-up", failed: [{ name: "Orla - Track 2.aiff", error: "Input/output error" }] };
                Music.pulling = null;
                const open = harnessRoot.named(page.item, "openFolder")[0];
                const result = harnessRoot.named(page.item, "downloadResult")[0];
                console.log("TEST downloaded: " + JSON.stringify([download.enabled, result.enabled, result.text, result.error, open.visible]));
                Music.pulled = { id: "mine", name: "Warm-up", state: "no_folder", error: "/nonexistent/Dj Music is not there",
                    folder: "", added: 0, removed: 0, stopped: false, failed: [] };
                console.log("TEST no folder: " + JSON.stringify([result.text, result.error, open.visible]));
                Music.pulled = null;
                Music.playlist = { id: "smart", name: "Hard Groove", readonly: true, songs: [Music.songs[0], Music.songs[1]] };
            } else if (later.step === 4) {
                console.log("TEST smart playlist: " + harnessRoot.shown("page-playlists").join("|"));
                console.log("TEST smart edit: " + harnessRoot.named(page.item, "editPlaylist")[0].visible);
                console.log("TEST smart more: " + harnessRoot.named(page.item, "morePlaylist")[0].visible);
                Music.playlist = { id: "mine", name: "Warm-up", readonly: false, songs: [Music.songs[2], Music.songs[0], Music.songs[1]] };
            } else if (later.step === 5) {
                console.log("TEST own playlist: " + harnessRoot.shown("page-playlists").join("|"));
                harnessRoot.named(page.item, "musicSearch")[0].text = "orla";
                console.log("TEST typed in a playlist: " + JSON.stringify(harnessRoot.shown("page-playlists").filter(text => text.includes("songs · "))));
                harnessRoot.named(page.item, "musicSearch")[0].text = "";
                console.log("TEST own edit: " + harnessRoot.named(page.item, "editPlaylist")[0].visible);
                harnessRoot.logGroups("own playlist groups", "page-playlists");
                playlists.startEditing();
            } else if (later.step === 6) {
                harnessRoot.logGroups("editing groups", "page-playlists");
                playlists.children.find(child => child.model?.playlistId !== undefined).model.move(0, 2, 1); // As a drag by the handle does
            } else if (later.step === 7) {
                harnessRoot.logGroups("dragged groups", "page-playlists");
                harnessRoot.named(page.item, "deletePlaylist")[0].tapped();
                console.log("TEST asking: " + JSON.stringify([harnessRoot.shown("page-playlists").filter(text => text.startsWith("Delete")), Music.playlists.length]));
                harnessRoot.named(page.item, "deleteCancel")[0].clicked();
                console.log("TEST cancelled: " + JSON.stringify([harnessRoot.shown("page-playlists").filter(text => text.startsWith("Delete")), playlists.editing]));
                playlists.editing = false;
                Music.closePlaylist(); // With a playlist open, the search filters it instead
                harnessRoot.named(page.item, "musicSearch")[0].text = "signal";
            } else if (later.step === 8) {
                console.log("TEST search: " + harnessRoot.shown("page-search").join("|"));
                console.log("TEST sections in a search: " + JSON.stringify(harnessRoot.pickedSection()));
                Music.searched.succeed({ words: "signal", songs: [harnessRoot.song(5, "Sentinel"), harnessRoot.song(6, "Sentinel")], albums: [], artists: [], more: {} });
            } else if (later.step === 9) {
                harnessRoot.logGroups("search groups", "page-search");
                console.log("TEST few found: " + harnessRoot.shown("page-search").join("|"));
                console.log("TEST soulbeet address: " + Music.soulbeetSearch(" a&b c "));
                Music.searched.succeed({ words: "signal", songs: [5, 6, 7, 8, 9].map(n => harnessRoot.song(n, "Sentinel")), albums: [], artists: [], more: {} });
            } else {
                console.log("TEST many found: " + harnessRoot.shown("page-search").join("|"));
                harnessRoot.named(page.item, "section-songs")[0].clicked();
                console.log("TEST section from a search: " + JSON.stringify([Music.section, harnessRoot.named(page.item, "musicSearch")[0].text, harnessRoot.pickedSection()]));
                const albums = harnessRoot.named(page.item, "page-albums")[0];
                harnessRoot.named(page.item, "section-albums")[0].forceActiveFocus(Qt.TabFocusReason);
                pointer.keyClick(Qt.Key_Return);
                console.log("TEST section from the keys: " + JSON.stringify([albums.visible, albums.parent.opacity]));
                console.log("TEST load ok: true");
                Qt.quit();
            }
            later.step++;
            if (later.step <= 10)
                later.start();
        }
    }
}
'''


class MusicTabTest(ShellHarnessTest):
    SHELL = HARNESS

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        self.values = self.run_harness()

    def test_it_opens_on_the_playlists(self):
        self.assertEqual(json.loads(self.values['opened on']), ['playlists', ['page-playlists']], self.values)

    def sections(self, key):
        return {name.removeprefix('section-'): rest for name, *rest in json.loads(self.values[key])}

    def test_the_four_sections_the_picked_one_round_all_over_with_its_own_icon_and_no_check(self):
        # M3's connected group: outer corners half the height, inner ones 8 (shape.small); the picked one all round
        wide = self.sections('sections wide')
        self.assertEqual(list(wide), ['playlists', 'albums', 'songs', 'sets'])
        self.assertEqual(wide['playlists'][:4], [True, ['queue_music', 'Playlists'], 18, 18], self.values)
        self.assertEqual(wide['albums'][:4], [False, ['Albums'], 8, 8], self.values)
        self.assertEqual(wide['songs'][:4], [False, ['Songs'], 8, 8], self.values)
        self.assertEqual(wide['sets'][:4], [False, ['DJ sets'], 8, 18], self.values)

    def test_too_narrow_for_a_label_and_its_glyph_the_pick_shows_its_label_alone(self):
        at_open = self.sections('sections at open')
        self.assertEqual(at_open['playlists'][:4], [True, ['Playlists'], 18, 18], 'no glyph to cut "Playlists" short')
        self.assertEqual(self.sections('sections on sets')['sets'][:4], [True, ['DJ sets'], 18, 18])

    def test_a_tap_on_a_section_picks_it(self):
        on_sets = self.sections('sections on sets')
        self.assertEqual(on_sets['sets'][:2], [True, ['DJ sets']], self.values)
        self.assertEqual(on_sets['playlists'][:4], [False, ['Playlists'], 18, 8], 'round all over no more')

    def test_a_held_section_widens_and_presses_its_inner_corners_in(self):
        rest, held = self.sections('sections on sets'), self.sections('sections held')
        self.assertEqual(held['songs'][2:4], [4, 4], 'androidx: pressed inner corners extra small')
        self.assertGreater(held['songs'][4], rest['songs'][4])
        self.assertLess(held['albums'][4], rest['albums'][4], 'its neighbours give up the room')
        self.assertAlmostEqual(sum(row[4] for row in held.values()), sum(row[4] for row in rest.values()), delta=1,
                               msg='the row keeps its width (each width rounded)')

    def test_a_sets_split_button_opens_its_menu_and_shows_it_open(self):
        self.assertEqual(json.loads(self.values['set split']), [True, True], self.values)
        self.assertEqual(self.values['set split closed'], 'false', 'and not once it closes')

    def test_the_sets_show_the_newest_unfolded(self):
        sets = self.values['sets']
        for shown in ('Tue 11 Nov', '3 tracks', 'Orla – Paper Boats (Original Mix)', '149 · Eb', '0:55', 'Mon 10 Nov', '1 track'):
            self.assertIn(shown, sets, self.values)
        self.assertNotIn('Copper Field', sets, 'the older set stays folded')

    def test_songs_show_the_filter_chips_and_the_songs(self):
        songs = self.values['songs'].split('|')
        for shown in ('Liked', 'Lossless', 'Lossy', 'Track 1', 'Track 3', '140 · 5:01', '3 songs · Recently added, newest first'):
            self.assertIn(shown, songs, self.values)
        self.assertNotIn('Artists', songs, 'an artist is a filter on the songs, not a list')

    def test_only_a_lossy_songs_row_says_its_format(self):
        mp3, flac, unknown, opus = json.loads(self.values['format tags'])
        self.assertIn('MP3', mp3)
        self.assertIn('OPUS', opus)
        for row in (flac, unknown):
            self.assertFalse({'MP3', 'OPUS', 'FLAC'} & set(row), row)

    def test_a_format_is_lossless_lossy_or_unknown(self):
        self.assertEqual(json.loads(self.values['encodings']), ['lossless', 'lossy', 'lossy', 'lossy', 'lossless', ''],
                         'flac, mp3, opus, m4a (ALAC or AAC, taken as AAC), wav, none')

    def test_another_order_leaves_no_row_of_the_last_one_sliding_away(self):
        self.assertEqual(self.values['left over'], '0')

    def test_the_bpm_order_puts_songs_with_none_last_either_way_round(self):
        slowest, fastest = json.loads(self.values['bpm order'])
        self.assertEqual(slowest, [['Track 2', 'Track 1', 'Track 4', 'Track 3'], ['4 songs · BPM, slowest first']],
                         '128, then the two at 140 as the library has them, then the one with none')
        self.assertEqual(fastest, [['Track 1', 'Track 4', 'Track 2', 'Track 3'], ['4 songs · BPM, fastest first']],
                         'picked again it turns round, the tie and the one with none kept')

    def test_a_playlists_line_shows_only_once_its_order_or_typing_changes_what_shows(self):
        self.assertNotIn('songs · Your order', self.values['own playlist'], 'untouched, its hero counts it')
        self.assertEqual(json.loads(self.values['typed in a playlist']), ['2 of 3 songs · Your order'])

    def test_a_right_click_on_a_song_opens_the_shared_item_menu_beside_it(self):
        menu = self.values['song menu'].split('|')
        for shown in ('Track 1 · Orla', 'Play next', 'Add to queue', 'Add to playlist'):
            self.assertIn(shown, menu, self.values)

    def test_a_left_click_off_a_songs_menu_only_closes_it(self):
        right_clicked, shown, played = json.loads(self.values['clicks on the songs'])
        self.assertEqual(right_clicked, [True, True], 'a right click on a song opens its menu')
        self.assertEqual([shown, played], [False, 0], "a left click on another song closes the menu and doesn't play it")

    def test_only_his_own_playlists_can_be_edited(self):
        self.assertIn('New playlist', self.values['playlists'], self.values)
        self.assertEqual(self.values['playlists at'], '0', 'the notes over them take no room with nothing to say')
        self.assertIn('2 songs · 10:00 · fills itself', self.values['playlists'], self.values)
        self.assertEqual(self.values['smart edit'], 'false', self.values)
        self.assertIn("The server fills this playlist from a rule, so it can't be changed here.", self.values['smart playlist'])
        self.assertEqual(self.values['own edit'], 'true', self.values)

    def groups(self, key):
        return json.loads(self.values[key])

    def corners(self, key):
        return [[top, bottom] for _, top, bottom in self.groups(key)]

    def test_the_sets_are_one_group_whose_end_follows_the_last_set_unfolding(self):
        self.assertEqual(self.corners('set groups'), [[20, 4], [4, 4], [4, 4], [4, 4], [4, 20]],
                         'the newest set unfolded into its three tracks, then the older one folded, its row the end')
        unfolded = self.groups('unfolded set groups')
        self.assertEqual(unfolded[-1], ['Vesper (UK) – Copper Field (Original Mix)', 4, 20], 'the last set\'s last track is the end')
        self.assertEqual(unfolded[-2][1:], [4, 4], 'and its row no longer is')

    def test_a_lists_end_moves_to_a_row_added_after_it(self):
        self.assertEqual(self.groups('songs groups'), [['Track 1', 20, 4], ['Track 2', 4, 4], ['Track 3', 4, 20]])
        self.assertEqual(self.groups('appended songs groups'),
                         [['Track 1', 20, 4], ['Track 2', 4, 4], ['Track 3', 4, 4], ['Track 4', 4, 20]])

    def test_new_playlist_is_the_first_row_of_the_playlists_group(self):
        self.assertEqual(self.groups('playlist groups'),
                         [['New playlist', 20, 4], ['Liked songs', 4, 4], ['Hard Groove', 4, 4], ['Warm-up', 4, 20]])
        self.assertEqual(self.corners('own playlist groups'), [[20, 4], [4, 4], [4, 20]])

    def test_the_editors_ends_follow_a_drag(self):
        editing = self.groups('editing groups')
        self.assertEqual([row[0] for row in editing], ['Track 3', 'Track 1', 'Track 2', 'Delete playlist'])
        self.assertEqual([row[1:] for row in editing], [[20, 4], [4, 4], [4, 20], [20, 20]], 'Delete playlist a group of its own')
        self.assertEqual(self.groups('dragged groups'),
                         [['Track 1', 20, 4], ['Track 2', 4, 4], ['Track 3', 4, 20], ['Delete playlist', 20, 20]])

    def test_deleting_a_playlist_asks_in_its_rows_place(self):
        self.assertEqual(json.loads(self.values['asking']), [['Delete it?', 'Delete'], 2],
                         'the question and its Delete answer in place of the row, nothing deleted yet')
        self.assertEqual(json.loads(self.values['cancelled']), [['Delete playlist'], True], 'Cancel puts the row back')

    def test_the_searchs_groups_end_at_each_heading(self):
        self.assertEqual(self.groups('search groups'), [
            ['Tessel – Slow Signal (Original Mix)', 20, 20],
            ['Track 5', 20, 4], ['Track 6', 4, 20],
            ['Find “signal” in Soulbeet', 20, 20]])

    def test_a_search_with_few_songs_offers_soulbeets_and_one_with_enough_does_not(self):
        self.assertIn('Not in your library?', self.values['few found'].split('|'), self.values)
        self.assertNotIn('Soulbeet', self.values['many found'], 'five songs found: it is in the library')
        self.assertEqual(self.values['soulbeet address'], 'https://soulbeet.test/search?q=a%26b%20c', 'the words as one query value')

    def test_a_search_keeps_the_section_switch_and_a_tap_on_it_leaves_the_search(self):
        self.assertEqual(json.loads(self.values['sections in a search']), [True, []])
        self.assertEqual(json.loads(self.values['section from a search']), ['songs', '', [True, ['section-songs']]])

    def test_a_section_picked_from_the_keys_shows_at_once(self):
        self.assertEqual(json.loads(self.values['section from the keys']), [True, 1])

    def menu(self, key):  # Its title, then each entry's icon, text and note
        return [text for text in self.values[key].split('|') if text]

    def test_a_playlists_menu_downloads_it_to_the_folder_it_names_or_one_picked_one_at_a_time(self):
        self.assertEqual(self.menu('playlist menu'), ['Warm-up', 'download', 'Download', 'To /nonexistent/Dj Music',
                                                      'folder_open', 'Download to…', 'Pick a folder, kept for next time'])
        self.assertEqual(self.values['favourites menu'], 'false', 'their favourites are no playlist to download')
        self.assertEqual(self.values["another's menu meanwhile"], 'false', 'one download at a time')
        self.assertEqual(self.menu('its menu meanwhile'), ['Warm-up', 'close', 'Stop downloading'])
        self.assertEqual(self.values['smart more'], 'true', 'a playlist they cannot edit still downloads')

    def test_a_playlist_downloaded_to_the_folder_says_whether_it_is_up_to_date(self):
        playlists = self.values['playlists'].split('|')
        self.assertIn('2 songs · 10:00 · fills itself · downloaded', playlists, self.values)
        self.assertIn('1 song · 5:01 · download out of date', playlists, self.values)
        self.assertIn('In /nonexistent/Dj Music/Hard Groove: up to date', self.values['smart playlist'].split('|'), self.values)
        self.assertIn('In /nonexistent/Dj Music/Warm-up: 2 to download, 1 to remove', self.values['own playlist'].split('|'), self.values)

    def test_a_download_shows_how_far_it_is_and_then_how_it_ended(self):
        self.assertEqual(json.loads(self.values['downloading']),
                         [True, 'Downloading Warm-up', '2 of 4 · Orla - Track 2.aiff', 0.25, False])
        hidden, shown, text, error, open = json.loads(self.values['downloaded'])
        self.assertEqual([hidden, shown, error], [False, True, True], 'a file that failed is said in the error colour')
        self.assertEqual(text, 'Warm-up is only partly in /nonexistent/Dj Music/Warm-up. Done: 3 downloaded, 1 removed. “Orla - Track 2.aiff” could not be copied (Input/output error).')
        self.assertTrue(open, 'its folder can be opened from there')
        self.assertEqual(json.loads(self.values['no folder']),
                         ['Nothing downloaded: /nonexistent/Dj Music is not there. If it is on a drive, connect it, or pick another folder with “Download to…”.', False, False],
                         'a folder that is not there (a drive not connected) is no failure: no colour, and nothing to open')

    def test_a_search_finds_the_track_in_his_sets(self):
        self.assertIn('Tessel – Slow Signal (Original Mix)', self.values['search'], self.values)
        self.assertIn('In your sets', self.values['search'], self.values)


# The search as a person types it, against a Navidrome that answers a second late: what the page shows, ten times a
# second, from each key until well after its answer.
LATE_HARNESS = '''//@ pragma UseQApplication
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
    readonly property var typed: ["track", "tracks", "zzz", "down", "gone"]
    function named(item, name) {
        const result = item.objectName === name ? [item] : [];
        for (const child of item.children)
            result.push(...harnessRoot.named(child, name));
        return result;
    }
    function texts(item) {
        const result = typeof item.text === "string" && item.visible && item.text.length > 1 ? [item.text] : [];
        for (const child of item.children)
            result.push(...harnessRoot.texts(child));
        return result;
    }
    // Which of the songs and of the page's own words show, top to bottom
    readonly property var watched: ["Track 1", "Track 2", "Tracks A", "Searching…", "Nothing found", "Navidrome is out of reach"]
    function look() {
        const list = harnessRoot.named(page.item, "page-search")[0];
        list.forceLayout(); // What a frame does: the harness has no window, so a row the model gained isn't built until then
        const shown = harnessRoot.texts(list).filter((text, i, all) => harnessRoot.watched.includes(text) && all.indexOf(text) === i);
        harnessRoot.seen[harnessRoot.typed[harnessRoot.step - 1]].push(shown);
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
    StepTimer {
        interval: 100
        running: harnessRoot.step > 0
        onFired: harnessRoot.look()
    }
    StepTimer {
        interval: 2500 // Past the wait for the typing to rest and the stand-in's second
        running: Config.ready
        onFired: {
            if (!page.active) { // The helper has signed in by the first word
                Music.load();
                page.active = true;
                return;
            }
            if (harnessRoot.step === harnessRoot.typed.length) {
                console.log("TEST seen: " + JSON.stringify(harnessRoot.seen));
                console.log("TEST load ok: true");
                return Qt.quit();
            }
            const words = harnessRoot.typed[harnessRoot.step++];
            harnessRoot.seen[words] = [];
            harnessRoot.named(page.item, "musicSearch")[0].text = words;
            harnessRoot.look(); // At the key itself
        }
    }
}
'''

LATE_HELPER = '''#!/usr/bin/env python3
import json, sys, time
FOUND = {'track': ['Track 1', 'Track 2'], 'tracks': ['Tracks A']}
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'search':
        time.sleep(1)
        if ask['words'] == 'gone':
            sys.exit(1)
        if ask['words'] == 'down':
            answer.update(state='unreachable', error='Navidrome is out of reach')
        else:
            answer.update(words=ask['words'], albums=[], artists=[], more={'songs': False, 'albums': False, 'artists': False},
                          songs=[{'id': title, 'title': title, 'artist': 'Orla', 'artistId': 'ar1', 'album': '', 'albumId': '',
                                  'duration': 300, 'bpm': 0, 'cover': ''} for title in FOUND.get(ask['words'], [])])
    elif ask['command'] == 'library':
        answer.update(songs=[], albums=[], artists=[])
    elif ask['command'] == 'playlists':
        answer.update(playlists=[])
    elif ask['command'] == 'starred':
        answer.update(songs=[])
    print(json.dumps(answer), flush=True)
'''


class MusicSearchLateTest(ShellHarnessTest):
    SHELL = LATE_HARNESS
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        (self.config / 'scripts/music/navidrome.py').write_text(LATE_HELPER)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_first_search_says_searching_from_the_first_key(self):
        looks = self.seen['track']
        self.assertIn('Searching…', looks[0], 'at the key itself')
        self.assertFalse([look for look in looks if 'Nothing found' in look], 'never while the answer is on its way, nor with it')
        self.assertEqual(looks[-1], ['Track 1', 'Track 2'])

    def test_the_last_results_stay_until_the_next_answer(self):
        looks = self.seen['tracks']
        self.assertEqual(looks[0], ['Track 1', 'Track 2', 'Searching…'], 'at the key: the rows as they were, and that it searches')
        self.assertFalse([look for look in looks if 'Track 1' not in look and 'Tracks A' not in look], 'the list is never empty between two answers')
        self.assertFalse([look for look in looks if 'Nothing found' in look])
        self.assertEqual(looks[-1], ['Tracks A'])

    def test_a_search_that_finds_nothing_says_so_only_once_it_has_answered(self):
        looks = self.seen['zzz']
        answered = next(i for i, look in enumerate(looks) if 'Nothing found' in look)
        self.assertGreater(answered, 5, 'the stand-in takes a second, ten looks')
        for look in looks[:answered]:
            self.assertEqual(look, ['Tracks A', 'Searching…'])
        self.assertEqual(looks[-1], ['Nothing found'])

    def test_a_server_out_of_reach_is_not_nothing_found(self):
        looks = self.seen['down']
        self.assertEqual(looks[0], ['Searching…'])
        self.assertFalse([look for look in looks if 'Nothing found' in look], 'it searches, then says why not')
        self.assertEqual(looks[-1], ['Navidrome is out of reach'])

    def test_a_helper_that_dies_mid_search_ends_the_wait(self):
        self.assertEqual(self.seen['gone'][0], ['Searching…'], "pending again after a search that failed: that failure was other words'")
        self.assertEqual(self.seen['gone'][-1], ['Navidrome is out of reach'], 'not "Searching…" for good')


# The tab's lists before Navidrome has answered, as its helper dies and as it comes back, against a stand-in that takes
# half a second to sign in and to answer each ask: what each page shows, ten times a second.
STATE_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.sidebarLeft.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({ first: [], died: [], back: [] })
    property string phase: ""
    function texts(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout(); // What a frame does: a row the model gained isn't built until then
        const result = typeof item.text === "string" && item.visible && item.text.length > 0 ? [item.text] : [];
        for (const child of item.children)
            result.push(...harnessRoot.texts(child));
        return result;
    }
    function named(item, name) {
        const result = item.objectName === name ? [item] : [];
        for (const child of item.children)
            result.push(...harnessRoot.named(child, name));
        return result;
    }
    function look() {
        harnessRoot.seen[harnessRoot.phase].push([playlists, albums, songs].map(page => harnessRoot.texts(page)));
    }
    FloatingWindow {
        implicitWidth: 1800
        implicitHeight: 900
        Row {
            PlaylistsPage { id: playlists; width: 440; height: 900 }
            AlbumsPage { id: albums; width: 440; height: 900 }
            SongsPage { id: songs; width: 440; height: 900 }
            MusicTab { id: tab; width: 440; height: 900 }
        }
    }
    StepTimer {
        interval: 100
        running: harnessRoot.phase.length > 0
        onFired: harnessRoot.look()
    }
    property int step: 0
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            const waits = [() => true, () => Music.library.has && Music.starred.has && Music.listing.has && harnessRoot.seen.first.length > 20,
                () => Music.state === "unreachable", () => harnessRoot.seen.died.length > 5, () => Music.state === "ok" && harnessRoot.seen.back.length > 20, () => !GlobalStates.sidebarLeftSlide.shown];
            if (!waits[harnessRoot.step]())
                return;
            const note = harnessRoot.named(tab, "playlistChange")[0];
            switch (harnessRoot.step++) {
            case 0:
                LeftSidebar.open("music");
                harnessRoot.phase = "first";
                Music.load();
                harnessRoot.look();
                break;
            case 1:
                harnessRoot.phase = "";
                Music.search("gone");
                break;
            case 2:
                harnessRoot.phase = "died";
                break;
            case 3:
                harnessRoot.phase = "back";
                Music.load();
                break;
            case 4:
                Music.writeError = "refused";
                harnessRoot.seen.unsaved = [note.visible, note.text];
                GlobalStates.sidebarLeftOpen = false;
                harnessRoot.seen.closing = note.visible;
                break;
            case 5:
                harnessRoot.seen.closed = note.enabled;
                console.log("TEST seen: " + JSON.stringify(harnessRoot.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

STATE_HELPER = '''#!/usr/bin/env python3
import json, sys, time
if __name__ != '__main__':  # djpull.py reads it too
    raise ImportError
with open(LOG, 'a+') as log:
    log.write('started')
    log.seek(0)
    if log.read().count('started') == 2:  # The one Quickshell may start in place of the one that dies is no better
        sys.exit(1)
time.sleep(0.5)
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''}), flush=True)
SONG = {'id': 's1', 'title': 'Track 1', 'artist': 'Orla', 'artistId': 'ar1', 'album': 'Night', 'albumId': 'al1', 'duration': 301, 'bpm': 140, 'cover': ''}
ALBUM = {'id': 'al1', 'name': 'Night', 'artist': 'Orla', 'songCount': 1, 'cover': ''}
for line in sys.stdin:
    ask = json.loads(line)
    if ask['command'] == 'search':
        sys.exit(1)
    time.sleep(0.5)
    answer = {'id': ask['id'], 'state': 'ok', 'error': '', 'songs': [SONG], 'albums': [ALBUM], 'artists': [],
              'playlists': [{'id': 'p1', 'name': 'Warm-up', 'songCount': 2, 'duration': 600, 'readonly': False}]}
    print(json.dumps(answer), flush=True)
'''


class MusicStateTest(ShellHarnessTest):
    TIMEOUT = 60
    SHELL = STATE_HARNESS
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}
    PAGES = ('playlists', 'albums', 'songs')

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        (self.config / 'scripts/music/navidrome.py').write_text(STATE_HELPER.replace('LOG', repr(str(self.home / 'starts'))))
        self.seen = json.loads(self.run_harness()['seen'])

    def looks(self, phase, page):
        return [look[self.PAGES.index(page)] for look in self.seen[phase]]

    def test_each_list_loads_until_its_own_answer_and_never_counts_what_it_has_not_read(self):
        for page, row in (('playlists', 'Warm-up'), ('albums', 'Night'), ('songs', 'Track 1')):
            looks = self.looks('first', page)
            self.assertIn(row, looks[-1])
            answered = next(i for i, look in enumerate(looks) if 'Loading…' not in look)
            self.assertGreater(answered, 5, f'{page}: the stand-in takes a second over the first list')
            for look in looks[answered:]:
                self.assertNotIn('Loading…', look, page)
                self.assertFalse([text for text in look if text.startswith(('0 songs', '0 of')) or page == 'albums' and text == '0'], f'{page}: no count before its answer')
        for look in self.looks('first', 'playlists'):
            self.assertFalse([text for text in look if text.startswith('0 songs')], 'nor the liked songs')
        self.assertIn('1 song · 5:01', self.looks('first', 'playlists')[-1])

    def test_a_helper_that_dies_says_so_rather_than_loading_for_good(self):
        for page in self.PAGES:
            look = self.looks('died', page)[-1]
            self.assertIn("Can't reach the music server. Your DJ sets still play from this computer.", look, page)
            self.assertNotIn('Loading…', look, page)

    def test_the_failure_stays_until_the_next_answer(self):
        looks = self.looks('back', 'songs')
        self.assertIn('Track 1', looks[-1])
        self.assertFalse([look for look in looks if 'Loading…' in look], 'signing in again clears no error, its answer does')

    def test_a_change_that_was_not_saved_is_said_until_the_sidebar_has_closed(self):
        self.assertEqual(self.seen['unsaved'], [True, 'Not saved: refused'])
        self.assertTrue(self.seen['closing'], 'still there as it slides away')
        self.assertFalse(self.seen['closed'], 'not on every open until a later change is saved')


# A playlist opened against a stand-in that takes a second to read its songs: what its page shows meanwhile and once
# they are there, one it can't read, and a song liked from elsewhere while Liked songs is open.
OPEN_HARNESS = '''//@ pragma UseQApplication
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
    property var kept: null
    SongRows { id: many }
    function all(item, wanted) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        item.now?.(); // A row whose turn to be built is to come (TurnLoader)
        const result = item.visible && wanted(item) ? [item] : [];
        for (const child of item.children)
            result.push(...harnessRoot.all(child, wanted));
        return result;
    }
    function rows() {
        return harnessRoot.all(page, item => item.song !== undefined && item.place !== undefined);
    }
    function look() {
        const buttons = harnessRoot.all(page, item => ["editPlaylist", "shufflePlaylist", "playPlaylist", "orderPlaylist", "morePlaylist"].includes(item.objectName));
        return { buttons: buttons.map(button => [button.objectName, Math.round(button.mapToItem(page, 0, 0).x)]), on: buttons.filter(button => button.enabled).length,
            waiting: harnessRoot.all(page, item => item.popupSegment === true && item.muted).map(row => row.label),
            chips: harnessRoot.all(page, item => item.objectName === "playlistFilters").map(row => Math.round(row.mapToItem(page, 0, 0).y)),
            texts: harnessRoot.all(page, item => typeof item.text === "string" && item.text.length > 1).map(item => item.text),
            songs: harnessRoot.rows().map(row => [row.label, row.place, row.first, row.last]) };
    }
    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 900
        PlaylistsPage { id: page; anchors.fill: parent }
    }
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            const s = harnessRoot.seen;
            const waits = [() => true, () => Music.listing.has && Music.starred.has, () => true, () => !!Music.playlist?.songs && harnessRoot.rows().length === 3, () => true, () => Music.opened.status === "error",
                () => !!Music.playlist?.songs, () => harnessRoot.rows().length === 2, () => Music.favourites.length === 3];
            if (!waits[harnessRoot.step]())
                return;
            switch (harnessRoot.step++) {
            case 0:
                Music.load();
                break;
            case 1:
                Music.openPlaylist("p1");
                break;
            case 2: // Laid out
                s.opening = harnessRoot.look();
                break;
            case 3:
                s.opened = harnessRoot.look();
                Music.playlist = Object.assign({}, Music.playlist, { songs: [0, 2, 1].map(place => Music.playlist.songs[place]) });
                break;
            case 4:
                s.moved = harnessRoot.look().songs;
                Music.playlist = Object.assign({}, Music.playlist, { songs: Music.playlist.songs.slice(1) });
                s.taken = harnessRoot.look().songs;
                Music.closePlaylist();
                Music.openPlaylist("broken");
                break;
            case 5:
                s.broken = harnessRoot.look();
                Music.load(); // The sidebar opened again
                break;
            case 6:
                s.again = harnessRoot.rows().map(row => row.label);
                Music.closePlaylist();
                Music.openPlaylist(Music.favouritesId);
                break;
            case 7:
                harnessRoot.kept = harnessRoot.rows();
                Music.star(["s3"], true);
                break;
            case 8:
                s.liked = [harnessRoot.rows().map(row => row.label).sort(), harnessRoot.kept.every(row => harnessRoot.rows().includes(row))];
                many.songs = Array.from({ length: 3000 }, (_, n) => ({ id: "m" + n }));
                const from = Date.now();
                many.songs = [...many.songs].reverse();
                s.reordered = [Date.now() - from, many.values[0].id];
                console.log("TEST seen: " + JSON.stringify(s));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

OPEN_HELPER = '''#!/usr/bin/env python3
import json, sys, time
if __name__ != '__main__':  # djpull.py reads it too
    raise ImportError
SONGS = [{'id': f's{n}', 'title': f'Track {n}', 'artist': 'Orla', 'duration': 300, 'format': 'mp3'} for n in (1, 2, 3)]
starred = ['s1', 's2']
failed = False
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'playlists':
        answer.update(playlists=[{'id': 'p1', 'name': 'Warm-up', 'songCount': 3, 'duration': 900, 'readonly': False},
                                 {'id': 'broken', 'name': 'Broken', 'songCount': 40, 'duration': 900, 'readonly': False}])
    elif ask['command'] == 'playlist':
        time.sleep(1)
        if ask['playlistId'] == 'broken' and not failed:
            failed = True
            answer.update(state='unreachable', error='it timed out')
        else:  # The same song twice, as another app can leave it
            answer.update(playlist={'id': ask['playlistId'], 'name': 'Warm-up', 'duration': 900, 'readonly': False, 'songs': [SONGS[0], SONGS[1], SONGS[0]]})
    elif ask['command'] in ('star', 'starred'):
        starred += ask.get('songs', [])
        answer.update(songs=[song for song in SONGS if song['id'] in starred])
    print(json.dumps(answer), flush=True)
'''


class PlaylistOpeningTest(ShellHarnessTest):
    SHELL = OPEN_HARNESS
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}
    TIMEOUT = 60

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        (self.config / 'scripts/music/navidrome.py').write_text(OPEN_HELPER)
        self.seen = json.loads(self.run_harness()['seen'])

    def test_its_songs_room_is_kept_busy_until_they_are_read(self):
        opening = self.seen['opening']
        self.assertEqual(opening['waiting'], ['Loading…', '', ''], 'the three the list says it has')
        self.assertIn('3 songs · 15:00', opening['texts'])
        self.assertFalse([text for text in opening['texts'] if text == '0'], 'no chip counts what is not read')
        self.assertEqual(self.seen['opened']['waiting'], [])

    def test_its_actions_and_chips_hold_their_places_as_its_songs_arrive(self):
        opening, opened = self.seen['opening'], self.seen['opened']
        self.assertEqual([name for name, _ in opening['buttons']], ['editPlaylist', 'shufflePlaylist', 'playPlaylist', 'orderPlaylist', 'morePlaylist'])
        self.assertEqual(opening['buttons'], opened['buttons'])
        self.assertEqual(opening['chips'], opened['chips'])
        self.assertEqual([opening['on'], opened['on']], [0, 5], 'off until there is something to act on')

    def test_a_song_in_it_twice_has_both_its_rows(self):
        self.assertEqual(sorted(self.seen['opened']['songs'], key=lambda row: row[1]),
                         [['Track 1', 0, True, False], ['Track 2', 1, False, False], ['Track 1', 2, False, True]])
        self.assertEqual(sorted(self.seen['moved'], key=lambda row: row[1]),
                         [['Track 1', 0, True, False], ['Track 1', 1, False, False], ['Track 2', 2, False, True]], 'one moved')
        self.assertEqual(sorted(self.seen['taken'], key=lambda row: row[1]), [['Track 1', 0, True, False], ['Track 2', 1, False, True]], 'one taken out')

    def test_one_that_cannot_be_read_says_why(self):
        self.assertIn("Couldn't read this playlist: it timed out", self.seen['broken']['texts'])
        self.assertEqual(self.seen['broken']['waiting'], [])

    def test_one_that_could_not_be_read_is_asked_for_again_at_the_next_look(self):
        self.assertEqual(self.seen['again'], ['Track 1', 'Track 2', 'Track 1'])

    def test_thousands_of_songs_in_another_order_do_not_hold_the_shell_still(self):
        took, first = self.seen['reordered']
        self.assertEqual(first, 'm2999')
        self.assertLess(took, 1000, 'ms; matching each moved row against the others took over 4 s')

    def test_a_song_liked_while_liked_songs_is_open_keeps_the_other_rows(self):
        self.assertEqual(self.seen['liked'], [['Track 1', 'Track 2', 'Track 3'], True])


if __name__ == '__main__':
    unittest.main()
