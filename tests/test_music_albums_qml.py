#!/usr/bin/env python3
"""The Music tab's Albums (sidebarLeft/music/AlbumsPage.qml, AlbumPage.qml) and the way the search leads into Albums
and Songs, in isolated, offscreen Quickshell against a stand-in Navidrome helper that keeps their liked albums (no mpv:
what would play is read from the service's outbox). Albums opens on Liked once they have liked any and on All with none;
All and Liked count their albums, and the Genre menu counts the genres of what shows; a genre that leaves nothing says
so with a way out; the order is picked from the heading. An album opens with its artist, year and genre, its songs'
count and length, and its songs by disc and track, a heading per disc only when there are several; Play, Shuffle and
a tap play its songs, and the heart likes it on the server. An album tapped in the search opens its page, and an
artist shows Songs narrowed to them, which their chip clears. Navidrome's "[Unknown Album]" entries, its songs with no
album tag, are no album: left out of the grid, the counts, the liked albums and the search, their songs still in Songs,
and All says at its end how many there are, with the way to Songs. The look and the gaps are for the renders (CLAUDE.md,
"What not to test").

Run with: python3 tests/run.py music_albums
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
import qs.modules.common.functions
import qs.modules.common.widgets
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
        const result = typeof item.text === "string" && item.visible && item.text.length > 0 ? [item.text] : [];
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
    function shows(item) { // It and every item it is in are visible
        for (let node = item; node; node = node.parent)
            if (!node.visible)
                return false;
        return true;
    }
    // The covers the grid shows, row by row, by title
    function covers() {
        h.settle(page.item);
        return h.named(h.named(page.item, "page-albums")[0], "albumCover").filter(cover => h.shows(cover) && cover.parent.index >= 0)
            .map(cover => [cover.mapToItem(page.item, 0, 0), cover.album.name])
            .sort((a, b) => a[0].y - b[0].y || a[0].x - b[0].x).map(entry => entry[1]);
    }
    // Each chip as [label, count, on]: All, Liked, Genre
    function chips() {
        return ["albumsAll", "albumsLiked", "albumsGenre"].map(name => {
            const chip = h.in_("page-albums", name);
            return [chip.label, chip.count, chip.toggled];
        });
    }
    function taken() { // The grid shows what is picked: it takes it once the last albums have faded out
        const albums = h.named(page.item, "page-albums")[0];
        return albums.view === albums.picks;
    }
    function heading() { // The grid's heading: its label and the order it names
        const heading = h.in_("page-albums", "albumsHeading");
        return [heading.label, heading.note];
    }
    // The open album's rows top to bottom: a disc's heading as its label, a song as [number, title, artist line]
    function albumRows() {
        h.settle(page.item);
        const list = h.named(page.item, "page-album")[0];
        const found = [];
        const walk = item => {
            if (!item.visible)
                return;
            if (item.objectName === "discHeading")
                found.push([item.mapToItem(list, 0, 0).y, item.label]);
            else if (item.song !== undefined && typeof item.played === "function" && item.place >= 0)
                found.push([item.mapToItem(list, 0, 0).y, [h.named(item, "trackNumber")[0].text, item.label, item.subtitle, item.segmentTopRadius, item.segmentBottomRadius]]);
            for (const child of item.children)
                walk(child);
        };
        walk(list);
        return found.sort((a, b) => a[0] - b[0]).map(entry => entry[1]);
    }
    function albumHead() {
        const head = h.named(page.item, "albumHead")[0];
        return [h.named(page.item, "pageHeading")[0].label, h.named(head, "itemNext")[0].text, h.named(head, "itemFacts")[0].visible ? h.named(head, "itemFacts")[0].text : "",
            h.named(head, "itemLeft")[0].text];
    }
    function heart() {
        const heart = h.named(page.item, "likeAlbum")[0];
        return [heart.symbolFilled, heart.tip];
    }
    function click(item) {
        pointer.mouseClick(item, item.width / 2, item.height / 2, Qt.LeftButton);
    }
    readonly property Item menu: page.item ? h.named(page.item, "itemMenu")[0] : null
    function menuOf(name) { // The menu a chip or button opened: beside it, its title, each entry's icon, text and count
        return [h.menu.shown, h.menu.anchorItem === h.in_("page-albums", name), h.menu.title, h.menu.entries.map(entry => [entry.icon, entry.text, entry.note ?? ""])];
    }
    function choose(text) {
        h.menu.choose(h.menu.entries.find(entry => entry.text === text));
    }
    function played() { // What the last list played: the song it starts with (replace), then those after it (append)
        return Music.outbox.filter(args => args[0] === "loadfile").map(args => [args[2], args[1].split("/stream/")[1]]);
    }
    function songRows() {
        h.settle(page.item);
        const found = [];
        const walk = item => {
            if (item.song !== undefined && typeof item.played === "function" && item.visible && item.place >= 0)
                found.push(item);
            for (const child of item.children)
                walk(child);
        };
        walk(h.named(page.item, "page-songs")[0]);
        return found.sort((a, b) => a.place - b.place).map(row => row.song.title);
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    readonly property var search: page.item ? h.named(page.item, "page-search")[0] : null

    TestCase { id: pointer; when: false }
    FloatingWindow {
        implicitWidth: 640
        implicitHeight: 1000
        PointerWatch {} // As the sidebar has: a press says the pointer drives again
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
            Music.section = "albums";
            LeftSidebar.open("music");
            page.active = true;
        },
        () => Music.albums.length > 0 && Music.likedAlbums.length > 0 && Music.songs.length > 0, // The helper's answers come in
        () => {
            h.say("opened on", [h.chips(), h.heading(), h.covers()]);
            h.say("loose on liked", h.in_("page-albums", "albumsLoose").visible);
            h.click(h.in_("page-albums", "albumsGenre"));
        },
        () => {
            h.say("liked genres", h.menuOf("albumsGenre"));
            h.menu.close();
            h.click(h.in_("page-albums", "albumsAll"));
            h.say("all picked", [h.chips().map(chip => chip[2]), h.heading()[0], h.covers()]);
        },
        () => h.taken(),
        () => {
            h.say("all", [h.chips(), h.heading(), h.covers()]);
            h.settle(page.item);
            const loose = h.in_("page-albums", "albumsLoose");
            h.say("loose", [h.shows(loose), loose.muted, loose.label, loose.showChevron]);
            KeyNav.focus(h.in_("page-albums", "albumsAll"));
            pointer.keyClick(Qt.Key_Right);
            h.say("keyed", [h.chips().map(chip => chip[2]), h.taken(), h.in_("page-albums", "albumGrid").opacity]);
            pointer.keyClick(Qt.Key_Left);
            h.click(h.in_("page-albums", "albumsGenre"));
        },
        () => {
            h.say("all genres", h.menuOf("albumsGenre"));
            h.choose("Dub Techno");
        },
        () => h.taken(),
        () => {
            h.say("a genre", [h.chips(), h.covers()]);
            h.say("loose in a genre", h.in_("page-albums", "albumsLoose").visible);
            h.click(h.in_("page-albums", "albumsLiked"));
        },
        () => h.taken(),
        () => {
            const empty = h.in_("page-albums", "albumsEmpty");
            h.say("nothing left", [h.covers(), empty.visible, empty.label, h.in_("page-albums", "albumsWayOut").label]);
            h.click(h.in_("page-albums", "albumsWayOut"));
        },
        () => h.taken(),
        () => {
            h.say("way out", [h.chips(), h.covers(), h.in_("page-albums", "albumsEmpty").visible]);
            h.in_("page-albums", "albumsOrder").clicked();
            h.say("orders", h.menuOf("albumsOrder"));
            h.choose("Year");
        },
        () => h.taken(),
        () => {
            h.say("by year", [h.heading(), h.covers()]);
            const cover = h.named(h.named(page.item, "page-albums")[0], "albumCover")
                .find(cell => cell.album.name === "Night Drive" && h.shows(cell) && cell.parent.index >= 0); // Not a pooled cell an earlier order left
            h.click(cover);
        },
        () => {
            h.say("album open", [Music.section, h.named(page.item, "sections")[0].visible, h.named(page.item, "page-album")[0].visible]);
            h.say("album head", h.albumHead());
            h.say("album rows", h.albumRows());
            h.say("heart", h.heart());
            Music.outbox = [];
            h.click(h.named(page.item, "playAlbum")[0]);
            h.say("play", h.played()); // At once: with no mpv to take them, the player's end clears them
            Music.outbox = [];
            h.named(page.item, "shuffleAlbum")[0].clicked();
            h.say("shuffle", h.played());
            Music.outbox = [];
            const zulu = h.named(page.item, "page-album")[0];
            const walk = item => item.song?.title === "Zulu" && typeof item.played === "function" ? item : item.children.reduce((found, child) => found ?? walk(child), null);
            h.click(walk(zulu));
            h.say("tapped", h.played());
            h.click(h.named(page.item, "likeAlbum")[0]);
            h.say("heart at once", h.heart());
        },
        () => {
            if (Object.keys(Music.liking).length > 0) // The server's answer is on its way
                return false;
            h.say("heart answered", [h.heart(), h.in_("page-albums", "albumsLiked").count]);
            h.click(h.named(page.item, "backButton")[0]);
        },
        () => {
            h.say("back", [h.named(page.item, "page-album")[0].visible, h.named(page.item, "sections")[0].visible, h.covers()]);
            h.search.openRequested({ kind: "album", id: "al2", name: "Blue Hour" });
        },
        () => {
            if (!h.named(page.item, "page-albums")[0].visible)
                return false;
            h.say("album from search", [Music.section, h.albumHead(), h.albumRows()]);
            h.click(h.named(page.item, "backButton")[0]);
            h.search.openRequested({ kind: "artist", id: "ar2", name: "Nova" });
        },
        () => {
            if (!h.named(page.item, "page-songs")[0].visible) // Once the page before has faded out
                return false;
            const chip = h.in_("page-songs", "filterArtist");
            h.say("artist from search", [Music.section, h.songRows(), [chip.visible, chip.label]]);
            h.click(chip);
        },
        () => {
            h.say("artist cleared", [h.songRows(), h.in_("page-songs", "filterArtist").visible]);
            Music.section = "albums";
            h.named(page.item, "page-albums")[0].picked = ""; // As the shell starts, with nothing liked
            Music.likedAlbums = [];
        },
        () => {
            h.say("none liked", [h.chips(), h.heading()]);
            const albums = h.named(page.item, "page-albums")[0];
            albums.opened = "gone";
            h.say("unknown album", [albums.opened, h.named(page.item, "page-album")[0].visible]);
        },
        () => {
            h.settle(page.item);
            h.click(h.in_("page-albums", "albumsLoose"));
        },
        () => {
            if (!h.named(page.item, "page-songs")[0].visible)
                return false;
            h.say("to songs", [Music.section, h.songRows()]);
            Music.search("blue");
        },
        () => {
            if (Music.searchPending || Music.found === null)
                return false;
            h.say("searched", [Music.found.albums.map(album => album.name), Music.found.from.album]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer { // A step that returns false is tried again on the next tick: what it reads isn't there yet
        interval: 500
        running: Config.ready
        onFired: {
            if (h.step === 0)
                Music.load();
            if (h.steps[h.step]() !== false)
                h.step++;
        }
    }
}
'''

HELPER = '''#!/usr/bin/env python3
import json, sys
def song(id, title, album, disc, track, artist='Orla', artistId='ar1'):
    return {'id': id, 'title': title, 'artist': artist, 'artistId': artistId, 'album': album, 'albumId': album, 'duration': 300,
            'bpm': 0, 'cover': '', 'created': f'2026-12-01T10:00:{int(id[1:]):02d}Z', 'genre': '', 'year': 0, 'format': 'flac', 'track': track, 'disc': disc}
SONGS = [song('s1', 'Zulu', 'al1', 2, 1), song('s2', 'Alpha', 'al1', 1, 2), song('s3', 'Bravo', 'al1', 1, 1),
         song('s4', 'Yankee', 'al1', 2, 2, 'Guest', 'ar3'), song('s5', 'Echo', 'al2', 1, 2, 'Nova', 'ar2'),
         song('s6', 'Delta', 'al2', 0, 0, 'Nova', 'ar2'), song('s7', 'Kilo', 'al4', 1, 1, 'Kiln', 'ar4'),
         song('s8', 'Lima', 'un1', 0, 0), song('s9', 'Mike', 'un2', 0, 0, 'Nova', 'ar2'), song('s10', 'Oscar', 'un2', 0, 0, 'Nova', 'ar2')]
ALBUMS = [{'id': 'al1', 'name': 'Night Drive', 'artist': 'Orla', 'songCount': 4, 'cover': '', 'created': '2026-12-03T10:00:00Z', 'year': 2024, 'genre': 'Hard Techno'},
          {'id': 'al2', 'name': 'Blue Hour', 'artist': 'Nova', 'songCount': 2, 'cover': '', 'created': '2026-12-05T10:00:00Z', 'year': 2022, 'genre': 'Dub Techno'},
          {'id': 'al3', 'name': 'Afterglow', 'artist': 'Orla', 'songCount': 0, 'cover': '', 'year': 0, 'genre': ''},
          {'id': 'al4', 'name': 'Concrete', 'artist': 'Kiln', 'songCount': 1, 'cover': '', 'created': '2026-12-01T10:00:00Z', 'year': 2025, 'genre': 'Hard Techno'},
          {'id': 'un1', 'name': '[Unknown Album]', 'artist': 'Orla', 'songCount': 1, 'cover': '', 'year': 0, 'genre': 'Hard Techno'},
          {'id': 'un2', 'name': '[Unknown Album]', 'artist': 'Nova', 'songCount': 2, 'cover': '', 'year': 0, 'genre': 'Dub Techno'}]
liked = ['al1', 'al4', 'un2']
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': 'http://proxy.invalid'}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'star':
        with open(LOG, 'a') as log:
            log.write(json.dumps({key: value for key, value in ask.items() if key != 'id'}) + '\\n')
        gone = ask.get('albums', [])
        liked = [id for id in liked if ask['on'] or id not in gone] + [id for id in gone if ask['on'] and id not in liked]
    if ask['command'] in ('star', 'starred'):
        answer.update(songs=[], albums=[album for album in ALBUMS if album['id'] in liked])
    elif ask['command'] == 'library':
        answer.update(songs=SONGS, albums=ALBUMS, artists=[])
    elif ask['command'] == 'search':
        answer.update(words=ask['words'], songs=[], albums=[ALBUMS[1], ALBUMS[5]], artists=[], more={'songs': False, 'albums': False, 'artists': False})
    elif ask['command'] == 'playlists':
        answer.update(playlists=[])
    print(json.dumps(answer), flush=True)
'''


class MusicAlbumsTest(ShellHarnessTest):
    SHELL = SHELL
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        log = self.home / 'starred.log'
        (self.config / 'scripts/music/navidrome.py').write_text(HELPER.replace('LOG', repr(str(log))))
        self.values = self.run_harness()
        self.asked = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def seen(self, key):
        return json.loads(self.values[key])

    def test_albums_open_on_liked_once_any_is_liked(self):
        self.assertEqual(self.seen('opened on'), [[['All', '4', False], ['Liked', '2', True], ['Genre', '', False]],
                                                  ['Liked albums', 'Recently added, newest first'], ['Night Drive', 'Concrete']])

    def test_albums_open_on_all_with_none_liked(self):
        self.assertEqual(self.seen('none liked'), [[['All', '4', True], ['Liked', '0', False], ['Genre', '', False]], ['All albums', 'Year, newest first']],
                         'the order picked stays')

    def test_the_chip_answers_at_once_and_the_grid_once_the_last_albums_have_faded_out(self):
        on, heading, covers = self.seen('all picked')
        self.assertEqual(on, [True, False, False])
        self.assertEqual([heading, sorted(covers)], ['Liked albums', sorted(self.seen('opened on')[2])])

    def test_a_chip_the_arrows_pick_changes_the_grid_at_once(self):
        self.assertEqual(self.seen('keyed'), [[False, True, False], True, 1])

    def test_all_shows_every_album(self):
        self.assertEqual(self.seen('all'), [[['All', '4', True], ['Liked', '2', False], ['Genre', '', False]],
                                            ['All albums', 'Recently added, newest first'], ['Blue Hour', 'Night Drive', 'Concrete', 'Afterglow']],
                         'the newest first, and an album with no date last')

    def test_the_genre_menu_counts_the_albums_that_show_most_first(self):
        self.assertEqual(self.seen('liked genres'), [True, True, 'Genre', [['check', 'Any genre', '2'], ['', 'Hard Techno', '2']]])
        self.assertEqual(self.seen('all genres'), [True, True, 'Genre', [['check', 'Any genre', '4'], ['', 'Hard Techno', '2'],
                                                                         ['', 'Dub Techno', '1']]],
                         'an album with no genre tag is in Any genre alone')

    def test_a_genre_narrows_the_grid_and_names_itself_on_the_chip(self):
        self.assertEqual(self.seen('a genre'), [[['All', '4', True], ['Liked', '2', False], ['Dub Techno', '', True]], ['Blue Hour']])

    def test_a_genre_that_leaves_nothing_says_so_with_a_way_out(self):
        self.assertEqual(self.seen('nothing left'), [[], True, 'No album of Dub Techno here', 'Any genre'])
        self.assertEqual(self.seen('way out'), [[['All', '4', False], ['Liked', '2', True], ['Genre', '', False]], ['Night Drive', 'Concrete'], False])

    def test_the_order_is_picked_from_the_heading(self):
        self.assertEqual(self.seen('orders'), [True, True, 'Order', [['check', 'Recently added', ''], ['sort_by_alpha', 'Name', ''],
                                                                ['person', 'Artist', ''], ['calendar_month', 'Year', '']]],
                         'Recently added, from the date Navidrome gives each album, first and picked')
        self.assertEqual(self.seen('by year'), [['Liked albums', 'Year, newest first'], ['Concrete', 'Night Drive']], 'the newest year first')

    def test_an_album_opens_in_place_of_the_sections_with_its_facts(self):
        self.assertEqual(self.seen('album open'), ['albums', False, True])
        self.assertEqual(self.seen('album head'), ['Night Drive', 'Orla', '2024 · Hard Techno', '4 songs · 20:00'])

    def test_an_albums_songs_go_by_disc_then_track_under_a_heading_per_disc(self):
        self.assertEqual(self.seen('album rows'), [
            'Disc 1', ['1', 'Bravo', '', 20, 4], ['2', 'Alpha', '', 4, 20],
            'Disc 2', ['1', 'Zulu', '', 20, 4], ['2', 'Yankee', 'Guest', 4, 20]],
            "each disc a group; the artist only where it isn't the album's")

    def test_a_song_with_no_disc_tag_is_on_the_first_disc_and_one_with_no_track_is_last_with_no_number(self):
        head, rows = self.seen('album from search')[1:]
        self.assertEqual(head, ['Blue Hour', 'Nova', '2022 · Dub Techno', '2 songs · 10:00'])
        self.assertEqual(rows, [['2', 'Echo', '', 20, 4], ['', 'Delta', '', 4, 20]], 'one disc, so no heading')

    def test_play_shuffle_and_a_tap_play_the_albums_songs(self):
        self.assertEqual(self.seen('play'), [['replace', 's3'], ['append', 's2'], ['append', 's1'], ['append', 's4']])
        shuffled = self.seen('shuffle')
        self.assertEqual(shuffled[0][0], 'replace')
        self.assertEqual(sorted(id for _, id in shuffled), ['s1', 's2', 's3', 's4'])
        self.assertEqual(self.seen('tapped'), [['replace', 's1'], ['append', 's4']], 'from that song on, in the album order')

    def test_the_heart_likes_and_unlikes_the_album_on_the_server(self):
        self.assertEqual(self.seen('heart'), [True, 'Remove from Liked albums'])
        self.assertEqual(self.seen('heart at once'), [False, 'Add to Liked albums'], 'it flips before the server answers')
        self.assertEqual(self.seen('heart answered'), [[False, 'Add to Liked albums'], '1'])
        self.assertEqual(self.asked, [{'command': 'star', 'albums': ['al1'], 'on': False}])

    def test_back_shows_the_grid_and_the_sections_again(self):
        self.assertEqual(self.seen('back'), [False, True, ['Concrete']], 'the album unliked has left Liked')

    def test_an_album_tapped_in_the_search_opens_its_page(self):
        self.assertEqual(self.seen('album from search')[0], 'albums')

    def test_an_album_the_library_does_not_hold_does_not_stay_asked_for(self):
        self.assertEqual(self.seen('unknown album'), ['', False], 'or it would open by itself at the next refresh')

    def test_an_artist_tapped_in_the_search_shows_songs_narrowed_to_them_and_their_chip_clears_it(self):
        self.assertEqual(self.seen('artist from search'), ['songs', ['Oscar', 'Mike', 'Delta', 'Echo'], [True, 'Nova']],
                         'in Songs\' order, the newest first')
        self.assertEqual(self.seen('artist cleared'), [['Oscar', 'Mike', 'Lima', 'Kilo', 'Delta', 'Echo', 'Yankee', 'Bravo', 'Alpha', 'Zulu'], False])

    def test_all_ends_with_how_many_songs_have_no_album_and_the_way_to_songs(self):
        self.assertEqual(self.seen('loose'), [True, True, '3 songs with no album are in Songs', True])
        self.assertEqual(self.seen('to songs')[0], 'songs')
        self.assertIn('Lima', self.seen('to songs')[1], 'a song with no album is in Songs')

    def test_the_row_of_songs_with_no_album_shows_only_on_all_with_any_genre(self):
        self.assertFalse(self.seen('loose on liked'))
        self.assertFalse(self.seen('loose in a genre'))

    def test_the_search_leaves_out_the_unknown_album_entries_and_pages_from_what_navidrome_answered(self):
        self.assertEqual(self.seen('searched'), [['Blue Hour'], 2])


if __name__ == '__main__':
    unittest.main()
