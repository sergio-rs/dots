#!/usr/bin/env python3
"""A song of their library that the shell's own player plays is reported to Navidrome (services/Music.qml, the
helper's scrobble), in isolated, offscreen Quickshell: playing now once, as it starts, and played once, when half
of it or 4 minutes was really heard, with when it started. A seek, a pause, the card opening or more listening
report nothing more; the same song started again is a new play; a DJ set, an outside MPRIS player and a shell with
the Music library off report nothing, and a report Navidrome can't take changes nothing seen. Navidrome is a
stand-in helper that logs what it's asked; mpv is tests/fake_mpv.py, which speaks mpv's IPC on the harness's
socket and makes time pass only when told, and notify-send a stand-in that logs. Nothing plays and nothing
reaches a server.
Run with: python3 tests/run.py music_report
"""
import json
import os
import time
import unittest
from pathlib import Path
from unittest import mock

from test_music_player_qml import MusicPlayerHarness

PROXY = 'http://127.0.0.1:9'
SOCKET_PATH_MAX = 107  # AF_UNIX's sun_path holds 108 bytes, its last a NUL

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Services.Mpris

ShellRoot {
    id: harness
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    readonly property var short: ({ id: "s1", title: "Short", artist: "Artist", duration: 200 }) // Counts at 100 s
    readonly property var long: ({ id: "s2", title: "Long", artist: "Artist", duration: 600 }) // Over 8 minutes: counts at 240 s
    readonly property var down: ({ id: "down", title: "Down", artist: "Artist", duration: 100 }) // Its reports answered as out of reach
    function on(id) {
        return Music.queue[Music.queueIndex]?.filename === Music.proxy + "/stream/" + id;
    }
    function seen() {
        return [Music.state, Music.error, Music.writeError, Music.playing, Music.queue.map(entry => entry.filename)];
    }
    // A mark in the helper's log: every report asked before it is logged before it, and its answer comes after theirs
    property string marked: ""
    function mark(name, then) {
        Music.ask("playlists", { mark: name }, () => {
            then?.();
            harness.marked = name;
        });
    }
    function done() {
        console.log("TEST load ok: true");
        Qt.quit();
    }

    Component.onCompleted: Music.load()
    property int step: 0
    readonly property var steps: [
        [() => Music.state === "ok" && Mpris.players.values.length > 0, () => {
            harness.say("outside player", Mpris.players.values.map(player => String(player.metadata["xesam:url"] ?? "")));
            harness.mark("outside");
        }],
        [() => harness.marked === "outside", () => Music.playSongs([harness.short, harness.long], 0, "Test")],
        [() => harness.on("s1") && Music.position === 0, () => harness.mark("started")],
        [() => harness.marked === "started", () => Music.command(["advance", 99])],
        [() => Music.position === 99, () => harness.mark("under")],
        [() => harness.marked === "under", () => { // The seek bar dragged past the half, a second at a time: not heard
            for (let second = 100; second <= 150; second++)
                Music.command(["seek", second, "absolute"]);
        }],
        [() => Music.position === 150, () => harness.mark("seeked")],
        [() => harness.marked === "seeked", () => Music.command(["advance", 2])],
        [() => Music.position === 152, () => harness.mark("counted")],
        [() => harness.marked === "counted", () => {
            Music.togglePause();
            Music.togglePause();
            Music.command(["seek", 10, "absolute"]);
            Music.command(["advance", 100]);
            Music.load(); // The card or the tab opening
        }],
        [() => Music.position === 110, () => harness.mark("after")],
        [() => harness.marked === "after", () => Music.jump({ time: -1, id: Music.queue[0].id })], // The same entry again
        [() => harness.on("s1") && Music.position === 0, () => harness.mark("again")],
        [() => harness.marked === "again", () => Music.command(["advance", 101])],
        [() => Music.position === 101, () => harness.mark("again counted")],
        [() => harness.marked === "again counted", () => Music.next()],
        [() => harness.on("s2") && Music.position === 0, () => Music.command(["advance", 239])],
        [() => Music.position === 239, () => harness.mark("long under")],
        [() => harness.marked === "long under", () => Music.command(["advance", 2])],
        [() => Music.position === 241, () => harness.mark("long counted")],
        // A set whose path reads as the library's song s2 would: what plays is told by its source, not its name
        [() => harness.marked === "long counted", () => Music.playSet({ name: "Set", path: "/nonexistent/stream/s2", recorded: 0, seconds: 7200, tracks: [] }, 0)],
        [() => Music.source?.kind === "set" && Music.queue[Music.queueIndex]?.filename === "/nonexistent/stream/s2", () => Music.command(["advance", 3600])],
        [() => Music.position === 3600, () => harness.mark("set")],
        [() => harness.marked === "set", () => Music.playSongs([harness.down], 0)],
        [() => harness.on("down") && Music.position === 0, () => {
            harness.say("before down", harness.seen());
            Music.command(["advance", 60]);
        }],
        [() => Music.position === 60, () => harness.mark("down", () => harness.say("after down", harness.seen()))],
        [() => harness.marked === "down", harness.done],
    ]
    StepTimer {
        interval: 50
        running: harness.step < harness.steps.length
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
}
'''

# With the Music library off: the same play past its threshold
OFF_STEPS = '''    readonly property var steps: [
        [() => Music.state === "ok", () => Music.playSongs([harness.short], 0)],
        [() => harness.on("s1") && Music.position === 0, () => Music.command(["advance", 150])],
        [() => Music.position === 150, () => harness.mark("off", () => harness.say("played", Music.position))],
        [() => harness.marked === "off", harness.done],
    ]
'''
start = HARNESS.index('    readonly property var steps: [')
OFF_HARNESS = HARNESS[:start] + OFF_STEPS + HARNESS[HARNESS.index('    StepTimer {\n        interval: 50'):]

# The helper's protocol (scripts/music/navidrome.py): every ask logged, each answered ok and empty, but the reports of
# song "down", answered as a Navidrome out of reach would be.
HELPER = '''#!/usr/bin/env python3
import json, sys
log = open(%(log)r, 'a')
print(json.dumps({'id': 0, 'state': 'ok', 'error': '', 'proxy': %(proxy)r}), flush=True)
for line in sys.stdin:
    ask = json.loads(line)
    log.write(json.dumps(ask) + '\\n'); log.flush()
    answer = {'id': ask['id'], 'state': 'ok', 'error': '', 'songs': [], 'albums': [], 'artists': [], 'playlists': []}
    if ask['command'] == 'scrobble' and ask['songId'] == 'down':
        answer.update(state='unreachable', error='Navidrome is out of reach')
    print(json.dumps(answer), flush=True)
'''
MPV = '#!/bin/sh\nexec python3 %s "$@"\n'
NOTIFY = '#!/usr/bin/env python3\nimport json, sys\nopen(%r, "a").write(json.dumps(sys.argv[1:]) + "\\n")\n'


class MusicReportHarness(MusicPlayerHarness):
    SHELL = HARNESS
    CONFIG = {'library': {'music': True, 'navidromeUrl': 'http://navidrome.invalid'}}

    # Its own runtime folder, not the run's: the player's socket is ii-music.sock in it, and two of these shells side by
    # side would each reach the other's mpv.
    def runtime_dir(self):
        own = self.home / 'runtime'
        own.mkdir(mode=0o700, exist_ok=True)
        return own

    def run_once(self):
        socket = self.runtime_dir() / 'ii-music.sock'
        assert len(str(socket).encode()) <= SOCKET_PATH_MAX, f'the player socket {socket} is longer than AF_UNIX takes'
        tools = self.home / 'bin'
        tools.mkdir()
        self.helper_log = tools / 'helper.log'
        self.notify_log = tools / 'notify.log'
        self.helper_log.touch()
        self.notify_log.touch()
        (tools / 'mpv').write_text(MPV % (Path(__file__).parent / 'fake_mpv.py'))
        (tools / 'notify-send').write_text(NOTIFY % str(self.notify_log))
        for tool in ('mpv', 'notify-send'):
            (tools / tool).chmod(0o755)
        (self.config / 'scripts/music/navidrome.py').write_text(HELPER % {'log': str(self.helper_log), 'proxy': PROXY})
        patch = mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': '',
                                             'FAKE_MPRIS_URL': f'{PROXY}/stream/s1'})
        patch.start()
        self.addCleanup(patch.stop)
        self.started = time.time() * 1000
        super().run_once()
        self.ended = time.time() * 1000
        self.values = {key: json.loads(value) for key, value in self.values.items() if key != 'load ok'}
        self.notified = [json.loads(line) for line in self.notify_log.read_text().splitlines()]
        # The reports asked between each mark and the one before it, as (song, submission, time)
        self.reports, since = {}, []
        for ask in (json.loads(line) for line in self.helper_log.read_text().splitlines()):
            if ask['command'] == 'scrobble':
                since.append((ask['songId'], ask['submission'], ask['time']))
            elif 'mark' in ask:
                self.reports[ask['mark']], since = since, []
        self.reports['after the last mark'] = since

    def assertReported(self, mark, expected):  # [(song, submission)]
        self.assertEqual([(song, submission) for song, submission, _ in self.reports[mark]], expected, self.reports)


class MusicReportPlaysTest(MusicReportHarness):
    def test_an_outside_player_playing_the_proxys_stream_reports_nothing(self):
        self.assertIn(f'{PROXY}/stream/s1', self.values['outside player'])
        self.assertReported('outside', [])

    def test_a_library_song_started_is_reported_playing_now_once(self):
        self.assertReported('started', [('s1', False)])
        _, _, started = self.reports['started'][0]
        self.assertTrue(self.started <= started <= self.ended, started)

    def test_a_play_is_submitted_once_when_half_of_it_was_really_heard_with_when_it_started(self):
        self.assertReported('under', [])
        self.assertReported('seeked', [])  # A seek past the half is not listening
        self.assertReported('counted', [('s1', True)])
        self.assertEqual(self.reports['counted'][0][2], self.reports['started'][0][2])
        self.assertReported('after', [])  # Pause and resume, a seek, more listening and the card opening

    def test_the_same_song_started_again_is_a_new_play(self):
        self.assertReported('again', [('s1', False)])
        self.assertReported('again counted', [('s1', True)])
        again = self.reports['again'][0][2]
        self.assertGreater(again, self.reports['started'][0][2])
        self.assertEqual(self.reports['again counted'][0][2], again)

    def test_a_song_over_8_minutes_counts_at_4_minutes(self):
        self.assertReported('long under', [('s2', False)])
        self.assertReported('long counted', [('s2', True)])

    def test_a_dj_set_reports_nothing_however_long_it_plays(self):
        self.assertReported('set', [])

    def test_a_report_navidrome_cannot_take_changes_nothing_seen(self):
        self.assertReported('down', [('down', False), ('down', True)])
        self.assertEqual(self.values['after down'], self.values['before down'])
        self.assertEqual(self.values['after down'][:4], ['ok', '', '', True])
        self.assertEqual(self.notified, [])
        self.assertReported('after the last mark', [])


class MusicReportOffTest(MusicReportHarness):
    SHELL = OFF_HARNESS
    CONFIG = {'library': {'music': False, 'navidromeUrl': 'http://navidrome.invalid'}}

    def test_with_the_music_library_off_a_play_reports_nothing(self):
        self.assertEqual(self.values['played'], 150)
        self.assertReported('off', [])
        self.assertReported('after the last mark', [])


if __name__ == '__main__':
    unittest.main()
