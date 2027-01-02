#!/usr/bin/env python3
"""The item menu (ItemMenu), in isolated, offscreen Quickshell (tests/shell_harness.py): in a card narrower than its
content, a long name or entry shortens, so the menu stays inside what it is drawn in; and, with real clicks
(QtTest), it grows from what opened it and closes as a desktop menu does; and one with more entries than fit scrolls.
Run with: python3 tests/run.py item_menu
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 400
        Item {
            id: card
            width: 260
            height: 300
            Item { id: row; y: 40; width: card.width; height: 44 }
            ItemMenu { id: menu }
        }
    }
    Timer {
        interval: 100
        running: ForkConfig.ready
        onTriggered: {
            menu.openAt(row, "A pull request with a name far longer than any card is wide, ".repeat(4),
                [{icon: "open_in_new", text: "Open on GitHub"}, {icon: "merge", text: "An entry whose words run past the card as well, on and on"}]);
            read.start();
        }
    }
    Timer {
        id: read
        interval: 200
        onTriggered: {
            console.log("TEST seen: " + JSON.stringify({ shown: menu.shown, left: menu.x, right: menu.x + menu.width, card: card.width }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ItemMenuTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_a_long_name_stays_inside_a_narrow_card(self):
        self.assertTrue(self.seen['shown'])
        self.assertGreaterEqual(self.seen['left'], 0)
        self.assertLessEqual(self.seen['right'], self.seen['card'])


CLICKS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.bar
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property int played: 0
    property int chosen: 0
    readonly property var entries: [{icon: "play_arrow", text: "Play", action: () => harness.chosen++}, {icon: "queue_music", text: "Queue"}]
    function log(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function at(item) {
        return item.mapToItem(card, 0, 0);
    }
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 400
        Item {
            id: card
            anchors.fill: parent
            component Song: MouseArea { // A song's row: a click plays it, a right press asks for its menu
                width: card.width
                height: 44
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onPressed: mouse => { if (mouse.button === Qt.RightButton) menu.openAt(this, "Song", harness.entries); }
                onClicked: mouse => { if (mouse.button === Qt.LeftButton) harness.played++; }
            }
            Song { id: first; y: 40 }
            Song { id: second; y: 120 }
            MouseArea { // A cover: its menu opens on the right click's release
                id: cover
                x: 20; y: 220; width: 60; height: 60
                acceptedButtons: Qt.RightButton
                onClicked: menu.openAt(cover, "Cover", harness.entries)
            }
            MouseArea { // A ⋮ button: its click opens the menu
                id: more
                x: 300; y: 300; width: 30; height: 30
                onClicked: menu.openAt(more, "Song", harness.entries)
            }
            ItemMenu { id: menu }
        }
    }
    TestCase { id: test; when: false }
    Timer {
        interval: 100
        running: ForkConfig.ready
        onTriggered: {
            test.mouseClick(more, 15, 15, Qt.LeftButton);
            test.wait(400);
            harness.log("from its opener", {origin: [menu.origin.x, menu.origin.y], width: menu.width, height: menu.height,
                scale: [menu.transform[0].xScale, menu.opacity]});

            test.mouseClick(first, 10, 20, Qt.LeftButton);
            harness.log("left click outside", [menu.shown, harness.played]);
            test.mouseClick(first, 10, 20, Qt.LeftButton);
            harness.log("next left click", harness.played);

            test.mousePress(first, 150, 20, Qt.RightButton);
            test.mouseRelease(first, 150, 20, Qt.RightButton);
            test.wait(400);
            const firstAt = [menu.shown, menu.anchorItem === first, menu.x, menu.y, menu.origin.x, menu.origin.y];
            test.mousePress(second, 90, 10, Qt.RightButton);
            const switching = menu.opacity;
            test.mouseRelease(second, 90, 10, Qt.RightButton);
            harness.log("right clicks", {first: firstAt, second: [menu.shown, menu.anchorItem === second, menu.x, menu.y, menu.origin.x, menu.origin.y],
                switching, elevation: Appearance.sizes.elevationMargin, played: harness.played});

            test.wait(400);
            const entry = test.findChild(menu, "menuEntry0");
            const onEntry = entry.mapToItem(card, entry.width / 2, entry.height / 2);
            test.mouseClick(card, onEntry.x, onEntry.y, Qt.LeftButton);
            harness.log("entry", [harness.chosen, menu.shown, harness.played]);

            test.mousePress(second, 90, 10, Qt.RightButton);
            test.mouseRelease(second, 90, 10, Qt.RightButton);
            test.wait(400);
            const edge = Appearance.sizes.elevationMargin;
            test.mouseClick(card, menu.x + edge + 1, menu.y + edge + 1, Qt.LeftButton); // Its padding, on no entry
            harness.log("padding", [menu.shown, harness.played]);
            menu.close();
            test.wait(400);

            test.mouseClick(cover, 30, 40, Qt.RightButton);
            harness.log("cover", [menu.shown, menu.anchorItem === cover, menu.x, menu.y, harness.at(cover).x + 30, harness.at(cover).y + 40]);
            test.wait(400);
            menu.close();
            test.wait(60);
            const midway = menu.opacity;
            menu.openAt(cover, "Cover", harness.entries);
            test.wait(30);
            harness.log("reopened on its way out", [midway, menu.opacity, menu.transform[0].xScale]);
            menu.close();
            test.wait(400);
            harness.log("gone", [menu.visible, menu.transform[0].xScale]);

            test.mouseClick(more, 15, 15, Qt.LeftButton);
            const firstClick = menu.shown;
            test.wait(300);
            test.mouseClick(more, 15, 15, Qt.LeftButton);
            const secondClick = menu.shown;
            test.wait(300);
            test.mouseClick(more, 15, 15, Qt.LeftButton);
            harness.log("its opener toggles it", [firstClick, secondClick, menu.shown]);
            test.wait(300);

            test.mousePress(first, 150, 20, Qt.RightButton);
            test.mouseRelease(first, 150, 20, Qt.RightButton);
            test.wait(400);
            test.mouseClick(cover, 30, 40, Qt.RightButton);
            harness.log("from a song to a cover", [menu.anchorItem === cover, menu.opacity, menu.transform[0].xScale]);
            menu.close();
            test.wait(400);

            const back = []; // Opened with the keyboard on the ⋮, then closed each way
            for (const key of [Qt.Key_Escape, Qt.Key_Return]) {
                more.forceActiveFocus();
                menu.openAt(more, "Song", harness.entries);
                back.push(more.activeFocus);
                test.keyClick(key);
                back.push(menu.shown, more.activeFocus);
                test.wait(300);
            }
            harness.log("focus back", back);

            KeyNav.shown = true;
            menu.openAt(second, "Song", harness.entries);
            harness.log("from the keyboard", [menu.shown, menu.opacity, menu.transform[0].xScale]);
            KeyNav.shown = false;
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ItemMenuClicksTest(ShellHarnessTest):
    SHELL = CLICKS

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_it_grows_from_its_opener(self):
        seen = self.values['from its opener']
        # The ⋮ (300, 300, 30 square) near the card's corner: the menu goes over it, its right edge at the button's, so
        # the button's middle is 15 px in from the menu's right and below its bottom edge, where it is pulled to.
        self.assertEqual(seen['origin'], [seen['width'] - 15, seen['height']], "its origin is its opener's middle, on the menu's nearest edge")
        self.assertEqual(seen['scale'], [1, 1], 'then it rests at its size, opaque')

    def test_a_left_click_outside_only_closes_it(self):
        self.assertEqual(self.values['left click outside'], [False, 0], 'the click closes the menu and does not also play the song')
        self.assertEqual(self.values['next left click'], 1, 'the next one plays it')

    def test_a_right_click_on_another_song_opens_its_menu_at_the_pointer(self):
        seen = self.values['right clicks']
        elevation = seen['elevation']
        self.assertEqual(seen['first'], [True, True, 150 - elevation, 40 + 20 - elevation, elevation, elevation],
                         "the menu's corner is where the pointer is, and it grows from there")
        shown, on_second, x, y, origin_x, origin_y = seen['second']
        self.assertEqual([shown, on_second, x, y], [True, True, 90 - elevation, 120 + 10 - elevation],
                         "a right click on another song moves the menu to it, where the pointer is")
        self.assertEqual([origin_x, origin_y], [elevation, elevation])
        self.assertEqual(seen['switching'], 1, 'from one menu to the next it shows at once, with no fade')
        self.assertEqual(seen['played'], 1, 'and nothing plays')

    def test_a_click_on_the_menu_reaches_its_entry(self):
        self.assertEqual(self.values['entry'], [1, False, 1])

    def test_a_click_on_the_menus_padding_stays_on_the_menu(self):
        self.assertEqual(self.values['padding'], [True, 1], 'it neither closes the menu nor plays the song under it')

    def test_a_menu_opened_on_a_right_clicks_release_opens_at_the_pointer(self):
        shown, on_cover, x, y, pointer_x, pointer_y = self.values['cover']
        self.assertTrue(shown and on_cover)
        self.assertLessEqual(abs(x - pointer_x), 20)
        self.assertLessEqual(abs(y - pointer_y), 20)

    def test_a_second_click_on_its_opener_closes_it(self):
        self.assertEqual(self.values['its opener toggles it'], [True, False, True], 'a second click closes it, a third opens it')

    def test_closed_it_gives_the_focus_back(self):
        self.assertEqual(self.values['focus back'], [False, False, True] * 2, 'by Escape, then by choosing an entry')

    def test_moved_or_opened_from_the_keyboard_it_shows_at_once(self):
        self.assertEqual(self.values['from a song to a cover'], [True, 1, 1],
                         "a cover's menu opens on the right click's release, after its press closed the song's: it still shows at once")
        self.assertEqual(self.values['from the keyboard'], [True, 1, 1], 'an action from the keyboard does not animate')

    def test_reopened_on_its_way_out_it_turns_round(self):
        midway, after, scale = self.values['reopened on its way out']
        self.assertTrue(0 < midway < 1, midway)
        self.assertGreater(after, midway, 'it fades back in from where it was rather than from nothing')
        self.assertEqual(scale, 1, 'and does not shrink to grow again')
        self.assertEqual(self.values['gone'], [False, 0.95], 'once gone, its next open grows from 95% again')


LONG = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property int chosen: -1
    property int under: 0
    function entries(count) {
        return Array.from({length: count}, (_, n) => ({text: "Genre " + n, note: String(n), action: () => harness.chosen = n}));
    }
    function log(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function wheel(steps) {
        for (let n = 0; n < steps; n++) {
            test.mouseWheel(card, 130, 200, 0, -120);
            test.wait(10);
        }
        test.wait(400);
    }
    function look() {
        const list = test.findChild(menu, "menuEntries"), last = test.findChild(menu, "menuEntry39");
        const at = last?.mapToItem(list, 0, 0).y ?? -1;
        return {top: menu.y, bottom: menu.y + menu.height, scrolls: list.scrolls, from: list.contentY, lastShown: !!last && at >= 0 && at + last.height <= list.height + 1};
    }
    FloatingWindow {
        implicitWidth: 400
        implicitHeight: 400
        Item {
            id: card
            width: 260
            height: 300
            MouseArea { anchors.fill: parent; onWheel: harness.under++ } // The list the menu lies over
            Item { id: row; y: 40; width: card.width; height: 44 }
            ItemMenu { id: menu }
        }
    }
    TestCase { id: test; when: false }
    Timer {
        interval: 100
        running: ForkConfig.ready
        onTriggered: {
            menu.openAt(row, "Genre", harness.entries(40));
            test.wait(400);
            harness.log("long", harness.look());
            const name = menu.mapToItem(card, menu.width / 2, Appearance.sizes.elevationMargin + 16);
            harness.wheel(8);
            test.mouseClick(card, name.x, name.y); // Entries are scrolled under the name
            test.mouseClick(card, name.x, menu.y + menu.height - Appearance.sizes.elevationMargin - 2); // and past the end
            harness.log("beside the entries", [menu.shown, harness.chosen, test.findChild(menu, "menuEntries").contentY > 100]);
            harness.wheel(120);
            harness.log("wheeled", harness.look());
            const list = test.findChild(menu, "menuEntries");
            test.tryVerify(() => list.atYEnd && !list.moving); // A press on one still moving only stops it
            test.mouseClick(test.findChild(menu, "menuEntry39"));
            harness.log("chosen", harness.chosen);
            test.wait(400);

            menu.openAt(row, "Genre", harness.entries(40));
            test.wait(400);
            harness.log("again", harness.look());
            test.keyClick(Qt.Key_Up); // Round to the last one
            harness.log("by keys", harness.look());
            test.keyClick(Qt.Key_Down);
            harness.log("round", harness.look());
            menu.close();
            test.wait(400);

            menu.openAt(row, "Genre", harness.entries(3));
            test.wait(400);
            harness.under = 0;
            const inside = menu.mapToItem(card, menu.width / 2, menu.height / 2);
            test.mouseWheel(card, inside.x, inside.y, 0, -120);
            harness.log("short", {look: harness.look(), under: harness.under});
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class LongItemMenuTest(ShellHarnessTest):
    SHELL = LONG

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_a_long_menu_stays_inside_what_it_is_drawn_in(self):
        seen = self.values['long']
        self.assertGreaterEqual(seen['top'], 0)
        self.assertLessEqual(seen['bottom'], 300)
        self.assertEqual([seen['scrolls'], seen['from'], seen['lastShown']], [True, 0, False])

    def test_the_wheel_reaches_its_last_entry(self):
        self.assertTrue(self.values['wheeled']['lastShown'], self.values)
        self.assertEqual(self.values['chosen'], 39)

    def test_an_entry_scrolled_out_takes_no_click(self):
        self.assertEqual(self.values['beside the entries'], [True, -1, True])

    def test_opened_again_it_starts_at_the_top_and_the_arrows_scroll_to_what_they_reach(self):
        self.assertEqual(self.values['again']['from'], 0)
        self.assertTrue(self.values['by keys']['lastShown'], self.values)
        self.assertEqual(self.values['round']['from'], 0)

    def test_a_short_one_does_not_scroll_nor_does_what_is_under_it(self):
        self.assertFalse(self.values['short']['look']['scrolls'])
        self.assertEqual(self.values['short']['under'], 0)


if __name__ == '__main__':
    unittest.main()
