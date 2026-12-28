#!/usr/bin/env python3
"""scripts/homeserver/jellyfin_player.py against a fake Jellyfin, a fake keyring and a stand-in player that, like
jellyfin-mpv-shim, reads the login it's given, tells Jellyfin it's there and stays until it's stopped: what plays and from
where, that one player serves the next thing played too, what each failure answers, and that the login stays in the
runtime folder and out of what's printed. The real player was tried against a real Jellyfin by hand (the pull request).

Run with: python3 tests/run.py jellyfin_player
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/jellyfin_player.py'
KEY, TOKEN = 'jellyfin-test-key', 'player-test-token'
FILM, EPISODE, SHOW, EMPTY = 'film', 'ep2', 'show', 'empty'
ITEMS = {FILM: {'Id': FILM, 'Type': 'Movie', 'Name': 'Night Train', 'UserData': {'PlaybackPositionTicks': 420}},
         EPISODE: {'Id': EPISODE, 'Type': 'Episode', 'Name': 'Two', 'SeriesId': SHOW, 'SeasonId': 's1', 'UserData': {'PlaybackPositionTicks': 0}},
         SHOW: {'Id': SHOW, 'Type': 'Series', 'Name': 'Show'}, EMPTY: {'Id': EMPTY, 'Type': 'Series', 'Name': 'Empty'}}

PLAYER = '''#!{python}
import json, os, sys, time, urllib.request
folder = sys.argv[sys.argv.index('--config') + 1]
open('{home}/started', 'a').write(str(os.getpid()) + '\\n')
if '{breaks}' == 'stops':
    sys.exit(1)
if '{breaks}' == 'hangs':
    time.sleep(60)
login, settings = json.load(open(folder + '/cred.json'))[0], json.load(open(folder + '/conf.json'))
urllib.request.urlopen(urllib.request.Request(login['address'] + '/hello?token=' + login['AccessToken'] + '&device=' + settings['client_uuid'], method='POST'))
time.sleep(60)
'''


class Jellyfin:
    def __init__(self):
        self.quick_connect, self.refuse, self.plays = True, False, True
        self.approved, self.session, self.commands = None, None, []
        self.on_play = None  # Once, in place of playing

    def __call__(self, method, path, headers, body):
        url = urllib.parse.urlsplit(path)
        query = dict(urllib.parse.parse_qsl(url.query))
        login = headers.get('Authorization', '')
        if url.path == '/QuickConnect/Initiate':
            return 200, {'Code': '123456', 'Secret': 'quick'}
        if url.path == '/Users/AuthenticateWithQuickConnect':
            if self.approved != ('123456', 'admin') or json.loads(body) != {'Secret': 'quick'}:
                return 401, None
            return 200, {'AccessToken': TOKEN, 'ServerId': 'server-1', 'User': {'Id': 'admin', 'Name': 'User'}}
        if url.path == '/hello':
            self.session = {'Id': 'session', 'DeviceId': query['device'], 'SupportsRemoteControl': query['token'] == TOKEN}
            return 200, None
        if self.refuse or f'Token="{KEY}"' not in login:
            return 401, None
        if url.path == '/Users':
            return 200, [{'Id': 'admin', 'Policy': {'IsAdministrator': True}}]
        if url.path == '/QuickConnect/Enabled':
            return 200, self.quick_connect
        if url.path == '/QuickConnect/Authorize':
            self.approved = (query['code'], query['userId'])
            return 200, True
        if url.path == '/Sessions':
            return 200, [self.session] if self.session and query['deviceId'] == self.session['DeviceId'] else []
        if url.path == '/Sessions/session/Playing':
            self.commands.append((query['playCommand'], query['itemIds'], query['startPositionTicks']))
            leaving, self.on_play = self.on_play, None
            if leaving:
                leaving()
            elif self.plays:
                self.session = {**self.session, 'NowPlayingItem': {'Id': query['itemIds']}}
            return 204, None
        if url.path == '/Shows/NextUp':
            return 200, {'Items': [ITEMS[EPISODE]] if query['seriesId'] == SHOW else []}
        if url.path.startswith('/Shows/'):
            return 200, {'Items': []}
        return (200, ITEMS[url.path.split('/')[2]]) if url.path.split('/')[2] in ITEMS else (404, None)


class JellyfinPlayerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.runtime = self.home / 'runtime'
        self.runtime.mkdir()
        self.path = f'{self.home}/bin:/usr/bin:/bin'
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        (self.home / 'secrets/jellyfin').write_text(KEY)
        self.fake = Jellyfin()
        server = JsonServer(self.fake)
        self.addCleanup(server.close)
        self.url = server.url
        self.install_player()
        self.addCleanup(self.stop_player)

    def install_player(self, breaks=''):
        player = self.home / 'bin/jellyfin-mpv-shim'
        player.write_text(PLAYER.format(python=sys.executable, home=self.home, breaks=breaks))
        player.chmod(0o755)

    def started(self):
        log = self.home / 'started'
        return [int(pid) for pid in log.read_text().split()] if log.exists() else []

    def stop_player(self):
        for pid in self.started():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.fake.session = None

    def play(self, item, url=None, wait=None):
        env = {**os.environ, 'HOME': str(self.home), 'PATH': self.path, 'XDG_RUNTIME_DIR': str(self.runtime),
               'XDG_STATE_HOME': str(self.home / 'state'), 'XDG_CACHE_HOME': str(self.home / 'cache'), 'NO_PROXY': '*'}
        command = [sys.executable, str(SCRIPT), url or self.url, item]
        if wait is not None:  # The same, giving up sooner
            command[1:2] = ['-c', f'import runpy, sys; sys.argv = sys.argv[1:]; sys.path.insert(0, {str(SCRIPT.parent)!r}); import jellyfin_player as p\n'
                            f'p.WAIT = {wait}\ntry:\n    p.play(*sys.argv[1:])\nexcept p.Failure as f:\n    print(p.json.dumps(dict(state=f.state, error=f.error)))', 'x']
        run = subprocess.run(command, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.stderr, '')
        for secret in (KEY, TOKEN):
            self.assertNotIn(secret, run.stdout)
        answer = json.loads(run.stdout)
        return answer['state'], answer['error']

    def test_it_logs_in_starts_the_player_and_plays_from_where_it_was_left(self):
        self.assertEqual(self.play(FILM), ('ok', ''))
        self.assertEqual(self.fake.commands, [('PlayNow', FILM, '420')])
        self.assertEqual(self.play(EPISODE), ('ok', ''))
        self.assertEqual(self.fake.commands[1:], [('PlayNow', EPISODE, '0')])
        self.assertEqual(len(self.started()), 1, 'the same player plays the next one')

    def test_a_series_plays_its_next_episode(self):
        self.assertEqual(self.play(SHOW), ('ok', ''))
        self.assertEqual(self.fake.commands, [('PlayNow', EPISODE, '0')])
        self.assertEqual(self.play(EMPTY), ('failed', 'it has no episodes'))

    def test_a_player_that_left_starts_again(self):
        self.play(FILM)
        self.stop_player()
        self.assertEqual(self.play(FILM), ('ok', ''))
        self.assertEqual(len(self.started()), 2)

    def test_the_login_is_only_in_the_runtime_folder(self):
        self.play(FILM)
        holds = [path for path in self.home.rglob('*') if path.is_file() and TOKEN in path.read_text(errors='replace')]
        self.assertEqual(holds, [self.runtime / 'jellyfin-mpv-shim/cred.json'])
        self.assertEqual(holds[0].parent.stat().st_mode & 0o777, 0o700, 'for this user alone')

    def test_the_players_own_settings_come_back_with_the_shells_over_them(self):
        kept = self.home / 'state/quickshell/user/jellyfin-player.json'
        kept.parent.mkdir(parents=True)
        kept.write_text('{"subtitle_size": 150, "check_updates": true}')
        self.play(FILM)
        settings = json.loads((self.runtime / 'jellyfin-mpv-shim/conf.json').read_text())
        self.assertEqual((settings['subtitle_size'], settings['check_updates']), (150, False))
        # What it runs once idle keeps them and ends it: here in a shell of the test's, its parent a process to end
        settings['subtitle_size'] = 175
        (self.runtime / 'jellyfin-mpv-shim/conf.json').write_text(json.dumps(settings))
        parent = subprocess.run([sys.executable, '-c', 'import os, sys, time; os.system(sys.argv[1]); time.sleep(5)', settings['idle_cmd']], timeout=20)
        self.assertEqual(parent.returncode, -signal.SIGTERM)
        self.assertEqual(json.loads(kept.read_text())['subtitle_size'], 175)

    def test_no_player(self):
        (self.home / 'bin/jellyfin-mpv-shim').unlink()
        self.path = f'{self.home}/bin'  # Not one installed here
        self.assertEqual(self.play(FILM), ('not_installed', 'jellyfin-mpv-shim is not installed'))

    def test_no_key(self):
        (self.home / 'secrets/jellyfin').unlink()
        self.assertEqual(self.play(FILM)[0], 'not_configured')

    def test_quick_connect_off(self):
        self.fake.quick_connect = False
        self.assertEqual(self.play(FILM), ('no_login', 'Quick Connect is off in Jellyfin'))
        self.assertEqual(self.started(), [])
        self.fake.quick_connect = True
        self.assertEqual(self.play(FILM), ('ok', ''), 'a try that failed leaves nothing in the way of the next')

    def test_jellyfin_down_or_refusing_the_key(self):
        self.assertEqual(self.play(FILM, 'http://127.0.0.1:9'), ('unreachable', 'no answer from 127.0.0.1:9'))
        self.fake.refuse = True
        self.assertEqual(self.play(FILM), ('rejected', 'the server refused the token (401)'))

    def test_a_player_that_stops_or_never_plays(self):
        self.install_player(breaks='stops')
        before = time.monotonic()
        self.assertEqual(self.play(FILM), ('failed', "the player didn't start"))
        self.assertLess(time.monotonic() - before, 10, 'said as it stops, not after the whole wait')
        for breaks, plays, error in (('hangs', True, "the player didn't start"), ('', False, "the player didn't play it")):
            self.install_player(breaks)
            self.fake.plays = plays
            self.assertEqual(self.play(FILM, wait=2), ('failed', error))
            self.fake.session = None
        self.fake.plays = True
        self.assertEqual(self.play(FILM), ('ok', ''), 'each was stopped, so the next Play starts another')
        self.assertEqual(len(self.started()), 4)

    def test_a_player_that_was_leaving_is_followed_by_another(self):
        self.play(FILM)
        self.fake.on_play = self.stop_player  # It goes with the command, which it never obeyed
        self.assertEqual(self.play(EPISODE), ('ok', ''))
        self.assertEqual(self.fake.commands[1:], [('PlayNow', EPISODE, '0')] * 2)
        self.assertEqual(len(self.started()), 2)


if __name__ == '__main__':
    unittest.main()
