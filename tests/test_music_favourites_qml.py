#!/usr/bin/env python3
"""Favourite songs in the Music tab (services/Music.qml's favourites, MusicTab's song menu and selection bar, SongRow's
heart, PlaylistsPage's Favourites) in isolated, offscreen Quickshell against a stand-in Navidrome helper that keeps
its starred songs: a favourite's row shows the heart and its menu offers to remove it, another's to add it; the
menu and the selection bar star and unstar on the server and the rows follow its answer; Favourites is the first
playlist and opens as one that fills itself. The helper's own star and getStarred2 calls are
tests/test_navidrome_helper.py's; the look is for the running shell.

Run with: python3 tests/run.py music_favourites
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
import qs.modules.ii.sidebarLeft.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    property bool watching: false // After the hearts' clicks: each change to the favourites, as the rows show it
    property var snapshots: []
    Connections {
        target: Music
        function onLikingChanged() { if (harnessRoot.watching) harnessRoot.snapshots.push(harnessRoot.hearts()); }
        function onFavouritesChanged() { if (harnessRoot.watching) harnessRoot.snapshots.push(harnessRoot.hearts()); }
    }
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
    function rowOf(label) {
        const walk = item => {
            if (item.song !== undefined && item.label === label && item.visible)
                return item;
            for (const child of item.children) {
                const found = walk(child);
                if (found)
                    return found;
            }
            return null;
        };
        return walk(page.item);
    }
    function hearts() { // The songs whose row shows the heart
        return ["Track 1", "Track 2", "Track 3", "Track 4"].filter(label => harnessRoot.named(harnessRoot.rowOf(label), "favouriteMark")[0].opacity === 1);
    }
    function menu(label) {
        harnessRoot.rowOf(label).menuRequested();
        return harnessRoot.named(page.item, "itemMenu")[0];
    }
    function pick(label) {
        const row = harnessRoot.rowOf(label);
        row.selection.toggle(row.scope, row.rows, row.place); // Ctrl+click
    }
    // Each container of the playlists' group, top to bottom: its label and subtitle
    function playlistRows() {
        const shownPage = harnessRoot.named(page.item, "page-playlists")[0];
        const found = [];
        const walk = item => {
            if (!item.visible)
                return;
            if (item.popupSegment === true && item.segmented)
                found.push([item.mapToItem(shownPage, 0, 0).y, item.label, item.subtitle]);
            for (const child of item.children)
                walk(child);
        };
        walk(shownPage);
        return found.sort((a, b) => a[0] - b[0]).map(entry => entry.slice(1));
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
        interval: 600
        running: Config.ready
        onFired: {
            const s = harnessRoot.seen;
            const selectionButton = () => harnessRoot.named(page.item, "favouriteSelection")[0];
            const favourites = () => Music.favouritesLoaded ? Music.favourites.map(song => song.id).join() : null;
            // Each step waits for the helper's answer it reads, as a slow machine takes longer than a tick
            const waits = [() => true, () => favourites() === "s1" && harnessRoot.rowOf("Track 3") !== null, () => favourites() === "s1,s2",
                () => favourites() === "s1,s2,s3", () => favourites() === "s2", () => harnessRoot.named(page.item, "page-playlists")[0].visible,
                () => harnessRoot.rowOf("Track 2") !== null, () => favourites() === "", () => harnessRoot.rowOf("Track 4") !== null,
                () => favourites() === "s1" && Object.keys(Music.liking).length === 0];
            if (!waits[harnessRoot.step]())
                return;
            switch (harnessRoot.step++) {
            case 0:
                Music.section = "songs";
                LeftSidebar.open("music");
                page.active = true;
                break;
            case 1:
                s.loaded = [Music.state, Music.favourites.map(song => song.id)];
                s.heartsAtFirst = harnessRoot.hearts();
                s.favouriteMenu = harnessRoot.texts(harnessRoot.menu("Track 1"));
                const menu = harnessRoot.menu("Track 2");
                s.otherMenu = harnessRoot.texts(menu);
                menu.choose(menu.entries.find(entry => entry.text === "Add to Liked songs"));
                break;
            case 2:
                s.heartsAfterAdding = harnessRoot.hearts();
                harnessRoot.pick("Track 2");
                s.oneFavouritePicked = selectionButton().tip;
                harnessRoot.pick("Track 3");
                s.notAllFavourites = selectionButton().tip;
                selectionButton().clicked();
                break;
            case 3:
                s.heartsAfterTheBar = harnessRoot.hearts();
                s.pickedAfter = harnessRoot.named(page.item, "selectionBar")[0].visible;
                harnessRoot.pick("Track 1");
                harnessRoot.pick("Track 3");
                selectionButton().clicked();
                break;
            case 4:
                s.heartsAfterRemoving = harnessRoot.hearts();
                Music.section = "playlists";
                break;
            case 5:
                s.playlists = harnessRoot.playlistRows();
                Music.openPlaylist(Music.favouritesId);
                break;
            case 6:
                s.opened = [Music.playlist?.name, harnessRoot.named(page.item, "editPlaylist")[0].visible];
                s.openedTexts = harnessRoot.texts(harnessRoot.named(page.item, "page-playlists")[0]);
                const inFavourites = harnessRoot.menu("Track 2");
                s.menuInFavourites = harnessRoot.texts(inFavourites);
                inFavourites.choose(inFavourites.entries.find(entry => entry.text === "Remove from Liked songs"));
                break;
            case 7:
                s.openedAfterRemoving = [Music.playlist?.id, harnessRoot.texts(harnessRoot.named(page.item, "page-playlists")[0])];
                Music.closePlaylist();
                Music.section = "songs";
                break;
            case 8: { // The row's own heart, as a click on it: the song liked at once, neither played nor picked
                const heart = label => harnessRoot.named(harnessRoot.rowOf(label), "favouriteMark")[0];
                s.heartsBeforeClicks = harnessRoot.hearts();
                heart("Track 1").clicked();
                heart("Track 4").clicked(); // Which the server refuses
                s.heartsAtOnce = harnessRoot.hearts();
                harnessRoot.watching = true;
                s.heartTip = heart("Track 1").tip;
                s.playedOrPicked = [Music.source !== null, harnessRoot.named(page.item, "selectionBar")[0].visible, harnessRoot.rowOf("Track 1").selected];
                break;
            }
            case 9:
                s.heartsAnswered = harnessRoot.hearts();
                s.refused = Music.writeError;
                s.snapshots = harnessRoot.snapshots;
                const focused = harnessRoot.named(harnessRoot.rowOf("Track 2"), "favouriteMark")[0];
                focused.forceActiveFocus(); // As a click leaves it: its opacity then reads whether the keyboard moved there
                s.focusedHeart = [focused.activeFocus, focused.opacity];
                KeyNav.focus(focused); // As the arrow keys move it there
                s.keyboardHeart = [focused.activeFocus, focused.opacity];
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
SONGS = {f's{n}': {'id': f's{n}', 'title': f'Track {n}', 'artist': 'Orla', 'artistId': 'ar1', 'album': 'A', 'albumId': 'al1',
                   'duration': 300 + n, 'bpm': 0, 'cover': '', 'created': f'2026-12-0{9 - n}T10:00:00Z'}  # Track 1 the newest
         for n in (1, 2, 3, 4)}
starred = ['s1']
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': ''}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    answer = {'id': ask['id'], 'state': 'ok', 'error': ''}
    if ask['command'] == 'star':
        with open(LOG, 'a') as log:
            log.write(json.dumps({'songs': ask['songs'], 'on': ask['on']}) + '\\n')
        if 's4' in ask['songs']:
            print(json.dumps({'id': ask['id'], 'state': 'unreachable', 'error': 'Navidrome: down'}), flush=True)
            continue
        starred = [id for id in starred if ask['on'] or id not in ask['songs']] + [id for id in ask['songs'] if ask['on'] and id not in starred]
    if ask['command'] in ('star', 'starred'):
        answer.update(songs=[SONGS[id] for id in starred])
    elif ask['command'] == 'library':
        answer.update(songs=list(SONGS.values()), albums=[], artists=[])
    elif ask['command'] == 'playlists':
        answer.update(playlists=[{'id': 'mine', 'name': 'Warm-up', 'songCount': 1, 'duration': 301, 'readonly': False, 'cover': '',
                                  'changed': ''}])
    print(json.dumps(answer), flush=True)
'''


class MusicFavouritesTest(ShellHarnessTest):
    SHELL = SHELL
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        log = self.home / 'starred.log'
        (self.config / 'scripts/music/navidrome.py').write_text(HELPER.replace('LOG', repr(str(log))))
        self.seen = json.loads(self.run_harness()['seen'])
        self.asked = [json.loads(line) for line in log.read_text().splitlines()]

    def test_the_favourites_come_from_the_server_and_carry_a_heart(self):
        self.assertEqual(self.seen['loaded'], ['ok', ['s1']], self.seen)
        self.assertEqual(self.seen['heartsAtFirst'], ['Track 1'])

    def test_the_song_menu_adds_or_removes_by_what_the_song_is(self):
        self.assertIn('Remove from Liked songs', self.seen['favouriteMenu'])
        self.assertNotIn('Add to Liked songs', self.seen['favouriteMenu'])
        self.assertIn('Add to Liked songs', self.seen['otherMenu'])
        self.assertNotIn('Remove from Liked songs', self.seen['otherMenu'])
        self.assertEqual(self.asked[0], {'songs': ['s2'], 'on': True})
        self.assertEqual(self.seen['heartsAfterAdding'], ['Track 1', 'Track 2'], 'the row follows the server')

    def test_the_selection_bar_stars_the_picks_unless_all_are_favourites(self):
        self.assertEqual(self.seen['oneFavouritePicked'], 'Remove from Liked songs')
        self.assertEqual(self.seen['notAllFavourites'], 'Add to Liked songs')
        self.assertEqual(self.asked[1:3], [{'songs': ['s2', 's3'], 'on': True}, {'songs': ['s1', 's3'], 'on': False}])
        self.assertEqual(self.seen['heartsAfterTheBar'], ['Track 1', 'Track 2', 'Track 3'])
        self.assertFalse(self.seen['pickedAfter'], 'the picks end once acted on')
        self.assertEqual(self.seen['heartsAfterRemoving'], ['Track 2'])

    def test_favourites_is_the_first_playlist_and_opens_as_one_that_fills_itself(self):
        self.assertEqual(self.seen['playlists'], [['New playlist', ''], ['Liked songs', '1 song · 5:02'], ['Warm-up', '1 song · 5:01']])
        self.assertEqual(self.seen['opened'], ['Liked songs', False], 'nothing to edit in it')
        self.assertIn('Track 2', self.seen['openedTexts'])
        self.assertIn('Starred on the server, so they show in your other music apps too.', self.seen['openedTexts'])
        self.assertIn('Remove from Liked songs', self.seen['menuInFavourites'])
        self.assertNotIn('Remove from this playlist', self.seen['menuInFavourites'], 'it is no playlist of their to change')
        playlist, texts = self.seen['openedAfterRemoving']
        self.assertEqual(self.asked[3], {'songs': ['s2'], 'on': False})
        self.assertEqual(playlist, 'favourites', 'it stays open as it empties')
        self.assertIn('None yet. Right-click a song and pick Add to Liked songs.', texts)
        self.assertNotIn('Track 2', texts)

    def test_a_click_on_the_rows_heart_likes_it_at_once_and_a_refusal_takes_it_back(self):
        self.assertEqual(self.seen['heartsBeforeClicks'], [])
        self.assertEqual(self.seen['heartsAtOnce'], ['Track 1', 'Track 4'], 'both flip before the server answers')
        self.assertEqual(self.seen['heartTip'], 'Remove from Liked songs')
        self.assertEqual(self.seen['playedOrPicked'], [False, False, False], 'the click neither plays the song nor picks it')
        self.assertEqual(self.asked[4:], [{'songs': ['s1'], 'on': True}, {'songs': ['s4'], 'on': True}], 'one ask a click')
        self.assertEqual(self.seen['heartsAnswered'], ['Track 1'], 'the refused one flips back')
        self.assertTrue(self.seen['snapshots'], self.seen)
        self.assertEqual(self.seen['focusedHeart'], [True, 0], 'a focus that is not the keyboard\'s leaves the outline to the pointer')
        self.assertEqual(self.seen['keyboardHeart'], [True, 1], 'the keyboard\'s focus shows it, at once')
        for hearts in self.seen['snapshots']:
            self.assertIn('Track 1', hearts, f'the liked song never blinks off while the other is answered: {self.seen["snapshots"]}')
        self.assertEqual(self.seen['refused'], 'Navidrome: down', 'and the tab says why')


if __name__ == '__main__':
    unittest.main()
