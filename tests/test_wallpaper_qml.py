#!/usr/bin/env python3
"""The desktop's picture changing (Wallpaper), in isolated, offscreen Quickshell (tests/shell_harness.py): the last one
stays whole until the next has faded in over it, the next is at its size and place before any of it shows, only one
is held afterwards, and one that doesn't load changes nothing. How it looks is motion: check it in the running shell.
Run with: python3 tests/run.py wallpaper
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.ii.background
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({ looks: {} })
    readonly property string home: Quickshell.env("HOME") + "/"
    function name(picture) {
        return picture.path.replace(harness.home, "");
    }
    // Which picture is the one shown, how much each shows, and where the next one is
    function look() {
        return { shown: harness.name(wallpaper.picture), whole: wallpaper.picture.opacity, next: harness.name(wallpaper.next), share: wallpaper.next.opacity,
            held: wallpaper.next.status !== Image.Null,
            offset: wallpaper.offsetX, place: [wallpaper.next.x, wallpaper.next.y, wallpaper.next.width, wallpaper.next.height].map(value => Math.round(value * 10) / 10) };
    }
    FloatingWindow {
        implicitWidth: 320
        implicitHeight: 180
        Wallpaper {
            id: wallpaper
            width: 320
            height: 180
            path: ""
            screenSize: Qt.size(320, 180)
            video: false
            workspaceFraction: 1
            sidebarFraction: 0
        }
    }
    property string phase: ""
    StepTimer {
        interval: 10
        running: harness.phase.length > 0
        onFired: harness.seen.looks[harness.phase].push(harness.look())
    }
    function change(phase, file, video) {
        harness.phase = phase;
        harness.seen.looks[phase] = [harness.look()];
        wallpaper.video = video === true;
        wallpaper.path = file ? harness.home + file : "";
    }
    property int at: 0
    readonly property var steps: [
        () => harness.change("first", "wide.ppm"),
        () => harness.change("square", "square.ppm"),
        () => harness.change("missing", "missing.ppm"),
        () => {
            harness.change("quick", "wide.ppm");
            during.start();
        },
        () => harness.change("video", "square.ppm", true),
        () => {
            harness.phase = "slide";
            harness.seen.looks.slide = [harness.look()];
            wallpaper.workspaceFraction = 0;
        },
        () => {
            harness.phase = "";
            harness.seen.end = harness.look();
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer { // Another picked while the next one fades in
        id: during
        interval: 5
        running: false
        onFired: {
            if (wallpaper.next.opacity === 0)
                return;
            during.running = false;
            wallpaper.path = harness.home + "tall.ppm";
        }
    }
    StepTimer {
        interval: 1000
        running: Config.ready
        onFired: harness.steps[harness.at++]()
    }
}
'''


def picture(path, width, height):
    path.write_bytes(b'P6 %d %d 255\n' % (width, height) + bytes([90, 60, 120]) * (width * height))


class WallpaperTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        for name, size in {'wide': (640, 360), 'square': (400, 400), 'tall': (300, 600)}.items():
            picture(self.home / f'{name}.ppm', *size)
        self.seen = json.loads(self.run_harness()['seen'])
        self.looks = self.seen['looks']

    def test_the_last_stays_whole_until_the_next_has_faded_in_over_it(self):
        for phase, last in {'square': 'wide.ppm', 'quick': 'square.ppm'}.items():
            looks = [look for look in self.looks[phase] if look['shown'] == last]
            self.assertTrue(any(0 < look['share'] < 1 for look in looks), looks)
            self.assertEqual({look['whole'] for look in self.looks[phase]}, {1}, self.looks[phase])

    # Covering 320 by 180 times the parallax's zoom, 1.07, at the last workspace's end of it.
    def test_the_next_is_in_its_place_before_any_of_it_shows(self):
        places = [look['place'] for look in self.looks['square'] if look['share'] > 0]
        self.assertEqual({tuple(place) for place in places}, {(-22.4, -81.2, 342.4, 342.4)})

    def test_only_one_is_held_once_it_has_changed(self):
        for phase, now in {'first': 'wide.ppm', 'square': 'square.ppm', 'quick': 'tall.ppm'}.items():
            last = self.looks[phase][-1]
            self.assertEqual([last['shown'], last['whole'], last['next'], last['held']], [now, 1, '', False], phase)

    def test_one_that_does_not_load_leaves_the_last(self):
        self.assertEqual({(look['shown'], look['whole'], look['share']) for look in self.looks['missing']}, {('square.ppm', 1, 0)})

    def test_a_video_uncovered_shows_no_picture(self):
        self.assertEqual([self.seen['end'][key] for key in ('shown', 'whole', 'share', 'held')], ['square.ppm', 0, 0, False])

    # The desktop's clock and weather follow the picture, drawn or not.
    def test_the_widgets_glide_with_the_workspace_over_a_video_too(self):
        offsets = [look['offset'] for look in self.looks['slide']]
        self.assertLess(offsets[0], 0)
        self.assertAlmostEqual(offsets[-1], -offsets[0], places=3)
        self.assertTrue(any(offsets[0] < offset < offsets[-1] for offset in offsets), offsets)


if __name__ == '__main__':
    unittest.main()
