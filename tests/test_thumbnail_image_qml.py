#!/usr/bin/env python3
"""ThumbnailImage, in isolated, offscreen Quickshell (tests/shell_harness.py), on an empty thumbnail cache: it loads
its cached thumbnail only once the file is there, so a first load logs no warning for a missing file. One that makes
its own thumbnail shows it once made; one that leaves the making to its user (the wallpaper selector's) shows nothing
until told the file came.

Run with: python3 tests/run.py thumbnail_image
"""
import json
import struct
import unittest
import zlib

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    property int ticks: 0

    Item {
        width: 200
        height: 100
        ThumbnailImage {
            id: made
            width: 100
            height: 100
            sourcePath: Directories.home.replace("file://", "") + "/picture.png"
        }
        ThumbnailImage {
            id: left
            x: 100
            width: 100
            height: 100
            generateThumbnail: false
            sourcePath: Directories.home.replace("file://", "") + "/other.png"
        }
    }

    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            if (made.status !== Image.Ready && ++harness.ticks < 80)
                return;
            running = false;
            console.log("TEST made: " + JSON.stringify({ready: made.status === Image.Ready}));
            console.log("TEST left: " + JSON.stringify({shown: left.status === Image.Ready}));
            harness.ticks = 0;
            comes.running = true;
        }
    }
    // The other's thumbnail comes, as from the selector's own making, and it is told
    Process {
        id: comes
        command: ["cp", made.thumbnailPath.replace("file://", ""), left.thumbnailPath.replace("file://", "")]
        onExited: {
            left.refresh();
            told.start();
        }
    }
    StepTimer {
        id: told
        interval: 100
        onFired: {
            if (left.status !== Image.Ready && ++harness.ticks < 80)
                return;
            running = false;
            console.log("TEST told: " + JSON.stringify({shown: left.status === Image.Ready}));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


def png(path, width, height):
    raw = b''.join(b'\x00' + bytes(width * 3) for _ in range(height))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


class ThumbnailImageTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        png(self.home / 'picture.png', 400, 200)
        png(self.home / 'other.png', 400, 200)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.output = self.last_output

    def test_a_first_load_logs_no_missing_file(self):
        self.assertNotIn('Cannot open', self.output)

    def test_one_that_makes_its_thumbnail_shows_it_once_made(self):
        self.assertEqual(self.values['made'], {'ready': True})

    def test_one_left_to_its_user_shows_nothing_until_the_file_comes(self):
        self.assertEqual(self.values['left'], {'shown': False})
        self.assertEqual(self.values['told'], {'shown': True})


if __name__ == '__main__':
    unittest.main()
