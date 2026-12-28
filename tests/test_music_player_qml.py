#!/usr/bin/env python3
"""The music pill's card holds the shell's one player, CoverPlayer, in isolated, offscreen
Quickshell against a fake MPRIS player on a bus of its own (tests/fake_mpris.py): it shows the track, fetches the
cover of a player already playing as the popup opens, is wide (the cover beside the rest,
as in the Music tab), has a chip per player while there are several, its buttons are the shared icon button (PopupButton) in the cover's
colours, and loads without QML errors. Skipped without dbus-daemon or python-dbus.
The offscreen renderer draws none of its art, blur or masks (they need a GPU), so how it looks is for the running
shell.
Run with: python3 tests/run.py music_player
"""
import http.server
import json
import os
import shutil
import struct
import subprocess
import sys
import threading
import time
import unittest
import zlib
from pathlib import Path
from unittest import mock

from bar_fakes import private_bus
from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    FloatingWindow {
        implicitWidth: 800
        implicitHeight: 800
        MusicPopup { id: popup }
    }
    function find(item) {
        for (const child of item.children) {
            if (child.coverSize !== undefined)
                return child;
            const inner = harnessRoot.find(child);
            if (inner)
                return inner;
        }
        return null;
    }
    function named(item, name) {
        const result = item.objectName === name ? [item] : [];
        for (const child of item.children)
            result.push(...harnessRoot.named(child, name));
        return result;
    }
    function metadata(item) {
        const result = typeof item.text === "string" && item.text.length > 35
            ? [[item.text, item.elide === Text.ElideRight]] : [];
        for (const child of item.children)
            result.push(...harnessRoot.metadata(child));
        return result;
    }
    id: harnessRoot
    Timer {
        interval: 3000
        running: Config.ready
        onTriggered: {
            const player = harnessRoot.find(popup.contentItem);
            console.log("TEST has track: " + (player?.hasTrack ?? false));
            console.log("TEST player: " + (player ? "loaded" : "none"));
            console.log("TEST shape: " + (player ? (player.implicitWidth > player.implicitHeight ? "wide" : "tall") : "none"));
            console.log("TEST title: " + (player ? harnessRoot.named(player, "title")[0].text : ""));
            console.log("TEST art: " + (player ? player.art : ""));
            console.log("TEST cover shown: " + (player ? harnessRoot.named(player, "cover").some(cover => cover.status === Image.Ready && String(cover.source) === player.art) : false));
            console.log("TEST chips: " + (player ? harnessRoot.named(player, "playerChip").filter(chip => chip.visible).length : 0));
            console.log("TEST long metadata: " + JSON.stringify(player ? harnessRoot.metadata(player) : []));
            if (!player?.hasTrack) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            next.title = harnessRoot.named(player, "title")[0];
            next.x = next.title.x;
            covers.player = player;
            covers.from = player.art;
            covers.startColour = player.coverColor;
            player.player.next();
            next.start();
            covers.start();
        }
    }
    StepTimer { // Until the next track's cover shows: a cover is drawn whole all along, and the card keeps the last cover's colour till the next is there
        id: covers
        property Item player
        property string from
        property bool blank: false
        property color startColour
        property bool colourMoved: false
        property int waited: 0
        interval: 5
        onFired: {
            const shown = harnessRoot.named(covers.player, "cover").filter(cover => cover.status === Image.Ready && cover.opacity === 1);
            covers.blank = covers.blank || shown.length === 0;
            const nextArrived = covers.player.art !== covers.from && covers.player.art.length > 0;
            covers.colourMoved = covers.colourMoved || !nextArrived && !Qt.colorEqual(covers.player.coverColor, covers.startColour);
            const arrived = covers.player.art !== covers.from && covers.player.art.length > 0
                && shown.some(cover => String(cover.source) === covers.player.art);
            if (!arrived && covers.waited++ < 600)
                return;
            covers.stop();
            const scrim = harnessRoot.named(covers.player, "scrim")[0];
            // Drawn over both covers: a higher z, or the same z and later among its siblings
            const kids = Array.from(scrim.parent.children);
            const scrimOver = harnessRoot.named(covers.player, "cover").every(cover => cover.parent === scrim.parent
                && (cover.z < scrim.z || cover.z === scrim.z && kids.indexOf(cover) < kids.indexOf(scrim)));
            console.log("TEST covers: " + JSON.stringify({ arrived: arrived, blank: covers.blank, colourMoved: covers.colourMoved, scrimOver: scrimOver }));
        }
    }
    StepTimer { // Until the next track's title shows: the last stays put and whole until then, and the next comes where it was
        id: next
        property Item title
        property real x
        property real leastOpacity: 1
        property int waited: 0
        interval: 5
        onFired: {
            if (next.title.text === "Midnight City" && next.waited++ < 600) {
                next.leastOpacity = Math.min(next.leastOpacity, next.title.opacity);
                return;
            }
            if (covers.running && next.waited++ < 600)
                return; // The title has come; the cover may not have yet
            next.stop();
            console.log("TEST next: " + JSON.stringify({ title: next.title.text, lastOpacity: next.leastOpacity,
                moved: next.title.x - next.x }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


# The player's time, sampled every 10 ms: while it plays, in the second after the next track starts, then once paused.
CLOCK_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 800
        CoverPlayer { id: card; player: MprisController.activePlayer }
    }
    function named(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.named(child, name);
            if (found !== null)
                return found;
        }
        return null;
    }
    property var changes: []
    property var playing: []
    property string last: ""
    property int samples: 0
    property real afterNext: 0
    property real fillAfterNext: 0
    property real nextAt: 0
    StepTimer {
        interval: 10
        running: Config.ready && card.hasTrack
        onFired: {
            const shown = harnessRoot.named(card, "time").text;
            if (harnessRoot.last !== "" && shown !== harnessRoot.last)
                harnessRoot.changes.push({ at: Date.now(), fraction: card.player.position % 1 });
            harnessRoot.last = shown;
            harnessRoot.samples++;
            if (harnessRoot.samples > 350 && harnessRoot.samples <= 450) {
                harnessRoot.afterNext = Math.max(harnessRoot.afterNext, MprisController.position - (Date.now() - harnessRoot.nextAt) / 1000);
                harnessRoot.fillAfterNext = Math.max(harnessRoot.fillAfterNext, harnessRoot.named(card, "slider").value);
            }
            if (harnessRoot.samples === 350) {
                harnessRoot.playing = harnessRoot.changes.slice();
                harnessRoot.nextAt = Date.now();
                card.player.next();
            } else if (harnessRoot.samples === 450) {
                harnessRoot.changes = [];
                card.player.pause();
            } else if (harnessRoot.samples === 700) {
                console.log("TEST playing: " + JSON.stringify(harnessRoot.playing));
                console.log("TEST after next: " + harnessRoot.afterNext);
                console.log("TEST fill after next: " + harnessRoot.fillAfterNext);
                console.log("TEST paused: " + JSON.stringify(harnessRoot.changes.filter(change => change.at > Date.now() - 2000)));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


def cover(path, rgb=(120, 80, 160)):
    row = b'\x00' + bytes(rgb) * 8
    data = zlib.compress(row * 8)
    chunk = lambda kind, body: struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 8, 8, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', data) + chunk(b'IEND', b''))


@unittest.skipUnless(shutil.which('dbus-daemon'), 'dbus-daemon is required')
class MusicPlayerHarness(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {}
    HAS_ART = True
    PLAYER = True  # False: nothing plays, as no player is on the bus

    def make_art(self, path):
        cover(path)

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required for the fake player')
        self.stub_bar_popups()
        # A bus of its own: the fake player must not show up in the other tests' shells.
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.kill)
        patch = mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address})
        patch.start()
        self.addCleanup(patch.stop)
        time.sleep(0.5)
        art = self.scratch / 'cover.png'
        self.make_art(art)
        (self.home / 'cache/quickshell/media/coverart').mkdir(parents=True, exist_ok=True)
        # The next track's cover is downloaded, slowly, as a player's or Navidrome's is: a blank or the default
        # colours would show meanwhile
        next_art = self.scratch / 'next-cover.png'
        cover(next_art, (40, 160, 120))

        class SlowCover(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                time.sleep(0.6)
                body = next_art.read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'image/png')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), SlowCover)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        next_url = f'http://127.0.0.1:{server.server_address[1]}/next-cover.png'
        if self.PLAYER:
            player = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_mpris.py'), str(art) if self.HAS_ART else '',
                                       'Playing', next_url if self.HAS_ART else ''])
            self.addCleanup(player.kill)
            time.sleep(1.5)
        self.values = self.run_harness()


class MusicPlayerTest(MusicPlayerHarness):
    def test_the_player_shows_the_track_and_fetches_the_cover_of_a_player_already_playing(self):
        values = self.values
        self.assertEqual((values['has track'], values['player']), ('true', 'loaded'), values)
        self.assertEqual(values['title'], 'Midnight City', values)
        self.assertTrue(values['art'].startswith('file://') and values['art'].endswith('/media/coverart/' + values['art'].rsplit('/', 1)[1]), values)
        self.assertEqual(values['chips'], '0', 'one player needs no chip')

    # A new track's title fades in where the last was, which stays until then (end-4's animateChange slid it out on
    # an ease-in first, the same way for Previous as for Next).
    def test_the_next_title_takes_the_last_ones_place_at_once(self):
        self.assertEqual(json.loads(self.values['next']), {'title': 'Wait', 'lastOpacity': 1, 'moved': 0})

    # The next track's cover fades in over the last, which stays whole until then, and the card keeps the last cover's
    # colours meanwhile: no blank between covers, no fall back to the default colours while one is on its way.
    def test_the_next_cover_comes_in_over_the_last(self):
        self.assertEqual(json.loads(self.values['covers']), {'arrived': True, 'blank': False, 'colourMoved': False, 'scrimOver': True})

    def test_under_a_top_bar_the_player_is_wide(self):
        self.assertEqual(self.values['shape'], 'wide')

@unittest.skipUnless(shutil.which('magick'), 'ImageMagick is required')
class MusicPlayerVideoFrameCoverTest(MusicPlayerHarness):
    # A song Navidrome fetched from YouTube Music: its cover is the video's 16:9 frame, the square cover between two
    # flat bars, which the card, cropping to its own shape, showed as a square block in the middle
    def make_art(self, path):
        subprocess.run(['magick', '-size', '880x495', 'xc:rgb(88,28,29)', '(', '-size', '495x495', 'gradient:white-black', ')',
                        '-gravity', 'center', '-composite', str(path)], check=True)

    def run_once(self):
        super().run_once()
        art = self.values['art'].removeprefix('file://')
        self.size = subprocess.run(['magick', 'identify', '-format', '%w %h', art], capture_output=True, text=True).stdout

    def test_a_video_frame_cover_is_its_square_cover(self):
        self.assertEqual(self.size, '495 495')


@unittest.skipUnless(shutil.which('magick'), 'ImageMagick is required')
class MusicPlayerWebpCoverTest(MusicPlayerHarness):
    # Navidrome's newest covers are lossy WebP with an alpha chunk (VP8X), kept in the cache with no extension
    def make_art(self, path):
        subprocess.run(['magick', '-size', '64x64', 'gradient:red-blue', '-alpha', 'set', '-channel', 'A', '-fx', 'i == 0 && j == 0 ? 0.5 : 1',
                        '+channel', '-define', 'webp:lossless=false', f'webp:{path}'], check=True)

    def test_a_webp_cover_shows(self):
        self.assertEqual(self.values['cover shown'], 'true', self.values)


class MusicPlayerWithoutArtTest(MusicPlayerHarness):
    HAS_ART = False

    def test_the_player_shows_the_track_without_a_cover_and_elides_long_metadata(self):
        values = self.values
        self.assertEqual((values['has track'], values['player']), ('true', 'loaded'), values)
        self.assertEqual(values['art'], '', values)
        for prefix in ('The Night Train Across the Milky Way', 'Aleksandra Wiśniewska-Kowalczyk'):
            with self.subTest(prefix):
                self.assertTrue(any(text.startswith(prefix) and elides
                                    for text, elides in json.loads(values['long metadata'])), values)


# The time showed where the player was every 3 s (end-4's resource monitor's interval), and each view asked on a
# timer of its own, off the second.
class MusicPlayerClockTest(MusicPlayerHarness):
    SHELL = CLOCK_HARNESS

    def test_while_playing_the_time_turns_each_second_on_the_second(self):
        changes = json.loads(self.values['playing'])
        self.assertGreaterEqual(len(changes), 2, changes)
        gaps = [b['at'] - a['at'] for a, b in zip(changes, changes[1:])]
        self.assertTrue(all(850 <= gap <= 1150 for gap in gaps), gaps)
        self.assertTrue(all(change['fraction'] < 0.1 for change in changes), changes)

    # A new track showed the last one's place, ahead on the new length, until the player said where it was: never
    # ahead of the time since it started.
    def test_the_next_track_starts_at_its_start_at_once(self):
        self.assertLess(float(self.values['after next']), 0.3, self.values)

    # Until mpv sent a new track's length, Quickshell's length was the position, and the fill ran ahead of it.
    def test_the_next_track_fills_from_its_start_before_its_length_comes(self):
        self.assertLess(float(self.values['fill after next']), 0.01, self.values)

    def test_paused_it_holds_still(self):
        self.assertEqual(json.loads(self.values['paused']), [])


# With Reduce motion the wave holds still, and the time turns only on the clock's own read just after each second.
class MusicPlayerClockReducedMotionTest(MusicPlayerClockTest):
    CONFIG = {'appearance': {'reducedMotion': True}}


NO_STORE_HARNESS = '''//@ pragma UseQApplication
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property int asks: 0
    QtObject {
        id: player
        property string trackArtUrl: "%s"
    }
    CoverArt {
        id: art
        player: player
    }
    StepTimer { // Until each ask ends: the first answer is marked no-store, the next is the cover
        interval: 50
        running: true
        onFired: {
            if (art.fetching)
                return;
            console.log("TEST art " + harnessRoot.asks + ": " + art.art);
            if (++harnessRoot.asks === 2) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            art.fetch(); // A later ask: the card opening again on the same track
        }
    }
}
'''


class NoStoreCoverTest(ShellHarnessTest):
    # Navidrome answers with its placeholder, marked no-store, when it briefly can't read a cover: kept, it stayed for
    # good. It isn't kept, and the next ask fetches the real cover.
    def run_once(self):
        placeholder, real = self.scratch / 'placeholder.png', self.scratch / 'real.png'
        cover(placeholder, (30, 60, 200))
        cover(real, (200, 60, 30))
        answers = [(placeholder, {'Cache-Control': 'no-store'}), (real, {})]
        self.asked = []

        class Covers(http.server.BaseHTTPRequestHandler):
            def do_GET(handler):
                path, headers = answers[min(len(self.asked), 1)]
                self.asked.append(handler.path)
                body = path.read_bytes()
                handler.send_response(200)
                handler.send_header('Content-Type', 'image/png')
                handler.send_header('Content-Length', str(len(body)))
                for name, value in headers.items():
                    handler.send_header(name, value)
                handler.end_headers()
                handler.wfile.write(body)

            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Covers)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        (self.config / 'shell.qml').write_text(NO_STORE_HARNESS % f'http://127.0.0.1:{server.server_address[1]}/cover')
        self.values = self.run_harness()
        self.kept = [path.read_bytes() for path in (self.home / 'cache/quickshell/media/coverart').iterdir()]
        self.real = real.read_bytes()

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def test_a_no_store_cover_is_not_kept_and_the_next_ask_gets_the_real_one(self):
        self.assertEqual(len(self.asked), 2, self.asked)
        self.assertEqual(self.values['art 0'], '', self.values)
        self.assertTrue(self.values['art 1'].startswith('file://'), self.values)
        self.assertEqual(self.kept, [self.real])


LIMITS_HARNESS = '''//@ pragma UseQApplication
import qs.modules.ii.bar.music
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    readonly property var urls: (%s)
    Instantiator {
        id: covers
        model: Object.keys(harnessRoot.urls)
        CoverArt {
            required property string modelData
            player: ({ trackArtUrl: harnessRoot.urls[modelData] })
        }
    }
    Timer {
        interval: 6000
        running: true
        onTriggered: {
            for (let n = 0; n < covers.count; n++) {
                const cover = covers.objectAt(n);
                console.log("TEST " + cover.modelData + ": " + (cover.fetching ? "still fetching" : cover.art === "" ? "none" : "cover"));
            }
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class CoverLimitsTest(ShellHarnessTest):
    # What a player gives as its cover is anything: a server that never ends its answer, a pipe, a device
    LIMITS = {'readonly property int mostSeconds: 20': 'readonly property int mostSeconds: 3',
              'readonly property int mostBytes: 20 * 1024 * 1024': 'readonly property int mostBytes: 1024 * 1024'}
    UNTOLD = Path('/proc/kallsyms')  # A regular file of several MB whose size is said to be 0

    def run_once(self):
        small, big, pipe = self.scratch / 'small.png', self.scratch / 'big.png', self.scratch / 'pipe'
        cover(small, (30, 60, 200))
        big.write_bytes(small.read_bytes())
        os.truncate(big, 30 * 1024 ** 2)
        os.mkfifo(pipe)

        class Covers(http.server.BaseHTTPRequestHandler):
            def do_GET(handler):
                handler.send_response(200)
                if handler.path == '/told':
                    handler.send_header('Content-Length', str(big.stat().st_size))
                handler.end_headers()
                try:
                    if handler.path == '/slow':
                        time.sleep(20)
                    handler.wfile.write((small if handler.path == '/small' else big).read_bytes())
                except OSError:  # curl has left
                    pass

            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Covers)
        server.daemon_threads = True
        server.block_on_close = False
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        web = f'http://127.0.0.1:{server.server_address[1]}'
        urls = {'web': f'{web}/small', 'web too big': f'{web}/big', 'web says too big': f'{web}/told', 'web too slow': f'{web}/slow',
                'file': f'file://{small}', 'file too big': f'file://{big}', 'pipe': f'file://{pipe}', 'device': 'file:///dev/null',
                'file untold': f'file://{self.UNTOLD}'}
        art = self.config / 'modules/ii/bar/music/CoverArt.qml'
        text = art.read_text()
        for limit, sooner in self.LIMITS.items():
            text = text.replace(limit, sooner)
        art.write_text(text)
        (self.config / 'shell.qml').write_text(LIMITS_HARNESS % json.dumps(urls))
        self.values = self.run_harness()
        self.kept = list((self.home / 'cache/quickshell/media/coverart').iterdir())

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def test_a_cover_comes_from_the_web_or_a_file(self):
        self.assertEqual([self.values[name] for name in ('web', 'file')], ['cover', 'cover'])

    def test_one_too_big_or_too_slow_is_none(self):
        for name in ('web too big', 'web says too big', 'web too slow', 'file too big'):
            with self.subTest(name):
                self.assertEqual(self.values[name], 'none')

    def test_a_file_bigger_than_it_says_is_none(self):
        self.assertEqual(self.UNTOLD.stat().st_size, 0)
        self.assertEqual(self.values['file untold'], 'none')

    def test_a_file_that_is_not_a_regular_one_is_none(self):
        for name in ('pipe', 'device'):
            with self.subTest(name):
                self.assertEqual(self.values[name], 'none')

    def test_nothing_is_left_of_those(self):
        self.assertEqual(len(self.kept), 2, self.kept)


if __name__ == '__main__':
    unittest.main()
