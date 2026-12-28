#!/usr/bin/env python3
"""A playlist's download as the Music service runs it (services/Music.qml's download, stopDownload,
chooseDownloadFolder and refreshDownloaded) in isolated, offscreen Quickshell, against a stand-in djpull.py that
speaks its lines and a stand-in kdialog: the service follows the file on its way, runs one download at a time, Stop
reaches the script as SIGTERM and its answer is kept, what was downloaded is read again once a download ends, and a
download goes to the user's Downloads until a folder is picked in the system's dialog, which is then kept and used
(a dialog cancelled changes nothing). The script itself, against a fake Navidrome and a made-up folder, is
tests/test_djpull.py's.

Run with: python3 tests/run.py music_download
"""
import json
import os
import shutil
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest, SOURCE

SHELL = '''//@ pragma UseQApplication
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    StepTimer {
        id: steps
        property int step: 0
        interval: 2000 // A dialog, a download and a look at the folder all fit in one, on CI's two cores too
        running: ForkConfig.ready
        onFired: {
            if (steps.step === 0) {
                Music.download({ id: "slow", name: "Slow" });
            } else if (steps.step === 1) {
                harnessRoot.seen.onItsWay = Music.pulling;
                Music.download({ id: "mine", name: "Warm-up" });
                harnessRoot.seen.another = Music.pulling.id;
                Music.stopDownload();
            } else if (steps.step === 2) {
                harnessRoot.seen.stopped = [Music.pulling, Music.pulled];
                Music.chooseDownloadFolder({ id: "mine", name: "Warm-up" }); // The dialog answers the picked folder
            } else if (steps.step === 3) {
                harnessRoot.seen.ended = [Music.pulling, Music.pulled, Music.downloaded];
                harnessRoot.seen.picked = [Music.downloadFolder, Persistent.states.music.downloadFolder];
                harnessRoot.seen.shown = [Music.shortFolder(Music.defaultDownloadFolder), Music.shortFolder(Music.downloadFolder + "/Warm-up"),
                    Music.shortFolder("/srv/media/Dj Music")];
                Music.chooseDownloadFolder({ id: "slow", name: "Slow" }); // And nothing this time: cancelled
            } else {
                harnessRoot.seen.cancelled = [Music.pulling, Music.downloadFolder];
                console.log("TEST seen: " + JSON.stringify(harnessRoot.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
            steps.step++;
        }
    }
}
'''

SCRIPT = '''#!/usr/bin/env python3
import json, signal, sys, time
def emit(event):
    print(json.dumps(event), flush=True)
def stop(*_):
    raise KeyboardInterrupt
with open(LOG, 'a') as log:
    log.write(json.dumps(sys.argv[1:]) + '\\n')
if sys.argv[1] == 'status':
    emit({'state': 'ok', 'error': '', 'there': True, 'playlists': {'mine': {'folder': 'Warm-up', 'missing': 0, 'stale': 0}}})
    sys.exit()
signal.signal(signal.SIGTERM, stop)
done = {'event': 'done', 'state': 'ok', 'error': '', 'playlist': 'from the script', 'folder': '', 'removed': 0, 'failed': []}
emit({'event': 'start', 'playlist': 'from the script', 'folder': '', 'total': 2, 'remove': 0})
emit({'event': 'file', 'index': 1, 'total': 2, 'name': 'Orla - One.aiff'})
if sys.argv[4] == 'slow':
    try:
        time.sleep(60)
    except KeyboardInterrupt:
        emit(dict(done, added=0, stopped=True))
        sys.exit()
emit({'event': 'file', 'index': 2, 'total': 2, 'name': 'Orla - Two.aiff'})
emit(dict(done, added=2, stopped=False))
'''


# The system's folder dialog: the picked folder the first time it's asked, nothing (cancelled) after
KDIALOG = '''#!/bin/sh
printf '%s\\n' "$*" >> LOG
[ -e ASKED ] && exit 1
touch ASKED
echo PICKED
'''


class MusicDownloadTest(ShellHarnessTest):
    SHELL = SHELL
    CONFIG = {'library': {'navidromeUrl': 'http://navidrome.invalid'}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        log = self.home / 'djpull.log'
        (self.config / 'scripts/music/djpull.py').write_text(SCRIPT.replace('LOG', repr(str(log))))
        self.picked = self.home / 'drive/Dj Music'
        self.downloads = str(self.home / 'Downloads')  # XDG's, with no user-dirs.dirs to say otherwise
        kdialog = self.home / 'bin/kdialog'
        kdialog.parent.mkdir()
        kdialog.write_text(KDIALOG.replace('LOG', f"'{self.home / 'kdialog.log'}'").replace('ASKED', f"'{self.home / 'asked'}'")
                           .replace('PICKED', f"'{self.picked}/'"))
        kdialog.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f'{kdialog.parent}:{os.environ["PATH"]}'):
            self.seen = json.loads(self.run_harness()['seen'])
        self.ran = [json.loads(line) for line in log.read_text().splitlines()]
        self.dialogs = (self.home / 'kdialog.log').read_text().splitlines()

    def test_it_follows_the_file_on_its_way(self):
        self.assertEqual(self.seen['onItsWay'], {'id': 'slow', 'name': 'Slow', 'index': 1, 'total': 2, 'file': 'Orla - One.aiff'})

    def test_one_download_runs_at_a_time(self):
        self.assertEqual(self.seen['another'], 'slow', 'a second one asked for meanwhile does not start')
        self.assertEqual([args[0] for args in self.ran], ['pull', 'status', 'pull', 'status'], self.ran)

    def test_stop_reaches_the_script_and_its_answer_is_kept_under_the_playlists_own_name(self):
        pulling, pulled = self.seen['stopped']
        self.assertIsNone(pulling)
        self.assertEqual((pulled['id'], pulled['name'], pulled['state'], pulled['stopped'], pulled['added']), ('slow', 'Slow', 'ok', True, 0), pulled)

    def test_a_download_that_ends_says_what_it_did_and_what_was_downloaded_is_read_again(self):
        pulling, pulled, downloaded = self.seen['ended']
        self.assertIsNone(pulling)
        self.assertEqual((pulled['id'], pulled['added'], pulled['stopped'], pulled['failed']), ('mine', 2, False, []), pulled)
        self.assertEqual(downloaded, {'mine': {'folder': 'Warm-up', 'missing': 0, 'stale': 0}})

    def test_a_download_goes_to_the_users_downloads_until_a_folder_is_picked(self):
        self.assertEqual(self.ran[0], ['pull', 'http://navidrome.invalid', self.downloads, 'slow'])
        self.assertEqual(self.ran[1], ['status', 'http://navidrome.invalid', self.downloads])

    def test_a_folder_picked_in_the_systems_dialog_is_kept_and_the_playlist_goes_there(self):
        picked = str(self.picked)  # As the dialog said it, less its last slash
        self.assertIn(f'--getexistingdirectory {self.downloads}', self.dialogs[0], 'the dialog opens where downloads go now')
        self.assertEqual(self.seen['picked'], [picked, picked])
        self.assertEqual(self.ran[2:], [['pull', 'http://navidrome.invalid', picked, 'mine'], ['status', 'http://navidrome.invalid', picked]])

    def test_a_folder_shows_from_the_home_folder_when_it_is_in_it(self):
        self.assertEqual(self.seen['shown'], ['~/Downloads', '~/drive/Dj Music/Warm-up', '/srv/media/Dj Music'])

    def test_a_dialog_cancelled_downloads_nothing_and_keeps_the_folder(self):
        self.assertEqual(len(self.dialogs), 2, 'it was asked a second time')
        self.assertEqual(self.seen['cancelled'], [None, str(self.picked)])


if __name__ == '__main__':
    unittest.main()
