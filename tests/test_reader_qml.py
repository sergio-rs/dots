#!/usr/bin/env python3
"""The shell's manga reader (services/Reader.qml, modules/ii/reader) in isolated, offscreen Quickshell, with its real
helper against a stand-in Kavita (fake_kavita.py): what opens it and where, what a key, a click, a wheel and a swipe turn,
the sidebar closed and the shell stopped in the middle of a page, two pages in its window, its end, and what it says while
a volume comes, when Kavita can't be reached and when another device has read on. The rules of what's written to Kavita are
tests/test_kavita_reader.py's.

Run with: python3 tests/run.py reader_qml
"""
import json
import os
import signal
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from bar_fakes import install_secret_tool
from fake_kavita import KEY, FakeKavita
from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar.library
import qs.modules.ii.reader
import qs.modules.ii.sidebarLeft.read
import qs.services
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    readonly property string url: ForkConfig.options.library.kavitaUrl
    TestCase { id: test; when: false }
    Window {
        id: sidebar
        visible: true
        width: 700
        height: 1000
        Item { // As the sidebar's root has the mouse's side buttons
            id: panel
            anchors.fill: parent
            readonly property PageTrail pageTrail: PageTrail {}
            PageButtons { trail: panel.pageTrail }
            ReadTab {
                id: tab
                anchors.fill: parent
            }
        }
    }
    Window {
        id: big
        visible: true
        width: 1600
        height: 1000
        Loader {
            id: content
            anchors.fill: parent
            active: Reader.open && Reader.windowed
            sourceComponent: ReaderWindowContent {}
        }
    }
    function find(item, name) {
        if (!item || !item.visible)
            return null;
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function named(item, name) { // As a screen reader finds it
        return !item.visible ? null : item.Accessible.name === name ? item : item.children.map(child => harness.named(child, name)).find(found => found) ?? null;
    }
    function here(name) {
        return harness.find(Reader.windowed ? content : tab, name);
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function tell(what) { // The stand-in Kavita
        const request = new XMLHttpRequest();
        request.open("GET", harness.url + "/test/" + what);
        request.send();
    }
    function volume(chapter) {
        return {title: "Night Train", seriesId: 7, url: harness.url + "/library/1/series/7/manga/" + chapter};
    }
    function wheel(times, angle, pixels) {
        for (let i = 0; i < times; i++)
            harness.here("readerPages").wheel(angle, pixels);
    }
    // Each step: what must be so first, then what it does
    readonly property var steps: [
        [() => Config.ready && ForkConfig.ready !== false, () => {
            harness.say("before", [GlobalStates.sidebarLeftOpen, Reader.open]);
            MediaMenus.book(harness.volume(1), true, go => go(), true)[0].action(); // A cover's menu in the card
            harness.say("asked", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab, Reader.volume.status]);
        }],
        [() => harness.here("readerComing") !== null, () => harness.say("coming", [harness.here("readerHeading")?.label, harness.here("readerSlow")?.text])],
        [() => harness.here("readerPages")?.drawn && Reader.ready, () => {
            const pages = harness.here("readerPages");
            harness.say("opened", [Reader.page, pages.shown, harness.here("pageNumber").text, harness.here("readerHeading").note]);
            const slider = harness.here("pageSlider");
            harness.say("slider", [slider.value, Math.round(slider.visualPosition * 11)]);
            slider.increase(); // As a screen reader sets it
            harness.say("set by a screen reader", [slider.value, Reader.page]);
            Reader.goTo(4);
            const page = harness.here("readerPage4");
            harness.say("whole", page.width > 0 && page.height > 0 && page.width <= pages.width && page.height <= pages.height);
            const turned = {};
            const turns = {left: () => test.keyClick(Qt.Key_Left), space: () => test.keyClick(Qt.Key_Space), right: () => test.keyClick(Qt.Key_Right),
                up: () => test.keyClick(Qt.Key_Up), "left side": () => test.mouseClick(pages, 60, 400), "right side": () => test.mouseClick(pages, pages.width - 60, 400),
                forward: () => test.mouseClick(harness.here("readerHeading"), 60, 10, Qt.ForwardButton), back: () => test.mouseClick(harness.here("readerHeading"), 60, 10, Qt.BackButton),
                "Next page": () => harness.named(pages, "Next page").Accessible.pressAction(), "Previous page": () => harness.named(pages, "Previous page").Accessible.pressAction(),
                "a notch down": () => harness.wheel(1, Qt.point(0, -120), Qt.point(0, 0)), "a notch up": () => harness.wheel(1, Qt.point(0, 120), Qt.point(0, 0)),
                "a fine wheel's notch down": () => harness.wheel(8, Qt.point(0, -15), Qt.point(0, 0)),
                end: () => test.keyClick(Qt.Key_End), home: () => test.keyClick(Qt.Key_Home)};
            for (const [name, act] of Object.entries(turns)) {
                const from = Reader.page;
                act();
                turned[name] = Reader.page - from;
            }
            harness.say("turned", turned);
            Reader.goTo(4);
            harness.wheel(30, Qt.point(0, -90), Qt.point(0, -8));
            harness.say("swiped down", Reader.page);
        }],
        [() => harness.waited > 3, () => {
            harness.wheel(30, Qt.point(90, 5), Qt.point(8, 1));
            harness.say("swiped right", Reader.page);
        }],
        // Left by its arrow, then the mouse's forward button, which turned its pages while it was open
        [() => harness.waited > 3 && harness.here("readerPages").drawn, () => harness.find(harness.here("readerHeading").parent, "backButton").clicked()],
        [() => harness.waited > 6, () => {
            harness.say("left by its arrow", [Reader.open, harness.here("readerPages") !== null]);
            test.mouseClick(tab, tab.width / 2, tab.height / 2, Qt.ForwardButton);
        }],
        [() => Reader.ready && harness.here("readerPages")?.drawn, () => {
            harness.say("forward opens it again", [Reader.chapter.id, Reader.page]);
            Reader.goTo(11);
            Reader.next(false);
        }],
        [() => harness.here("readerEnd") !== null, () => harness.here("readerClose").clicked()], // The end's own way out
        [() => harness.waited > 6, () => {
            const closed = Reader.open;
            test.mouseClick(tab, tab.width / 2, tab.height / 2, Qt.ForwardButton);
            harness.say("closed at its end", [closed, Reader.open]);
        }],
        [() => Reader.ready && harness.here("readerPages")?.drawn, () => Reader.goTo(4)],
        // The sidebar closed on a page just turned
        [() => harness.waited > 3 && harness.here("readerPages").drawn, () => {
            Reader.goTo(7);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => !GlobalStates.sidebarLeftSlide.shown, () => harness.say("sidebar closed", [Reader.open, Reader.page, harness.find(tab, "readerPages") === null])],
        [() => harness.waited > 4, () => { // Its last write is through
            LeftSidebar.open("read");
            harness.say("again at once", [harness.here("readerPages") !== null, Reader.ready, Reader.page]);
            Reader.next(false); // Before Kavita has answered
        }],
        [() => Reader.volume.refreshing === false && harness.here("readerPages").drawn, () => {
            harness.say("turned before its answer", [Reader.page, Reader.elsewhere]);
            test.keyClick(Qt.Key_F);
            harness.say("in a window", [Reader.windowed, GlobalStates.sidebarLeftOpen, tab.reading]);
        }],
        [() => !GlobalStates.sidebarLeftSlide.shown && harness.here("readerPages")?.drawn, () => {
            big.requestActivate(); // As Hyprland does as it opens
        }],
        [() => big.active, () => {
            const pages = harness.here("readerPages");
            harness.say("two pages", [pages.shown, harness.here("pageNumber")?.text ?? "", tab.reading,
                harness.here("readerPage7").x > harness.here("readerPage8").x]);
            const controls = harness.named(pages, "Show or hide the controls"), held = [];
            for (let i = 0; i < 2; i++) {
                controls.Accessible.pressAction();
                held.push(harness.find(content, "readerBar").held);
            }
            harness.say("its middle", held);
            pages.forceActiveFocus();
            test.keyClick(Qt.Key_W);
            harness.say("fitted to the width", [pages.wide, pages.scrolls]);
            test.keyClick(Qt.Key_Space);
            harness.say("down the page first", [Reader.page, harness.here("readerFlick").scrollTargetY > 0]);
            test.keyClick(Qt.Key_W);
            Reader.next(pages.two);
            harness.say("a spread in one picture", pages.shown);
        }],
        // The end
        [() => harness.waited > 2, () => {
            test.keyClick(Qt.Key_End);
            test.keyClick(Qt.Key_Right);
            harness.say("end", [Reader.ended, harness.here("readerEnd") !== null, harness.here("nextVolume") !== null]);
            test.keyClick(Qt.Key_Right);
            harness.say("no further by itself", [Reader.ended, Reader.chapter.id]);
        }],
        [() => harness.waited > 4, () => test.keyClick(Qt.Key_Return)],
        [() => Reader.ready && Reader.chapter.id === 2 && harness.here("readerPages").drawn, () => {
            harness.say("the next one", [Reader.page, Reader.ended, Reader.windowed]);
            harness.tell("elsewhere?page=5");
        }],
        // Another device in it, then no Kavita
        [() => harness.waited > 2, () => Reader.goTo(1)],
        [() => harness.here("readerElsewhere") !== null, () => {
            harness.say("elsewhere", [Reader.elsewhere, Reader.page]);
            harness.here("readerFollow").clicked();
            harness.say("followed", [Reader.page, harness.here("readerElsewhere") === null]);
            harness.tell("down?on=1");
        }],
        [() => harness.waited > 2, () => Reader.goTo(6)],
        [() => Reader.offline, () => {
            harness.say("offline", [Reader.page, Reader.ready]);
            harness.tell("down?on=");
        }],
        [() => !Reader.offline, () => harness.tell("kill")],
        // The helper gone in the middle of it
        [() => harness.waited > 5 && Reader.volume.refreshing === false, () => Reader.goTo(7)],
        [() => harness.waited > 6, () => harness.tell("elsewhere?page=9")],
        // Another device's page, asked about, and it has read on since the reader was put away
        [() => harness.waited > 2, () => Reader.goTo(8)],
        [() => Reader.elsewhere === 9, () => {
            Reader.rest();
            harness.tell("elsewhere?page=4");
        }],
        [() => harness.waited > 4, () => Reader.wake()],
        [() => Reader.volume.refreshing === false, () => harness.say("read on since", [Reader.page, Reader.elsewhere])],
        // A page whose picture can't be drawn
        [() => true, () => Reader.goTo(10)],
        [() => harness.here("badPage") !== null, () => {
            harness.say("not a picture", harness.here("readerPages").drawn);
            Reader.goTo(6);
        }],
        [() => harness.waited > 4, () => {
            Reader.close();
            harness.say("closed", [content.item === null, Reader.open]);
            Reader.read(harness.volume(9), go => go());
        }],
        [() => harness.here("readerError") !== null, () => {
            harness.say("not there", [harness.here("readerRetry") !== null, harness.here("readerWeb") !== null]);
            Reader.read({title: "Night Train", kind: "manga", seriesId: 7, url: harness.url + "/library/1/series/7"}, go => go()); // As the launcher finds it
        }],
        [() => Reader.ready && harness.here("readerPages").drawn, () => {
            harness.say("the series goes on", [Reader.chapter.id, Reader.page]);
            harness.say("load ok", true);
            Reader.goTo(9); // And the shell goes in the middle of it
        }],
        [() => true, () => Qt.quit()]
    ]
    property int step: 0
    property int waited: 0
    StepTimer {
        interval: 60
        running: true
        onFired: {
            if (!harness.steps[harness.step][0]()) {
                if (++harness.waited > 200) {
                    console.log("TEST stuck: " + harness.step);
                    Qt.quit();
                }
                return;
            }
            harness.waited = 0;
            harness.steps[harness.step++][1]();
        }
    }
}
'''


class SteeredKavita(FakeKavita):
    """One the harness changes as it goes."""

    def answer(self, method, path, headers, body):
        url = urllib.parse.urlsplit(path)
        if not url.path.startswith('/test/'):
            return super().answer(method, path, headers, body)
        asked = dict(urllib.parse.parse_qsl(url.query))
        if url.path == '/test/down':
            self.down = bool(asked.get('on'))
        elif url.path == '/test/kill':
            for process in Path('/proc').glob('[0-9]*'):
                try:
                    if {b'read', self.url.encode()} <= set((process / 'cmdline').read_bytes().split(b'\0')):
                        os.kill(int(process.name), signal.SIGKILL)
                except (OSError, ValueError):
                    pass
        else:
            super().elsewhere(2, int(asked['page']))
        return 200, {}


class ReaderTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        kavita = SteeredKavita(pages=12, wide=(9,), size=(700, 1000))
        self.addCleanup(kavita.close)
        kavita.elsewhere(1, 4)
        kavita.slow = 0.6
        kavita.odd = {10: (b'not a picture', 'image/png')}
        (self.home / 'config/illogical-impulse/fork.json').write_text(json.dumps({'library': {'read': True, 'kavitaUrl': kavita.url}}))
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        (self.home / 'secrets/kavita').write_text(KEY)
        script = self.config / 'scripts/homeserver/kavita_reader.py'
        text = script.read_text()
        assert 'RETRY = 5 ' in text
        script.write_text(text.replace('RETRY = 5 ', 'RETRY = 0.2 '))
        with mock.patch.dict(os.environ, {'PATH': f'{self.home}/bin:{os.environ["PATH"]}'}):
            values = self.run_harness()
        self.assertNotIn('stuck', values, self.last_output)
        self.values = {key: json.loads(value) for key, value in values.items()}
        end = time.monotonic() + 10
        while kavita.at(2) != 9 and time.monotonic() < end:  # The helper ends its work without the shell
            time.sleep(0.02)
        self.writes = kavita.writes

    def test_a_covers_menu_opens_the_volume_in_the_sidebar(self):
        self.assertEqual(self.values['before'], [False, False])
        self.assertEqual(self.values['asked'], [True, 'read', 'loading'])
        self.assertEqual(self.values['coming'], ['Night Train', 'Kavita is unpacking the volume'], 'its name is there before its answer')

    def test_it_opens_where_kavita_has_it(self):
        self.assertEqual(self.values['opened'], [4, [4], '5 of 12', 'Volume 1'])
        self.assertEqual(self.values['slider'], [5, 4], 'the fifth page of twelve, from the left in a manga too')
        self.assertEqual(self.values['set by a screen reader'], [6, 5])
        self.assertTrue(self.values['whole'], 'the page fits in the tab')

    def test_what_turns_a_page(self):
        self.assertEqual(self.values['turned'], {'left': -1, 'space': 1, 'right': 1, 'up': -1, 'left side': -1, 'right side': 1,
                                                 'forward': 1, 'back': -1, 'Next page': 1, 'Previous page': -1, 'a notch down': 1, 'a notch up': -1, "a fine wheel's notch down": 1, 'end': 6, 'home': -11})

    def test_the_mouses_forward_button_opens_again_the_volume_its_arrow_left(self):
        self.assertEqual(self.values['left by its arrow'], [False, False])
        self.assertEqual(self.values['forward opens it again'], [1, self.values['swiped right']])
        self.assertEqual(self.values['closed at its end'], [False, True])

    def test_a_swipe_turns_one_page_however_far_it_goes(self):
        self.assertEqual(self.values['swiped down'], 5)
        self.assertEqual(self.values['swiped right'], 4, 'the page goes with the fingers: the one before comes')

    def test_the_sidebar_closed_in_the_middle_of_a_page_keeps_it(self):
        self.assertEqual(self.values['sidebar closed'], [True, 7, True], 'still open on its page, its pictures let go')
        self.assertIn((1, 7), self.writes)
        self.assertEqual(self.values['again at once'], [True, True, 7])
        self.assertEqual(self.values['turned before its answer'], [8, -1], 'a page turned meanwhile stays turned')

    def test_its_window_shows_two_pages(self):
        self.assertEqual(self.values['in a window'], [True, False, True], 'the sidebar keeps it until it has slid away')
        self.assertEqual(self.values['two pages'][0], [7, 8])
        self.assertEqual(self.values['its middle'], [True, False], "a screen reader's press shows the bar and hides it")
        self.assertEqual(self.values['two pages'][2:], [False, True], 'the first of the two on the right')
        self.assertEqual(self.values['a spread in one picture'], [9])
        self.assertEqual(self.values['fitted to the width'], [True, True])
        self.assertEqual(self.values['down the page first'], [8, True])

    def test_past_the_last_page_it_is_read(self):
        self.assertEqual(self.values['end'], [True, True, True])
        self.assertEqual(self.values['no further by itself'], [True, 1])
        self.assertIn((1, 12), self.writes)
        self.assertEqual(self.values['the next one'], [0, False, True])

    def test_another_devices_page_is_asked_about_before_anything_is_written(self):
        self.assertEqual(self.values['elsewhere'], [5, 1])
        self.assertEqual(self.values['followed'], [5, True])
        self.assertNotIn((2, 1), self.writes)

    def test_a_page_turned_with_no_kavita_is_sent_once_it_is_back(self):
        self.assertEqual(self.values['offline'], [6, True])
        self.assertIn((2, 6), self.writes)

    def test_a_helper_that_dies_loses_no_later_page(self):
        self.assertIn((2, 7), self.writes)

    def test_what_another_device_did_is_asked_anew_as_the_reader_comes_back(self):
        self.assertEqual(self.values['read on since'], [4, -1], 'it has read on: its page, and nothing left to ask')

    def test_a_page_that_cannot_be_drawn_says_so(self):
        self.assertTrue(self.values['not a picture'])

    def test_a_volume_kavita_does_not_give(self):
        self.assertEqual(self.values['closed'], [True, False])
        self.assertEqual(self.values['not there'], [True, True])

    def test_the_launchers_series_goes_on_where_it_was(self):
        self.assertEqual(self.values['the series goes on'], [2, 6])

    def test_a_shell_that_stops_as_a_page_is_turned_loses_nothing(self):
        self.assertEqual(self.writes[-1], (2, 9))


if __name__ == '__main__':
    unittest.main()
