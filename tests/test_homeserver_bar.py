#!/usr/bin/env python3
"""The bar's homeserver data: scripts/homeserver/homeserver.py against fake Uptime Kuma, ntfy, Beszel,
Backrest and keyring, then the Homeserver service in isolated, offscreen Quickshell (tests/shell_harness.py).
Nothing reaches the real server, the keyring or the desktop's notifications.
Run with: python3 tests/run.py homeserver
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time
import unittest

from shell_harness import ShellHarnessTest, SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/homeserver.py'

PAGE = {'publicGroupList': [{'name': 'Server', 'monitorList': [{'id': 1, 'name': 'Jellyfin'}, {'id': 2, 'name': 'Sonarr'},
                                                               {'id': 3, 'name': 'Vikunja'}]}]}
BEATS = {'heartbeatList': {'1': [{'status': 0, 'time': '2026-11-29 12:00:00'}, {'status': 1, 'time': '2026-11-29 12:01:00'}],
                           '2': [{'status': 1, 'time': '2026-11-29 12:00:00'}, {'status': 0, 'time': '2026-11-29 12:01:00', 'msg': 'timeout'}],
                           '3': [{'status': 1, 'time': '2026-11-29 12:01:00'}]}}
# What Beszel's PocketBase API gives, trimmed to what the bar reads.
BESZEL_PASSWORD = 'beszel-test-login'
SYSTEMS = {'items': [{'id': 'fx', 'name': 'Homeserver', 'status': 'up',
                      'info': {'cpu': 19.15, 'mp': 48.71, 'dp': 93.68, 'dt': 81, 'la': [3.08, 3.56, 3.63], 'u': 611589}},
                     {'id': 'other', 'name': 'Laptop', 'status': 'up', 'info': {'cpu': 3}}]}
STATS = {'items': [{'system': 'fx', 'type': '1m', 'stats': {'m': 23.33, 'mu': 11.37, 'd': 907.14, 'du': 806.59}}]}
MACHINE = {'name': 'Homeserver', 'up': True, 'cpu': 19.15, 'memPercent': 48.71, 'memUsed': 11.37, 'memTotal': 23.33,
           'diskPercent': 93.68, 'diskUsed': 806.59, 'diskTotal': 907.14, 'temperature': 81, 'load': [3.08, 3.56, 3.63],
           'uptime': 611589}
BACKREST_LOGIN = 'backup-user:backrest-test-login'


def backup(id, plan, status, end, message='', dry_run=False):
    """A Backrest backup operation as GetOperations gives it (protojson: int64 as strings)."""
    return {'id': str(id), 'planId': plan, 'repoId': 'local', 'status': status, 'unixTimeStartMs': str(end - 1000),
            'unixTimeEndMs': str(end), 'displayMessage': message, 'operationBackup': {'dryRun': dry_run} if dry_run else {}}


OPERATIONS = [
    backup(1, 'appdata', 'STATUS_ERROR', 100, 'an older failure, since fixed'),
    backup(2, 'appdata', 'STATUS_SUCCESS', 200),
    backup(3, 'pictures', 'STATUS_SUCCESS', 150),
    backup(4, 'pictures', 'STATUS_ERROR', 180, 'repository is locked'),
    backup(5, 'archive', 'STATUS_SUCCESS', 250),
    backup(6, 'archive', 'STATUS_USER_CANCELLED', 300),
    backup(7, 'archive', 'STATUS_ERROR', 400, 'only a dry run', dry_run=True),
    dict(backup(8, 'archive', 'STATUS_PENDING', 0), unixTimeEndMs='0', unixTimeStartMs='900'),
    {'id': '9', 'planId': '_system_', 'status': 'STATUS_ERROR', 'unixTimeEndMs': '500', 'operationPrune': {}},
]


def beats(now, *runs, every=1, ping=20):
    """Uptime Kuma's beats of one check up to now, one each `every` minutes: runs of (how many, status, message), the oldest
    first. Its times are UTC with no zone written."""
    states = [(status, message) for count, status, message in runs for _ in range(count)]
    return [{'status': status, 'msg': message, 'ping': ping if status == 1 else None,
             'time': time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(now - (len(states) - 1 - at) * every * 60)) + '.250'}
            for at, (status, message) in enumerate(states)]


def ntfy_message(id, title, priority=3):
    return {'id': id, 'event': 'message', 'time': 1795913472, 'topic': 'homeserver', 'title': title,
            'message': 'body of ' + title, 'priority': priority}


# The popup's areas as a fork.json sets them (bar.homeserver.areas): the shell's own default names no service.
AREAS = [
    {'key': 'media', 'label': 'Media', 'rows': [
        {'icon': 'live_tv', 'label': 'Jellyfin', 'checks': ['Jellyfin']},
        {'icon': 'movie_filter', 'label': 'Seerr', 'checks': ['Seerr']},
        {'icon': 'download', 'label': 'arr', 'checks': ['Sonarr', 'Radarr', 'Prowlarr', 'Bazarr', 'arr-recovery', 'FlareSolverr']},
        {'icon': 'cloud_sync', 'label': 'Debrid', 'checks': ['Decypharr', 'Debrid mount', 'Debrid search adapter']},
        {'icon': 'menu_book', 'label': 'Books and manga', 'checks': ['Kavita', 'Shelfmark', 'Suwayomi']}]},
    {'key': 'home', 'label': 'Home', 'rows': [{'icon': 'home', 'label': 'Home Assistant', 'checks': ['Home Assistant']}]},
    {'key': 'infra', 'label': 'Infra', 'rows': [
        {'icon': 'rocket_launch', 'label': 'Deploy', 'checks': ['Deploy']},
        {'icon': 'backup', 'label': 'Backup', 'checks': ['Backrest']},
        {'icon': 'apps', 'label': 'Apps', 'checks': ['Homepage', 'Beszel', 'Notifications', 'Sure', 'Vikunja', 'Vaultwarden', 'Syncthing'],
         'rest': True}]},
]


def iso(seconds):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(seconds))


def site_status(now):
    """The homeserver's public status.json, trimmed to what the bar reads: the site's deploy, failed two hours
    ago, is newer than the server's."""
    return {'v': 1, 'updated': iso(now), 'devices': {'server': {'state': 'ok'}},
            'deploys': {'server': {'state': 'ok', 'at': iso(now - 5 * 3600)}, 'site': {'state': 'failed', 'at': iso(now - 2 * 3600)}},
            'ci': {'state': 'busy', 'jobs_24h': 6, 'minutes_saved_30d': 412},
            'agents': {'server': {'running': 2, 'idle': 1, 'kinds': []}, 'pc': {'running': 1, 'idle': 0, 'kinds': []}}}


def needs_you(id, topic, title, ago, sequence=None, click='', priority=3):
    message = {'id': id, 'event': 'message', 'time': int(time.time()) - ago, 'topic': topic, 'title': title,
               'message': 'about ' + title, 'priority': priority}
    if sequence:
        message['sequence_id'] = sequence
    if click:
        message['click'] = click
    return message


def cleared(event, topic, sequence):
    return {'id': 'e-' + sequence, 'event': event, 'time': int(time.time()), 'topic': topic, 'sequence_id': sequence}


# An ntfy of a to-do topic, a pet one and an alerts one. What it had: a task cleared since, a pet's message, a
# second task, a feeder problem, one too old for Needs you, and an alert. Then, live: the second task updated, the
# pet's message deleted, the feeder working again and a meal given (both quiet), a new task and a new alert.
NEEDS_YOU_PAST = [
    {'event': 'open'},
    needs_you('t1', 'todo', 'Water the plants', 3600, 'task-1'),
    needs_you('p1', 'pet', 'Litter box needs a clean', 1800),
    needs_you('t2', 'todo', 'Renew the domain', 600, 'task-2'),
    needs_you('f1', 'pet', 'The feeder is offline', 500, 'feeder-1', priority=4),
    cleared('message_clear', 'todo', 'task-1'),
    needs_you('old', 'todo', 'Something from yesterday', 30 * 3600),
    needs_you('h1', 'alerts', 'Backup finished', 60),
]
NEEDS_YOU_LIVE = [
    needs_you('t2b', 'todo', 'Renew the domain today', 0, 'task-2'),
    cleared('message_delete', 'pet', 'p1'),
    needs_you('f1b', 'pet', 'The feeder works again', 0, 'feeder-1', priority=2),
    needs_you('m1', 'pet', 'Gave a meal', 0, priority=2),
    dict(needs_you('t3', 'todo', 'Pay the bill', 0, click='https://tasks.example/3'), actions=[
        {'id': 'a', 'action': 'http', 'label': 'Paid', 'url': 'https://ntfy.example/todo', 'method': 'PUT', 'body': 'paid',
         'headers': {'X-Tags': 'done'}, 'clear': True},
        {'id': 'b', 'action': 'broadcast', 'label': 'Snooze', 'extras': {'cmd': 'snooze'}},
        {'id': 'c', 'action': 'view', 'label': 'Open', 'url': 'https://tasks.example/3'},
        {'id': 'd', 'action': 'view', 'label': 'Files', 'url': 'file:///home'}]),
    dict(needs_you('h2', 'alerts', 'Disk is filling up', 0), priority=4),
]


class FakeServer:
    """Uptime Kuma's status page and an ntfy that answers a poll with what it had and then sends
    one new message on the stream and holds it open."""

    def __init__(self, drop_stream=False):
        self.requests = []
        self.logins = 0
        # Beszel's tokens: each good for expires_after requests, as an expired session.
        self.expires_after = 1000
        self.tokens = {}
        self.operations = OPERATIONS
        self.backrest_bodies = []
        self.writes = []  # (method, path, the headers a write is told to send, body) of each ntfy or Backrest write
        self.redirect_to = ''  # Where /moved/ sends a write
        self.site = site_status(time.time())
        self.page, self.beats = PAGE, BEATS  # Uptime Kuma's status page
        self.history = []  # Beszel's 20-minute records, whatever time is asked for
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def write(self):
                body = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode()
                seen = {key: self.headers[key] for key in ('X-Tags', 'Title', 'Authorization', 'Cookie', 'X-Forwarded-For')
                        if key in self.headers}
                if self.headers['Host'] != fake.url.split('//')[1]:
                    seen['Host'] = self.headers['Host']
                fake.writes.append((self.command, self.path, seen, body))
                if self.path.startswith('/locked/'):  # A topic only a token can write to
                    return self.send_json({'code': 40301, 'error': 'forbidden'}, 403)
                if self.path.startswith('/moved/'):
                    self.send_response(307)
                    self.send_header('Location', fake.redirect_to)
                    self.send_header('Content-Length', '0')
                    return self.end_headers()
                if self.path.startswith('/plain/'):  # Taken, with an answer that isn't JSON
                    self.send_response(200)
                    self.send_header('Content-Length', '4')
                    self.end_headers()
                    return self.wfile.write(b'sent')
                if self.path == '/v1.Backrest/Backup':  # Backrest answers once the backup has ended
                    plan = json.loads(body)['value']
                    if plan == 'missing':
                        return self.send_json({'code': 'not_found'}, 404)
                    time.sleep(6 if plan == 'slow' else 0)
                return self.send_json({})

            do_PUT = do_DELETE = write

            def do_POST(self):
                fake.requests.append(self.path)
                if not self.path.startswith(('/api/', '/v1.Backrest/GetOperations')):
                    return self.write()
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.path == '/api/collections/users/auth-with-password':
                    if body != {'identity': 'user@homeserver.local', 'password': BESZEL_PASSWORD}:
                        return self.send_json({'message': 'Failed to authenticate.'}, 400)
                    fake.logins += 1
                    token = f'token-{fake.logins}'
                    fake.tokens[token] = fake.expires_after
                    return self.send_json({'token': token})
                if self.path == '/v1.Backrest/GetOperations':
                    if self.headers.get('Authorization') != 'Basic ' + base64.b64encode(BACKREST_LOGIN.encode()).decode():
                        return self.send_json({'code': 'unauthenticated'}, 401)
                    fake.backrest_bodies.append(body)
                    return self.send_json({'operations': fake.operations})
                self.send_response(404)
                self.end_headers()

            def beszel(self, value):
                token = self.headers.get('Authorization', '')
                if fake.tokens.get(token, 0) <= 0:
                    return self.send_json({'message': 'The request requires valid record authorization token.'}, 401)
                fake.tokens[token] -= 1
                return self.send_json(value)

            def do_GET(self):
                fake.requests.append(self.path)
                if self.path.startswith('/api/collections/systems/records'):
                    return self.beszel(SYSTEMS)
                if self.path.startswith('/api/collections/system_stats/records') and "system%3D%27fx%27" in self.path:
                    return self.beszel({'items': fake.history} if 'type%3D%2720m%27' in self.path else STATS)
                if self.path == '/status.json':
                    # As Cloudflare in front of the real one does.
                    if self.headers.get('User-Agent', '').startswith('Python-urllib'):
                        return self.send_json({'error': 'forbidden'}, 403)
                    return self.send_json(fake.site)
                if self.path == '/broken.json':
                    return self.send_lines(['not', 'json'])
                if self.path.startswith('/alerts,todo,pet/json') and 'poll=1' in self.path:
                    return self.send_lines(NEEDS_YOU_PAST)
                if self.path.startswith('/alerts,todo,pet/json'):
                    self.send_response(200)
                    self.end_headers()
                    for message in NEEDS_YOU_LIVE:
                        self.wfile.write((json.dumps(message) + '\n').encode())
                    self.wfile.flush()
                    time.sleep(30)
                    return
                if self.path == '/api/status-page/site':
                    return self.send_json(fake.page)
                if self.path == '/api/status-page/heartbeat/site':
                    return self.send_json(fake.beats)
                if self.path.startswith('/homeserver,homeserver-todo/json') and 'poll=1' in self.path:
                    return self.send_lines([{'event': 'open'}, ntfy_message('a1', 'TorBox is back'),
                                            ntfy_message('a2', 'Deploy waiting', 4)])
                if self.path.startswith('/homeserver,homeserver-todo/json') and drop_stream:
                    self.send_response(200)
                    self.send_header('Transfer-Encoding', 'chunked')
                    self.end_headers()
                    self.wfile.write(b'c8\r\n{"event": "message", "id": "cut')
                    self.wfile.flush()
                    self.close_connection = True
                    return
                if self.path.startswith('/homeserver,homeserver-todo/json'):
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write((json.dumps(ntfy_message('b1', 'Sonarr is down', 5)) + '\n').encode())
                    self.wfile.flush()
                    time.sleep(30)
                    return
                self.send_response(404)
                self.end_headers()

            def send_json(self, value, code=200):
                body = json.dumps(value).encode()
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def send_lines(self, values):
                body = ''.join(json.dumps(value) + '\n' for value in values).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def fake_tools(folder):
    """A keyring holding Beszel's password and Backrest's login (FAKE_BESZEL_PASSWORD and
    FAKE_BACKREST_LOGIN override them, empty for none), and a notify-send that
    writes down what it was asked to show."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'secret-tool').write_text(f'''#!/bin/sh
case "$5" in
    beszel) password="${{FAKE_BESZEL_PASSWORD-{BESZEL_PASSWORD}}}" ;;
    backrest) password="${{FAKE_BACKREST_LOGIN-{BACKREST_LOGIN}}}" ;;
    *) exit 1 ;;
esac
[ -n "$password" ] || exit 1
printf '%s' "$password"
''')
    (folder / 'notify-send').write_text(f'#!/bin/sh\nprintf "%s|" "$@" >> "{folder}/notified"\necho >> "{folder}/notified"\n')
    for tool in ('secret-tool', 'notify-send'):
        (folder / tool).chmod(0o755)


def run(*args, env=None):
    found = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, timeout=30, env=env)
    return json.loads(found.stdout)


class HomeserverScriptTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeServer()
        self.addCleanup(self.fake.close)
        self.temp = Path(tempfile.mkdtemp(prefix='homeserver-bar-'))
        fake_tools(self.temp / 'bin')
        self.env = dict(os.environ, PATH=f'{self.temp / "bin"}:{os.environ["PATH"]}')

    def test_status_reads_each_checks_last_heartbeat(self):
        answer = run('status', self.fake.url, 'site')
        self.assertEqual(answer['state'], 'ok')
        self.assertEqual([(m['name'], m['state'] == 'down') for m in answer['monitors']],
                         [('Jellyfin', False), ('Sonarr', True), ('Vikunja', False)])
        self.assertEqual(answer['down'], 1)
        self.assertEqual(answer['monitors'][1]['message'], 'timeout')

    def kuma(self, checks, uptime=None):
        """The status command's checks by name, for a page with these: name -> beats."""
        self.fake.page = {'publicGroupList': [{'name': 'Server', 'monitorList': [{'id': at, 'name': name} for at, name in enumerate(checks, 1)]}]}
        self.fake.beats = {'heartbeatList': {str(at): found for at, found in enumerate(checks.values(), 1)}, 'uptimeList': uptime or {}}
        answer = run('status', self.fake.url, 'site', env=dict(self.env, TZ='America/New_York'))
        self.assertEqual(answer['state'], 'ok')
        return answer, {check['name']: check for check in answer['monitors']}

    def minutes_ago(self, now, ms):
        return round(now - ms / 1000) / 60

    def test_status_says_since_when_each_check_is_as_it_is(self):
        now = int(time.time())
        answer, checks = self.kuma({
            'down': beats(now, (80, 1, 'OK'), (2, 2, 'retrying'), (18, 0, 'timeout')),
            'always down': beats(now, (100, 0, 'timeout')),
            'retrying': beats(now, (97, 1, 'OK'), (3, 2, 'refused')),
            'serviced': beats(now, (90, 1, 'OK'), (10, 3, '')),
            'back': beats(now, (50, 1, 'OK'), (9, 0, 'timeout'), (41, 1, 'OK')),
            'new': []}, uptime={'1_24': 0.96})
        self.assertEqual({name: check['state'] for name, check in checks.items()}, {
            'down': 'down', 'always down': 'down', 'retrying': 'pending', 'serviced': 'maintenance', 'back': 'up', 'new': 'none'})
        self.assertEqual(answer['down'], 2, 'only what is down counts as down')
        # From the first try that got no answer, and whatever the zone of this computer
        self.assertAlmostEqual(self.minutes_ago(now, checks['down']['since']), 19, delta=0.1)
        self.assertEqual((checks['down']['message'], checks['down']['uptime'], checks['down']['whole']), ('timeout', 0.96, False))
        self.assertTrue(checks['always down']['whole'], 'down for as long as the history goes: it may be longer')
        self.assertAlmostEqual(self.minutes_ago(now, checks['always down']['since']), 99, delta=0.1)
        failed = checks['back']['lastDown']
        self.assertAlmostEqual((failed['to'] - failed['from']) / 60000, 9, delta=0.1)
        self.assertAlmostEqual(self.minutes_ago(now, failed['to']), 40, delta=0.1)
        self.assertIsNone(checks['down']['lastDown'], 'the one it is in is not its last')

    def test_a_time_with_no_beats_ends_what_they_establish(self):
        now = int(time.time())

        def before(minutes, *runs):  # The beats up to that many minutes ago
            return beats(now - minutes * 60, *runs)
        _, checks = self.kuma({
            'down': before(50, (50, 0, 'timeout')) + beats(now, (20, 0, 'timeout')),
            'up then down': before(50, (50, 1, 'OK')) + beats(now, (20, 0, 'timeout')),
            'unknown end': before(50, (40, 1, 'OK'), (10, 0, 'timeout')) + beats(now, (20, 1, 'OK')),
            'unknown start': before(50, (50, 1, 'OK')) + beats(now, (10, 0, 'timeout'), (10, 1, 'OK')),
            'a late beat': before(2, (50, 1, 'OK'), (48, 0, 'timeout')) + beats(now, (1, 0, 'timeout'))})
        for name in ('down', 'up then down'):
            self.assertAlmostEqual(self.minutes_ago(now, checks[name]['since']), 19, delta=0.1, msg=name)
            self.assertTrue(checks[name]['whole'], f'{name}: it may have been so in the gap too')
        self.assertIn('-' * 10, checks['down']['own'], 'as its strip says')
        for name, minutes, ago in (('unknown end', 9, 50), ('unknown start', 10, 9)):
            failed = checks[name]['lastDown']
            self.assertAlmostEqual((failed['to'] - failed['from']) / 60000, minutes, delta=0.1, msg=name)
            self.assertAlmostEqual(self.minutes_ago(now, failed['to']), ago, delta=0.1, msg=name)
            self.assertTrue(failed['whole'], name)
        self.assertAlmostEqual(self.minutes_ago(now, checks['a late beat']['since']), 49, delta=0.1)
        self.assertFalse(checks['a late beat']['whole'], 'one beat late is no gap')

    def test_a_check_with_no_beat_lately_is_old_and_not_up(self):
        now = int(time.time())
        answer, checks = self.kuma({
            'stopped': beats(now - 3 * 3600, (100, 1, 'OK')), 'stopped down': beats(now - 3 * 3600, (100, 0, 'timeout')),
            'slow': beats(now - 8 * 60, (100, 1, 'OK'), every=5), 'up': beats(now, (100, 1, 'OK'))})
        self.assertEqual({name: check['state'] for name, check in checks.items()},
                         {'stopped': 'old', 'stopped down': 'down', 'slow': 'up', 'up': 'up'})
        self.assertAlmostEqual(self.minutes_ago(now, checks['stopped']['since']), 180, delta=0.1)
        self.assertEqual({name: check['stopped'] for name, check in checks.items()},
                         {'stopped': True, 'stopped down': True, 'slow': False, 'up': False})
        self.assertEqual(checks['stopped']['strip'][-1], '-', "where it had no beat its strip doesn't say up")

    def test_a_check_in_two_groups_is_listed_once(self):
        now = int(time.time())
        check, other = {'id': 1, 'name': 'Jellyfin'}, {'id': 2, 'name': 'Jellyfin'}
        self.fake.page = {'publicGroupList': [{'name': 'Internal', 'monitorList': [check]}, {'name': 'Internal', 'monitorList': [check, other]}]}
        self.fake.beats = {'heartbeatList': {'1': beats(now, (5, 0, 'timeout')), '2': beats(now, (5, 1, 'OK'))}}
        answer = run('status', self.fake.url, 'site')
        self.assertEqual([(check['id'], check['state']) for check in answer['monitors']], [(1, 'down'), (2, 'up')])
        self.assertEqual(answer['down'], 1)

    def test_the_strips_cover_what_most_checks_have_and_a_slow_ones_own_goes_further(self):
        now = int(time.time())
        answer, checks = self.kuma({
            'one': beats(now, (50, 1, 'OK'), (1, 0, 'timeout'), (49, 1, 'OK')), 'two': beats(now, (100, 1, 'OK')),
            'three': beats(now, (100, 1, 'OK')), 'slow': beats(now, (50, 0, 'timeout'), (50, 1, 'OK'), every=5)})
        self.assertAlmostEqual((answer['to'] - answer['from']) / 60000, 99, delta=0.1)
        self.assertEqual({len(check[key]) for check in checks.values() for key in ('strip', 'own')}, {50})
        self.assertEqual(checks['one']['strip'].count('d'), 1, 'one beat of a hundred still shows')
        self.assertEqual(checks['two']['strip'], 'u' * 50)
        self.assertEqual(checks['slow']['strip'], 'u' * 50, 'its failure is older than the time shared')
        self.assertIn('d' * 20, checks['slow']['own'])
        self.assertAlmostEqual((answer['to'] - checks['slow']['from']) / 60000, 495, delta=0.1)
        self.assertEqual(answer['strip'], checks['one']['strip'], 'the worst of them all')

    def test_a_server_that_never_answers_says_so_without_hanging(self):
        silent = socket.socket()
        silent.bind(('127.0.0.1', 0))
        silent.listen()
        self.addCleanup(silent.close)
        started = time.monotonic()
        answer = run('status', f'http://127.0.0.1:{silent.getsockname()[1]}', 'site')
        self.assertEqual(answer['state'], 'unreachable')
        self.assertLess(time.monotonic() - started, 8)

    def beszel(self, identity='user@homeserver.local', system='', env=None):
        """The beszel command, a line at a time: next() reads one answer, refresh() asks for one now."""
        process = subprocess.Popen(['python3', str(SCRIPT), 'beszel', self.fake.url, identity, system, '600'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env or self.env)
        self.addCleanup(lambda: (process.stdin.close(), process.wait(timeout=5)))
        return process

    def test_beszel_reads_the_machine_logging_in_once(self):
        process = self.beszel(system='Homeserver')
        self.assertEqual(json.loads(process.stdout.readline()), dict(MACHINE, state='ok'))
        process.stdin.write('\n')
        process.stdin.flush()
        self.assertEqual(json.loads(process.stdout.readline())['cpu'], 19.15)
        # The token is kept for the next fetch: one login for both.
        self.assertEqual(self.fake.logins, 1)
        process.stdin.close()
        self.assertEqual(process.wait(timeout=5), 0)

    def test_beszel_logs_in_again_when_its_token_expires(self):
        self.fake.expires_after = 2
        process = self.beszel()
        self.assertEqual(json.loads(process.stdout.readline())['state'], 'ok')
        process.stdin.write('\n')
        process.stdin.flush()
        # Refused (401) on the second fetch, it logs in again and answers.
        self.assertEqual(json.loads(process.stdout.readline()), dict(MACHINE, state='ok'))
        self.assertEqual(self.fake.logins, 2)

    def ask(self, process, line):
        process.stdin.write(line + '\n')
        process.stdin.flush()
        return json.loads(process.stdout.readline())

    def test_beszel_gives_the_machines_last_day_when_asked(self):
        now = time.time()

        def record(ago, **stats):  # ago: in 20-minute steps
            return {'created': time.strftime('%Y-%m-%d %H:%M:%S.123Z', time.gmtime(now - 30 - ago * 1200)), 'stats': stats}
        self.fake.history = [record(80, cpu=99), record(71, cpu=5, mp=40, dp=90, t={'cpu': 60, 'nvme': 45}, la=[1.5, 1, 1]),
                             record(3, cpu=20, mp=50, dp=91, t={'cpu': 80}), record(0, cpu=30, mp=55, dp=92, la=[4, 3, 2])]
        process = self.beszel()
        self.assertNotIn('of', json.loads(process.stdout.readline()))
        self.assertFalse([path for path in self.fake.requests if '20m' in path], 'nothing of the day is read before it is asked for')
        answer = self.ask(process, 'history')
        self.assertEqual((answer['state'], answer['of'], len(answer['cpu'])), ('ok', 'history', 72))
        self.assertAlmostEqual((answer['to'] - answer['from']) / 3600000, 24, delta=0.01)
        self.assertEqual((answer['cpu'][0], answer['cpu'][-4:]), (5, [20, None, None, 30]), 'a time with no reading is a gap')
        self.assertNotIn(99, answer['cpu'], 'older than the day')
        self.assertEqual((answer['memory'][-1], answer['disk'][-1]), (55, 92))
        self.assertEqual((answer['temperature'][0], answer['temperature'][-1]), (60, None), 'the hottest sensor')
        self.assertEqual((answer['load'][0], answer['load'][-4], answer['load'][-1]), (1.5, None, 4))
        self.assertEqual(self.ask(process, '')['cpu'], 19.15, 'and the figures of now still come')
        self.assertEqual(self.fake.logins, 1)

    def test_the_last_day_logs_in_again_too_and_says_when_it_cant_be_read(self):
        self.fake.expires_after = 2
        process = self.beszel()
        process.stdout.readline()
        answer = self.ask(process, 'history')
        self.assertEqual((answer['state'], set(answer['cpu'])), ('ok', {None}), 'a machine with no history yet')
        self.assertEqual(self.fake.logins, 2)
        self.fake.close()
        answer = self.ask(process, 'history')
        self.assertEqual((answer['state'], answer['of']), ('unreachable', 'history'))

    def test_beszel_says_which_step_of_the_setup_is_missing(self):
        answer = json.loads(self.beszel(identity='').stdout.readline())
        self.assertEqual(answer['state'], 'not_configured')
        answer = json.loads(self.beszel(env=dict(self.env, FAKE_BESZEL_PASSWORD='')).stdout.readline())
        self.assertEqual((answer['state'], answer['error']), ('not_configured', 'no beszel token in the keyring'))
        answer = json.loads(self.beszel(env=dict(self.env, FAKE_BESZEL_PASSWORD='wrong')).stdout.readline())
        self.assertEqual((answer['state'], answer['error']), ('rejected', 'Beszel refused the login'))
        answer = json.loads(self.beszel(system='Desktop').stdout.readline())
        self.assertEqual((answer['state'], answer['error']), ('not_configured', 'Beszel has no system called Desktop'))
        # The password goes in the login's body, never in a URL.
        self.assertFalse([path for path in self.fake.requests if BESZEL_PASSWORD in path])

    def test_alerts_marks_the_last_days_messages_past_then_streams_new_ones(self):
        process = subprocess.Popen(['python3', str(SCRIPT), 'alerts', self.fake.url, 'homeserver,homeserver-todo'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        lines = [json.loads(process.stdout.readline()) for _ in range(4)]
        process.stdin.close()
        process.wait(timeout=5)
        # ntfy's open event says it's reachable again, clearing an earlier error.
        self.assertEqual(lines[0], {'state': 'ok'})
        self.assertEqual([(m['id'], m['past']) for m in lines[1:]], [('a1', True), ('a2', True), ('b1', False)])
        stream = [path for path in self.fake.requests if 'poll=1' not in path and '/json' in path]
        self.assertEqual(stream[0], '/homeserver,homeserver-todo/json?since=a2')


    def test_backrest_names_the_newest_failed_plan_before_newer_successes(self):
        answer = run('backrest', self.fake.url, env=self.env)
        # pictures' latest backup failed; appdata's older failure is behind its success, and the
        # cancelled, dry-run, pending and prune operations say nothing.
        self.assertEqual(answer, {'state': 'ok', 'last': {'plan': 'pictures', 'at': 180, 'ok': False,
                                                          'error': 'repository is locked'}})
        self.assertEqual(self.fake.backrest_bodies, [{'selector': {}, 'lastN': 500}])

    def test_backrest_gives_the_newest_backup_when_every_plan_succeeded(self):
        self.fake.operations = [op for op in OPERATIONS if op['planId'] != 'pictures']
        self.assertEqual(run('backrest', self.fake.url, env=self.env)['last'],
                         {'plan': 'archive', 'at': 250, 'ok': True, 'error': ''})
        self.fake.operations = []
        self.assertEqual(run('backrest', self.fake.url, env=self.env), {'state': 'ok', 'last': None})

    def test_backrest_without_a_login_or_with_a_wrong_one(self):
        answer = run('backrest', self.fake.url, env=dict(self.env, FAKE_BACKREST_LOGIN=''))
        self.assertEqual(answer, {'state': 'not_configured', 'error': 'no backrest token in the keyring'})
        self.assertEqual(run('backrest', self.fake.url, env=dict(self.env, FAKE_BACKREST_LOGIN='a:b'))['state'], 'rejected')

    def test_alerts_passes_on_what_ntfy_clears_or_deletes_from_as_far_back_as_asked(self):
        process = subprocess.Popen(['python3', str(SCRIPT), 'alerts', self.fake.url, 'alerts,todo,pet', '48'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.wait, 5)
        self.addCleanup(process.stdin.close)
        lines = [json.loads(process.stdout.readline()) for _ in range(14)]
        self.assertEqual([line.get('id') or line.get('cleared') or line.get('state') for line in lines],
                         ['ok', 't1', 'p1', 't2', 'f1', 'task-1', 'old', 'h1', 't2b', 'p1', 'f1b', 'm1', 't3', 'h2'])
        self.assertEqual(lines[5], {'cleared': 'task-1', 'topic': 'todo'})
        self.assertEqual([(line['sequence'], line['past']) for line in (lines[1], lines[2], lines[8])],
                         [('task-1', True), ('p1', True), ('task-2', False)], 'a message without a sequence id is its own')
        self.assertEqual(lines[12]['click'], 'https://tasks.example/3')
        self.assertTrue(any('since=48h' in path for path in self.fake.requests), self.fake.requests)

    def test_alerts_passes_on_a_messages_view_and_http_buttons(self):
        process = subprocess.Popen(['python3', str(SCRIPT), 'alerts', self.fake.url, 'alerts,todo,pet'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.wait, 5)
        self.addCleanup(process.stdin.close)
        lines = [json.loads(process.stdout.readline()) for _ in range(13)]
        self.assertEqual(lines[12]['id'], 't3')
        # A broadcast is for Android's apps and a view of anything but a web page isn't for the card, so neither is
        # passed on; the card needs no button id.
        self.assertEqual(lines[12]['actions'], [
            {'action': 'http', 'label': 'Paid', 'url': 'https://ntfy.example/todo', 'method': 'PUT', 'headers': {'X-Tags': 'done'},
             'body': 'paid', 'clear': True},
            {'action': 'view', 'label': 'Open', 'url': 'https://tasks.example/3'}])
        self.assertEqual(lines[1]['actions'], [])

    def action(self, **fields):
        return json.dumps(dict({'action': 'http', 'label': 'Paid', 'url': self.fake.url + '/todo'}, **fields))

    def test_ntfy_action_sends_its_method_headers_and_body_only_to_the_ntfy_server(self):
        self.assertEqual(run('ntfy-action', self.fake.url, self.action(method='put', body='paid', headers={'X-Tags': 'done'})),
                         {'state': 'ok'})
        self.assertEqual(run('ntfy-action', self.fake.url + '/', self.action()), {'state': 'ok'})
        self.assertEqual(self.fake.writes, [('PUT', '/todo', {'X-Tags': 'done'}, 'paid'), ('POST', '/todo', {}, '')],
                         'POST with an empty body by default, as ntfy has it')
        host, port = self.fake.url.rsplit(':', 1)
        for url in ('https://elsewhere.example/todo', f'{host}:{int(port) + 1}/todo', self.fake.url.replace('http:', 'https:') + '/todo'):
            answer = run('ntfy-action', self.fake.url, self.action(url=url))
            self.assertEqual(answer['state'], 'refused', url)
        self.assertEqual(run('ntfy-action', self.fake.url, self.action(action='view'))['state'], 'refused')
        self.assertEqual(run('ntfy-action', self.fake.url, 'not json')['state'], 'refused')
        self.assertEqual(len(self.fake.writes), 2, 'a refused one sends nothing')

    def test_ntfy_action_keeps_to_the_ntfy_server_whatever_its_headers_or_a_redirect_say(self):
        answer = run('ntfy-action', self.fake.url, self.action(headers={
            'host': 'backrest.example', 'X-Tags': 'done', 'Title': 'Paid', 'Authorization': 'Bearer elsewhere',
            'Cookie': 'session=1', 'X-Forwarded-For': '10.0.0.1'}))
        self.assertEqual(answer, {'state': 'ok'})
        self.assertEqual(self.fake.writes, [('POST', '/todo', {'X-Tags': 'done', 'Title': 'Paid'}, '')],
                         "ntfy's own headers only: its own Host, no login, no proxy's")
        other = FakeServer()
        self.addCleanup(other.close)
        self.fake.redirect_to = other.url + '/todo'
        answer = run('ntfy-action', self.fake.url, self.action(url=self.fake.url + '/moved/x'))
        self.assertEqual(answer, {'state': 'unreachable', 'error': 'the server answered 307'})
        self.assertEqual((len(self.fake.writes), other.writes), (2, []), 'the redirect is not followed')

    def test_ntfy_action_keeps_under_the_ntfy_servers_path(self):
        base = self.fake.url + '/ntfy'
        for url in (self.fake.url + '/other/todo', self.fake.url + '/ntfyx/todo', self.fake.url + '/todo'):
            self.assertEqual(run('ntfy-action', base, self.action(url=url))['state'], 'refused', url)
        self.assertEqual(self.fake.writes, [])
        self.assertEqual(run('ntfy-action', base + '/', self.action(url=base + '/todo')), {'state': 'ok'})
        self.assertEqual([write[1] for write in self.fake.writes], ['/ntfy/todo'])

    def test_a_write_ntfy_took_counts_whatever_its_answer_says(self):
        self.assertEqual(run('ntfy-action', self.fake.url, self.action(url=self.fake.url + '/plain/x')), {'state': 'ok'})

    def test_a_write_ntfy_refuses_says_it_wants_a_token(self):
        answer = run('ntfy-action', self.fake.url, self.action(url=self.fake.url + '/locked/x'))
        self.assertEqual(answer, {'state': 'rejected',
                                  'error': "the server refused it (403): ntfy wants an access token, which the shell doesn't send"})
        self.assertEqual(run('ntfy-clear', self.fake.url, 'locked', 'task-2')['state'], 'rejected')

    def test_ntfy_clear_marks_the_message_read_by_its_sequence_id(self):
        self.assertEqual(run('ntfy-clear', self.fake.url, 'todo', 'task-2'), {'state': 'ok'})
        for topic, sequence in (('todo', 'a/b?c'), ('todo', '../x'), ('to do', 'task-2'), ('todo', '')):
            self.assertEqual(run('ntfy-clear', self.fake.url, topic, sequence)['state'], 'refused', (topic, sequence))
        self.assertEqual([write[:2] for write in self.fake.writes], [('PUT', '/todo/task-2/clear')], 'only an id ntfy gives is sent')

    def test_backrest_backup_starts_the_plan_with_backrests_login(self):
        self.assertEqual(run('backrest-backup', self.fake.url, 'pictures', env=self.env), {'state': 'ok'})
        login = 'Basic ' + base64.b64encode(BACKREST_LOGIN.encode()).decode()
        self.assertEqual(self.fake.writes, [('POST', '/v1.Backrest/Backup', {'Authorization': login}, '{"value": "pictures"}')])
        answer = run('backrest-backup', self.fake.url, 'pictures', env=dict(self.env, FAKE_BACKREST_LOGIN=''))
        self.assertEqual(answer, {'state': 'not_configured', 'error': 'no backrest token in the keyring'})
        self.assertEqual(len(self.fake.writes), 1, 'without its login nothing is sent')

    def test_backrest_backup_that_runs_past_the_answers_time_has_started(self):
        started = time.monotonic()
        self.assertEqual(run('backrest-backup', self.fake.url, 'slow', env=self.env), {'state': 'ok'})
        self.assertLess(time.monotonic() - started, 6)
        self.assertEqual(run('backrest-backup', self.fake.url, 'missing', env=self.env),
                         {'state': 'unreachable', 'error': 'Backrest answered 404'})
        closed = socket.socket()
        closed.bind(('127.0.0.1', 0))
        self.addCleanup(closed.close)  # Bound, not listening: the connection is refused, so nothing was sent
        answer = run('backrest-backup', f'http://127.0.0.1:{closed.getsockname()[1]}', 'pictures', env=self.env)
        self.assertEqual(answer['state'], 'unreachable')

    def test_site_reads_the_newest_deploy_ci_and_the_agents_at_work(self):
        answer = run('site', self.fake.url + '/status.json')
        self.assertEqual(answer['state'], 'ok')
        self.assertEqual({key: answer[key] for key in ('ci', 'agents')}, {'ci': 'busy', 'agents': 3})
        self.assertEqual((answer['deploy']['name'], answer['deploy']['ok']), ('site', False))
        self.assertAlmostEqual(answer['deploy']['at'] / 1000, time.time() - 2 * 3600, delta=60)

    def test_site_leaves_out_what_the_file_leaves_out_and_says_when_it_cant_be_read(self):
        self.fake.site = {'v': 1, 'deploys': {'server': {'state': 'pending'}}}
        self.assertEqual(run('site', self.fake.url + '/status.json'), {'deploy': None, 'ci': None, 'agents': None, 'state': 'ok'})
        for path in ('/broken.json', '/missing.json'):
            self.assertEqual(run('site', self.fake.url + path)['state'], 'unreachable', path)

    def test_alerts_outlives_a_stream_cut_mid_message(self):
        self.fake.close()
        self.fake = FakeServer(drop_stream=True)
        process = subprocess.Popen(['python3', str(SCRIPT), 'alerts', self.fake.url, 'homeserver,homeserver-todo'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        lines = [json.loads(process.stdout.readline()) for _ in range(4)]
        self.assertEqual(lines[3]['state'], 'unreachable')
        self.assertIsNone(process.poll())
        process.stdin.close()
        process.wait(timeout=5)


HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.services
import QtQuick
import Quickshell

// Singletons start on first use, so the service is touched at once and read once everything has come in.
ShellRoot {
    id: harnessRoot
    readonly property bool started: Homeserver.enabled || true
    property int waited: 0
    property real refreshed: 0

    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            const arrived = Homeserver.monitors.length > 0 && harnessRoot.refreshed > 0
                && Homeserver.machineLoad.updatedAt > harnessRoot.refreshed && Homeserver.alerts.length >= 3;
            // Asked again: the script answers at once from its stdin.
            if (Homeserver.machineLoad.has && harnessRoot.refreshed === 0) {
                harnessRoot.refreshed = Homeserver.machineLoad.updatedAt;
                Homeserver.refreshMachine();
            }
            if (!arrived && harnessRoot.waited < 15000)
                return;
            console.log("TEST load ok: " + Homeserver.enabled);
            console.log("TEST monitors: " + Homeserver.monitors.map(m => m.name + (m.state === "down" ? "-" : "+")).join(" "));
            console.log("TEST down: " + Homeserver.down);
            console.log("TEST machine: " + Homeserver.machineLoad.status + " " + (Homeserver.machine?.name ?? "") + " " + (Homeserver.machine?.temperature ?? ""));
            console.log("TEST refreshed: " + (Homeserver.machineLoad.updatedAt > harnessRoot.refreshed));
            console.log("TEST alerts: " + Homeserver.alerts.map(a => a.id).join(" "));
            stop();
            Homeserver.receiveMachine(JSON.stringify({state: "unreachable", error: "Beszel is unreachable"}));
            Qt.callLater(() => {
                console.log("TEST stale machine: " + JSON.stringify([Homeserver.machine?.temperature, Homeserver.machineLoad.error, Homeserver.machineLoad.stale]));
                Qt.quit();
            });
        }
    }
}
'''

class HomeserverServiceTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml',)

    def setUp(self):
        self.fake = FakeServer()
        self.addCleanup(self.fake.close)
        self.tools = Path(tempfile.mkdtemp(prefix='homeserver-bin-'))
        fake_tools(self.tools)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{self.tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.CONFIG = {'bar': {'homeserver': {
            'enable': True, 'statusUrl': self.fake.url, 'ntfyUrl': self.fake.url,
            'ntfyTopics': ['homeserver', 'homeserver-todo'], 'beszelUrl': self.fake.url,
            'beszel': {'identity': 'user@homeserver.local', 'system': 'Homeserver'}}}}
        super().setUp()
        self.stub_bar_popups()

    def test_the_service_reads_the_checks_the_machine_and_notifies_only_new_alerts(self):
        values = self.run_harness()
        self.assertEqual(values['monitors'], 'Jellyfin+ Sonarr- Vikunja+')
        self.assertEqual(values['down'], '1')
        self.assertEqual(values['machine'], 'ready Homeserver 81')
        self.assertEqual(values['refreshed'], 'true')
        self.assertEqual(values['alerts'], 'b1 a2 a1')
        self.assertEqual(json.loads(values['stale machine']), [81, 'Beszel is unreachable', True],
                         'an unreachable Beszel keeps the last known figures and says why')
        notified = (self.tools / 'notified').read_text().splitlines()
        self.assertEqual(notified, ['-a|Homeserver|-u|critical|--|Sonarr is down|body of Sonarr is down|'])


HISTORY_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    HomeserverPopup {
        id: card
        active: false
        hoverTarget: Item {}
    }
    property int waited: 0
    property int step: 0
    property real read: 0
    function when(done) { // The next step, once this one is
        if (!done && harnessRoot.waited < 15000)
            return false;
        harnessRoot.step += 1;
        harnessRoot.read = Homeserver.machineLoad.updatedAt;
        return true;
    }
    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            const again = Homeserver.machineLoad.updatedAt > harnessRoot.read;
            const history = Homeserver.historyLoad;
            if (harnessRoot.step === 0 && harnessRoot.when(again)) {
                console.log("TEST closed: " + history.status);
                Homeserver.refreshMachine();
            } else if (harnessRoot.step === 1 && harnessRoot.when(again)) {
                card.active = true;
            } else if (harnessRoot.step === 2 && harnessRoot.when(history.has)) {
                console.log("TEST opened: " + JSON.stringify([history.status, history.value?.cpu.filter(value => value !== null)]));
                card.active = false;
                card.active = true; // Opened again at once, what it holds is new
                Homeserver.refreshMachine();
            } else if (harnessRoot.step === 3 && harnessRoot.when(again)) {
                Homeserver.receiveMachine(JSON.stringify({ of: "history", state: "unreachable", error: "Beszel is unreachable" }));
                console.log("TEST failed: " + JSON.stringify([history.status, history.stale, history.value?.cpu.length, Homeserver.machineLoad.status]));
                card.active = false;
                Homeserver.refreshMachine();
            } else if (harnessRoot.step === 4 && harnessRoot.when(again)) {
                console.log("TEST status: " + JSON.stringify([Homeserver.statusLoad.status, Homeserver.monitors.length, Homeserver.offlineText]));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class HomeserverHistoryTest(HomeserverServiceTest):
    """The machine's last day, read only while the card is open, and a status page whose answer can't be read."""
    SHELL = HISTORY_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'LeftSidebar.qml', 'Vikunja.qml', 'HomeAssistant.qml')
    test_the_service_reads_the_checks_the_machine_and_notifies_only_new_alerts = None

    def test_the_last_day_is_read_only_while_the_card_is_open(self):
        self.fake.history = [{'created': time.strftime('%Y-%m-%d %H:%M:%S.000Z', time.gmtime(time.time() - 60)), 'stats': {'cpu': 42}}]
        self.fake.page = []  # Not a status page's answer
        values = self.run_harness()
        self.assertEqual(values['closed'], 'idle')
        self.assertEqual(json.loads(values['opened']), ['ready', [42]])
        asked = ['20m' if '20m' in path else '1m' for path in self.fake.requests if '/system_stats/' in path]
        self.assertEqual(asked, ['1m', '1m', '20m', '1m', '1m'])
        self.assertEqual(json.loads(values['failed']), ['error', True, 72, 'ready'], 'it keeps the day it had, as old, and the figures')
        self.assertEqual(json.loads(values['status']), ['error', 0, 'Kuma offline'], 'an answer it cannot read is a failure, not an empty page')


NEEDS_YOU_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    readonly property bool started: Homeserver.enabled || true
    property int waited: 0

    StepTimer {
        interval: 100
        running: true
        onFired: {
            harnessRoot.waited += interval;
            if (Homeserver.alerts.length < 2 && harnessRoot.waited < 15000)
                return;
            console.log("TEST load ok: " + Homeserver.enabled);
            console.log("TEST needs you: " + JSON.stringify(Homeserver.needsYou.map(item => [item.id, item.topic, item.title])));
            console.log("TEST alerts: " + Homeserver.alerts.map(a => a.id).join(" "));
            Qt.quit();
        }
    }
}
'''


class HomeserverNeedsYouTest(ShellHarnessTest):
    """Needs you from a fake ntfy stream, through the script."""
    SHELL = NEEDS_YOU_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml',)

    def setUp(self):
        self.fake = FakeServer()
        self.addCleanup(self.fake.close)
        self.tools = Path(tempfile.mkdtemp(prefix='homeserver-bin-'))
        fake_tools(self.tools)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{self.tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.CONFIG = {'bar': {'homeserver': {'enable': True, 'ntfyUrl': self.fake.url, 'ntfyTopics': ['alerts'],
                                              'needsYouTopics': ['todo', 'pet'], 'needsYouHours': 24}}}
        super().setUp()
        self.stub_bar_popups()

    def test_needs_you_keeps_what_ntfy_hasnt_cleared_and_only_alerts_notify(self):
        values = self.run_harness()
        self.assertEqual(json.loads(values['needs you']), [['t3', 'todo', 'Pay the bill'], ['t2b', 'todo', 'Renew the domain today']],
                         'cleared, deleted, replaced, quiet and too old ones are gone, newest first')
        self.assertEqual(values['alerts'], 'h2 h1')
        notified = (self.tools / 'notified').read_text().splitlines()
        self.assertEqual(notified, ['-a|Homeserver|-u|critical|--|Disk is filling up|about Disk is filling up|'])


if __name__ == '__main__':
    unittest.main()
