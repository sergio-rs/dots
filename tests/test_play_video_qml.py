#!/usr/bin/env python3
"""Play on a film, series or episode (Library.play), in isolated, offscreen Quickshell: what the Watching card's page
and the item menu ask a stand-in jellyfin_player.py for (tests/test_jellyfin_player.py checks the real one, and
tests/test_launcher_library_qml.py the launcher's rows), that each says it's starting and the page leaves once it plays, and what each answer that isn't "ok" does: the
web client where there's no player or it can't log in, a notification with the reason for the rest. xdg-open and
notify-send are stand-ins that log.

Run with: python3 tests/run.py play_video
"""
import json
import os
import unittest

from shell_harness import ShellHarnessTest

URL = 'https://jellyfin.example'
# How the player answers for each item; anything else plays
ANSWERS = {'none': ('not_installed', 'jellyfin-mpv-shim is not installed'), 'nologin': ('no_login', 'Quick Connect is off in Jellyfin'),
           'nokey': ('not_configured', 'no jellyfin token in the keyring'),
           'down': ('unreachable', 'no answer from jellyfin.example'), 'refused': ('rejected', 'the server refused the token (401)'),
           'stopped': ('failed', "the player didn't start"), 'overtaken': ('overtaken', 'something else was asked for since'), 'crash': None}

PLAYER = '''import json, sys, time
open(%r, 'a').write(' '.join(sys.argv[1:]) + '\\n')
time.sleep(0.3)
state, error = %r.get(sys.argv[2], ('ok', '')) or sys.exit(1)
print(json.dumps({'state': state, 'error': error}))
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    WatchingPopup {
        id: watching
        hoverTarget: Item {}
    }
    WatchingBar {
        id: pill
    }
    function find(item, name) {
        if (item.objectName === name && item.visible)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    property bool left: false
    property int step: 0
    property int waited: 0
    readonly property var failing: %(failing)s
    property int failed: 0
    StepTimer {
        interval: 50
        running: Config.ready
        onFired: {
            if (Library.starting.length > 0 && ++harness.waited < 200)
                return; // Each waits for the last one's answer
            const body = watching.contentItem;
            switch (harness.step++) {
            case 0:
                watching.pinned = true;
                Jellyfin.load.succeed(true);
                Library.itemAsked = {itemId: "ep7", season: ""};
                Library.itemPage = {state: "ok", item: {itemId: "ep7", kind: "series", title: "MINDHUNTER", next: "S2E7", year: "2017", genres: [],
                    minutes: 50, left: 33, progress: 0.33, played: false, overview: "", cover: "", url: "%(url)s/ep7"},
                    seasons: [], season: "", episodes: [{itemId: "ep7", number: 7, name: "Episode 7", minutes: 50, left: 33, progress: 0.33, played: false, url: ""}]};
                page.active = true;
                return;
            case 1:
                const play = harness.find(page.item, "play");
                play.clicked();
                harness.say("page", [Library.starting, play.busy, harness.left, harness.find(pill, "watchStarting")?.active]);
                play.clicked(); // Again before it plays: nothing more
                return;
            case 2:
                harness.say("page after", [harness.find(page.item, "play").busy, harness.left, harness.find(pill, "watchStarting")?.active]);
                const row = harness.find(page.item, "episode");
                row.tapped();
                harness.say("row", [Library.starting, row.busy]);
                return;
            case 3:
                harness.left = false;
                Library.play({itemId: "down", title: "Film first", url: ""});
                return;
            case 4:
                harness.say("page after a failure", [harness.find(page.item, "play").busy, harness.left]);
                page.item.visible = false;
                Library.play({itemId: "other", title: "Other", url: ""});
                return;
            case 5:
                harness.say("a hidden page", harness.left);
                page.active = false;
                const entry = MediaMenus.video({itemId: "film", title: "Night Train", url: "%(url)s/film"}, false, go => go(), false)[0];
                harness.say("entry", entry.text);
                entry.action();
                return;
            default:
                if (harness.failed < harness.failing.length) {
                    const id = harness.failing[harness.failed++];
                    Library.play({itemId: id, title: "Film " + id, url: "%(url)s/" + id});
                    return;
                }
                if (harness.step < 40) // The last one's notification is on its way
                    return;
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
    Item {
        id: card
        function leave(go) {
            harness.left = true;
            go();
        }
    }
    Loader {
        id: page
        active: false
        sourceComponent: WatchingItemPage {
            host: card
            room: 600
            width: 400
        }
    }
}
'''


class PlayVideoTest(ShellHarnessTest):
    SHELL = HARNESS % {'url': URL, 'failing': json.dumps(list(ANSWERS))}
    CONFIG = {'bar': {'jellyfin': {'enable': True, 'url': URL}}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.stub_bar_popups()
        asked = self.home / 'asked'
        scripts = self.config / 'scripts/homeserver'
        (scripts / 'jellyfin_player.py').write_text(PLAYER % (str(asked), ANSWERS))
        for name in ('library.py', 'homeserver.py'):
            (scripts / name).write_text('print(\'{"state": "unreachable", "error": "not in this test"}\')\n')
        tools = self.home / 'bin'
        tools.mkdir()
        for tool in ('xdg-open', 'notify-send'):
            (tools / tool).write_text(f'#!/bin/sh\necho "$@" >> {self.home / tool}\n')
            (tools / tool).chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = asked.read_text().splitlines()
        self.opened = (self.home / 'xdg-open').read_text().splitlines()
        self.notified = (self.home / 'notify-send').read_text().splitlines()

    def test_the_page_waits_on_its_button_and_leaves_once_it_plays(self):
        self.assertEqual(self.values['page'], ['ep7', True, False, True], 'starting: the button and the pill spin, the page stays')
        self.assertEqual(self.values['page after'], [False, True, False])
        self.assertEqual(self.values['row'], ['ep7', True], 'an episode plays from its row, which spins')
        self.assertEqual(self.values['page after a failure'], [False, False], 'the page stays, its button back')
        self.assertFalse(self.values['a hidden page'], "one the tab keeps out of sight leaves nothing")

    def test_every_place_asks_the_player_for_its_item_once(self):
        self.assertEqual(self.asked[:5], [f'{URL} {id}' for id in ('ep7', 'ep7', 'down', 'other', 'film')],
                         "the page's button (tapped twice), its episode's row, and last the menu")
        self.assertEqual(self.values['entry'], 'Play')

    def test_without_a_player_that_can_log_in_the_web_client_opens(self):
        self.assertEqual(self.opened, [f'{URL}/none', f'{URL}/nologin', f'{URL}/nokey'])

    def test_any_other_failure_says_why_but_not_that_something_else_was_asked_for(self):
        self.assertEqual(self.notified, ["-a Shell Couldn't play Film first no answer from jellyfin.example"] + [f"-a Shell Couldn't play Film {id} {error}" for id, error in (
            ('down', 'no answer from jellyfin.example'), ('refused', 'the server refused the token (401)'),
            ('stopped', "the player didn't start"), ('crash', 'jellyfin_player.py gave no answer'))])


if __name__ == '__main__':
    unittest.main()
