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
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool
from fake_jellyfin import EMPTY, EPISODE, FILM, KEY, PLAYER, SHOW, TOKEN, Jellyfin
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/jellyfin_player.py'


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

    def play(self, item, url=None, wait=None, more=()):
        return self.answer(self.ask(item, url, wait, more), wait)

    def ask(self, item, url=None, wait=None, more=()):
        env = {**os.environ, 'HOME': str(self.home), 'PATH': self.path, 'XDG_RUNTIME_DIR': str(self.runtime),
               'XDG_STATE_HOME': str(self.home / 'state'), 'XDG_CACHE_HOME': str(self.home / 'cache'), 'NO_PROXY': '*'}
        command = [sys.executable, str(SCRIPT), url or self.url, item, *more]
        if wait is not None:  # The same, giving up sooner
            command[1:2] = ['-c', f'import runpy, sys; sys.argv = sys.argv[1:]; sys.path.insert(0, {str(SCRIPT.parent)!r}); import jellyfin_player as p\n'
                            f'p.WAIT = {wait}\ntry:\n    p.play(*sys.argv[1:])\n    print(p.json.dumps(dict(state="ok", error="")))\nexcept p.Failure as f:\n    print(p.json.dumps(dict(state=f.state, error=f.error)))', 'x']
        return subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def answer(self, run, wait=None):
        said, wrong = run.communicate(timeout=30)
        self.assertEqual(wrong, '')
        for secret in (KEY, TOKEN):
            self.assertNotIn(secret, said)
        answer = json.loads(said)
        if wait is None:
            self.assertEqual(run.returncode, 0 if answer['state'] == 'ok' else 1)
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

    def test_what_it_plays_is_left_alone_when_asked_so(self):
        again = {'more': ['--unless-playing']}
        for item in (FILM, FILM, SHOW, SHOW, EPISODE, FILM):
            self.assertEqual(self.play(item, **again), ('ok', ''))
        self.assertEqual([item for _, item, _ in self.fake.commands], [FILM, EPISODE, FILM], 'a series is playing with any of its episodes')
        self.assertEqual(self.play(FILM), ('ok', ''))
        self.assertEqual(len(self.fake.commands), 4, 'Play itself always does')

    def test_what_it_plays_is_noted_for_a_layout_to_keep(self):
        noted = self.runtime / 'jellyfin-mpv-shim/playing'
        self.play(FILM)
        self.assertEqual(json.loads(noted.read_text()), {'item': FILM, 'title': 'Night Train', 'series': False, 'year': 1977, 'plays': True})
        self.play(EPISODE)  # The series, so another day it goes on with the next
        self.assertEqual(json.loads(noted.read_text()), {'item': SHOW, 'title': 'Nightly Show', 'series': True, 'year': None, 'plays': True})
        self.play('removed')
        self.assertEqual(json.loads(noted.read_text())['item'], SHOW)

    def test_an_item_that_is_gone(self):
        self.assertEqual(self.play('removed'), ('gone', "it isn't in Jellyfin any more"))
        self.assertEqual(self.started(), [])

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

    def wait_for(self, what):
        until = time.monotonic() + 10
        while not what():
            self.assertLess(time.monotonic(), until, 'waited in vain')
            time.sleep(0.02)

    def runs(self):
        return [pid for pid in self.started() if Path(f'/proc/{pid}/stat').exists() and ') Z ' not in Path(f'/proc/{pid}/stat').read_text()]

    def test_a_request_overtaken_by_another_leaves_the_player_alone(self):
        self.fake.plays = False
        first = self.ask(FILM, wait=2)
        self.wait_for(lambda: self.fake.commands)  # Told, and its window can be there, but it doesn't play yet
        self.fake.plays = True
        self.assertEqual(self.play(EPISODE), ('ok', ''))
        self.assertEqual(self.answer(first, 2)[0], 'overtaken')
        time.sleep(2.2)  # Past the time the first had
        self.assertEqual((len(self.runs()), self.fake.session['NowPlayingItem']['Id']), (1, EPISODE))
        self.assertEqual([item for _, item, _ in self.fake.commands], [FILM, EPISODE])

    def test_one_overtaken_as_the_player_starts_tells_it_nothing(self):
        self.install_player(breaks='late')
        first = self.ask(FILM)
        self.wait_for(self.started)
        self.assertEqual(self.play(EPISODE), ('ok', ''))
        self.assertEqual(self.answer(first)[0], 'overtaken')
        self.assertEqual(([item for _, item, _ in self.fake.commands], len(self.started())), ([EPISODE], 1))

    def test_the_last_asked_for_counts_though_the_one_before_is_found_later(self):
        found, self.fake.items = self.fake.items, {**self.fake.items}

        class Slow(dict):
            def __getitem__(items, key):
                if key == FILM and not self.fake.commands:
                    time.sleep(1)
                return found[key]
        self.fake.items = Slow(found)
        first = self.ask(FILM)
        time.sleep(0.5)
        self.assertEqual(self.play(EPISODE), ('ok', ''))
        self.assertEqual(self.answer(first)[0], 'overtaken')
        self.assertEqual([item for _, item, _ in self.fake.commands], [EPISODE])

    def test_what_has_nothing_to_play_overtakes_nothing(self):
        self.fake.plays = False
        first = self.ask(FILM)
        self.wait_for(lambda: self.fake.commands)
        self.assertEqual([self.play(item)[0] for item in ('removed', EMPTY)], ['gone', 'failed'])
        self.fake.session = {**self.fake.session, 'NowPlayingItem': self.fake.items[FILM]}
        self.assertEqual(self.answer(first), ('ok', ''))

    def test_the_film_it_has_is_asked_for_again_while_another_is_on_its_way(self):
        self.play(FILM)
        self.fake.plays = False
        other = self.ask(EPISODE)
        self.wait_for(lambda: len(self.fake.commands) == 2)
        self.assertEqual(self.play(FILM, more=['--unless-playing']), ('ok', ''))
        self.assertEqual(self.answer(other)[0], 'overtaken')
        self.assertEqual([item for _, item, _ in self.fake.commands], [FILM, EPISODE, FILM], 'or the other would play')

    def test_what_came_with_nobody_left_to_note_it_is_left_alone(self):
        for count, (asked, item) in enumerate(((FILM, FILM), (SHOW, EPISODE)), 1):
            self.fake.plays = False
            first = self.ask(asked)
            self.wait_for(lambda: len(self.fake.commands) == count and json.loads((self.runtime / 'jellyfin-mpv-shim/playing').read_text())['item'] == asked)
            first.kill()
            first.communicate()
            self.fake.session = {**self.fake.session, 'NowPlayingItem': self.fake.items[item]}
            self.assertEqual(self.play(asked, more=['--unless-playing']), ('ok', ''))
            self.assertEqual(len(self.fake.commands), count, 'it would start again')

    def test_a_player_told_by_jellyfins_own_page_isnt_stopped(self):
        self.fake.plays = False
        first = self.ask(FILM, wait=1)
        self.wait_for(lambda: self.fake.commands)
        self.fake.session = {**self.fake.session, 'NowPlayingItem': self.fake.items['film2']}
        self.assertEqual(self.answer(first, 1), ('failed', "the player didn't play it"))
        self.assertEqual(len(self.runs()), 1)

    def test_a_player_that_was_leaving_is_followed_by_another(self):
        self.play(FILM)
        self.fake.on_play = self.stop_player  # It goes with the command, which it never obeyed
        self.assertEqual(self.play(EPISODE), ('ok', ''))
        self.assertEqual(self.fake.commands[1:], [('PlayNow', EPISODE, '0')] * 2)
        self.assertEqual(len(self.started()), 2)


if __name__ == '__main__':
    unittest.main()
