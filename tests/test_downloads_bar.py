#!/usr/bin/env python3
"""The Now popup's downloads: scripts/homeserver/homeserver.py downloads against fake Sonarr, Radarr and
Decypharr and a fake keyring, then the Downloads service in isolated, offscreen Quickshell
(tests/shell_harness.py). Nothing reaches the real servers or the keyring.
Run with: python3 tests/run.py downloads
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from urllib.parse import parse_qs, urlsplit

from bar_fakes import install_secret_tool
from shell_harness import ShellHarnessTest, SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/homeserver.py'
SONARR_KEY, RADARR_KEY, DECYPHARR_LOGIN = 'sonarr-test-key', 'radarr-test-key', 'user:debrid-test-password'


def episode(download_id, number, **record):
    return dict({'id': 100 + number, 'downloadId': download_id, 'seasonNumber': 2, 'series': {'title': 'Severance'},
                 'episode': {'seasonNumber': 2, 'episodeNumber': number}, 'title': 'Severance.S02.2160p',
                 'status': 'downloading', 'trackedDownloadStatus': 'ok', 'trackedDownloadState': 'downloading',
                 'size': 1000, 'sizeleft': 1000, 'timeleft': '00:10:00'}, **record)


# Sonarr lists a season pack once per episode: the two ABC records are one download.
SONARR = {'records': [episode('ABC', 1), episode('ABC', 2),
                      episode('DEF', 5, sizeleft=250, timeleft='1.02:03:04'),
                      episode('GHI', 6, status='completed', trackedDownloadStatus='warning', trackedDownloadState='importBlocked',
                              sizeleft=0, timeleft='00:00:00'),
                      episode('JKL', 7, status='failed', trackedDownloadStatus='error', trackedDownloadState='failedPending',
                              timeleft=None)]}
RADARR = {'records': [{'id': 7, 'downloadId': 'MNO', 'movie': {'title': 'Dune', 'year': 2021}, 'title': 'Dune.2021.2160p',
                       'status': 'queued', 'trackedDownloadStatus': 'ok', 'trackedDownloadState': 'downloading',
                       'size': 0, 'sizeleft': 0, 'timeleft': None}]}
# Decypharr is the arrs' download client: its ABC is Sonarr's pack again; XYZ was added to it by hand.
TORRENTS = {'torrents': [{'info_hash': 'abc', 'name': 'Severance.S02.2160p', 'progress': 0.5, 'speed': 10, 'bytes': 1000},
                         {'info_hash': 'xyz', 'name': 'Big.Buck.Bunny.2008', 'progress': 0.25, 'speed': 100, 'bytes': 1000}]}


class FakeServers:
    """Sonarr at /sonarr, Radarr at /radarr and Decypharr at /debrid, as their APIs answer: the arrs take
    X-Api-Key; Decypharr's API takes the session cookie its login form sets."""

    def __init__(self):
        self.requests = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def send(self, status, value=None, headers=()):
                data = json.dumps(value).encode() if value is not None else b''
                self.send_response(status)
                for name, header in headers:
                    self.send_header(name, header)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                url = urlsplit(self.path)
                fake.requests.append(('GET', self.path, dict(self.headers)))
                for prefix, key, answer in (('/sonarr/', SONARR_KEY, SONARR), ('/radarr/', RADARR_KEY, RADARR)):
                    if url.path == prefix + 'api/v3/queue':
                        return self.send(200, answer) if self.headers.get('X-Api-Key') == key else self.send(401, {})
                if url.path == '/debrid/api/torrents':
                    if self.headers.get('Cookie') != 'auth-session=signed-in':
                        return self.send(401, {'error': 'Authentication required'})
                    if parse_qs(url.query).get('state') != ['downloading']:
                        return self.send(400, {})
                    return self.send(200, TORRENTS)
                self.send(404, {})

            def do_DELETE(self):
                body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
                fake.requests.append(('DELETE', self.path, dict(self.headers), json.loads(body or b'null')))
                for prefix, key in (('/sonarr/', SONARR_KEY), ('/radarr/', RADARR_KEY)):
                    if urlsplit(self.path).path == prefix + 'api/v3/queue/bulk':
                        return self.send(200, {}) if self.headers.get('X-Api-Key') == key else self.send(401, {})
                self.send(404, {})

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
                fake.requests.append(('POST', self.path, dict(self.headers)))
                if self.path != '/debrid/login':
                    return self.send(404, {})
                credentials = json.loads(body)
                if f"{credentials['username']}:{credentials['password']}" != DECYPHARR_LOGIN:
                    return self.send(401)
                self.send(303, headers=[('Location', '/debrid/'), ('Set-Cookie', 'auth-session=signed-in; Path=/')])

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class Fixture:
    def make(self, secrets):
        self.fake = FakeServers()
        self.addCleanup(self.fake.close)
        self.temp = Path(tempfile.mkdtemp(prefix='downloads-bar-'))
        install_secret_tool(self.temp / 'bin', self.temp / 'secrets')
        for account, value in secrets.items():
            (self.temp / 'secrets' / account).write_text(value)
        return f'{self.temp / "bin"}:{os.environ["PATH"]}'


class DownloadsScriptTest(Fixture, unittest.TestCase):
    def run_script(self, secrets):
        env = dict(os.environ, PATH=self.make(secrets))
        args = ['downloads', f'{self.fake.url}/sonarr', f'{self.fake.url}/radarr/', f'{self.fake.url}/debrid']
        found = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(found.stdout.count('\n'), 1, found.stdout + found.stderr)  # One JSON line
        for secret in secrets.values():
            self.assertNotIn(secret, found.stdout + found.stderr)
        return json.loads(found.stdout)

    def test_each_download_once_with_its_progress_eta_and_state_failures_first(self):
        answer = self.run_script({'sonarr': SONARR_KEY, 'radarr': RADARR_KEY, 'decypharr': DECYPHARR_LOGIN})
        self.assertEqual(answer['state'], 'ok')
        self.assertEqual({name: source['state'] for name, source in answer['sources'].items()},
                         {'sonarr': 'ok', 'radarr': 'ok', 'decypharr': 'ok'})
        self.assertEqual(answer['items'], [
            {'title': 'Severance · S02E07', 'source': 'sonarr', 'progress': 0.0, 'eta': None, 'state': 'failed', 'ids': [107]},
            {'title': 'Severance · S02E06', 'source': 'sonarr', 'progress': 1.0, 'eta': 0, 'state': 'warning', 'ids': [106]},
            {'title': 'Severance · S02', 'source': 'sonarr', 'progress': 0.0, 'eta': 600, 'state': 'downloading', 'ids': [101, 102]},
            {'title': 'Severance · S02E05', 'source': 'sonarr', 'progress': 0.75, 'eta': 93784, 'state': 'downloading', 'ids': [105]},
            {'title': 'Big.Buck.Bunny.2008', 'source': 'decypharr', 'progress': 0.25, 'eta': 8, 'state': 'downloading'},
            {'title': 'Dune (2021)', 'source': 'radarr', 'progress': 0.0, 'eta': None, 'state': 'queued', 'ids': [7]},
        ])
        # The keys went in headers, never in a URL.
        queues = [request for request in self.fake.requests if request[1].startswith(('/sonarr', '/radarr'))]
        self.assertEqual([request[2].get('X-Api-Key') for request in queues], [SONARR_KEY, RADARR_KEY])
        self.assertFalse(any(SONARR_KEY in request[1] or RADARR_KEY in request[1] for request in self.fake.requests))

    def test_a_failed_download_is_tried_again_or_removed(self):
        env = dict(os.environ, PATH=self.make({'sonarr': SONARR_KEY, 'radarr': RADARR_KEY}))

        def run(*args):
            found = subprocess.run(['python3', str(SCRIPT), 'download', *args], capture_output=True, text=True, env=env, timeout=30)
            self.assertNotIn(SONARR_KEY, found.stdout + found.stderr)
            return json.loads(found.stdout)

        self.assertEqual(run(f'{self.fake.url}/sonarr', 'sonarr', 'retry', '101,102')['state'], 'ok')
        self.assertEqual(run(f'{self.fake.url}/radarr/', 'radarr', 'remove', '7')['state'], 'ok')
        deletes = [(urlsplit(path).path, parse_qs(urlsplit(path).query), body) for method, path, _, *rest in self.fake.requests
                   if method == 'DELETE' for body in rest]
        self.assertEqual(deletes, [
            ('/sonarr/api/v3/queue/bulk', {'removeFromClient': ['true'], 'blocklist': ['true'], 'skipRedownload': ['false']}, {'ids': [101, 102]}),
            ('/radarr/api/v3/queue/bulk', {'removeFromClient': ['true'], 'blocklist': ['false'], 'skipRedownload': ['true']}, {'ids': [7]}),
        ], 'trying again blocks that copy and looks for another; removing only drops it')
        (self.temp / 'secrets' / 'radarr').unlink()
        self.assertEqual(run(f'{self.fake.url}/radarr', 'radarr', 'remove', '7')['state'], 'not_configured')

    def test_a_source_without_a_token_is_not_configured_alone(self):
        answer = self.run_script({'sonarr': SONARR_KEY})
        self.assertEqual({name: source['state'] for name, source in answer['sources'].items()},
                         {'sonarr': 'ok', 'radarr': 'not_configured', 'decypharr': 'not_configured'})
        self.assertEqual({item['source'] for item in answer['items']}, {'sonarr'})
        # Nothing was asked of a source without its token.
        self.assertFalse(any(request[1].startswith(('/radarr', '/debrid')) for request in self.fake.requests))

    def test_a_refused_login_is_rejected_for_that_source_only(self):
        answer = self.run_script({'sonarr': 'wrong-key', 'radarr': RADARR_KEY, 'decypharr': 'user:wrong'})
        self.assertEqual({name: source['state'] for name, source in answer['sources'].items()},
                         {'sonarr': 'rejected', 'radarr': 'ok', 'decypharr': 'rejected'})
        self.assertEqual([(item['title'], item['source']) for item in answer['items']], [('Dune (2021)', 'radarr')])

    def test_without_sonarr_decypharr_lists_its_pack_itself(self):
        answer = self.run_script({'radarr': RADARR_KEY, 'decypharr': DECYPHARR_LOGIN})
        self.assertEqual([(item['title'], item['source']) for item in answer['items']],
                         [('Severance.S02.2160p', 'decypharr'), ('Big.Buck.Bunny.2008', 'decypharr'), ('Dune (2021)', 'radarr')])

    def test_a_server_off_the_tailnet_is_unreachable_without_hanging(self):
        env = dict(os.environ, PATH=self.make({'sonarr': SONARR_KEY, 'radarr': RADARR_KEY, 'decypharr': DECYPHARR_LOGIN}))
        found = subprocess.run(['python3', str(SCRIPT), 'downloads', 'http://127.0.0.1:9/', 'http://127.0.0.1:9/',
                                'http://127.0.0.1:9/'], capture_output=True, text=True, env=env, timeout=30)
        answer = json.loads(found.stdout)
        self.assertEqual({source['state'] for source in answer['sources'].values()}, {'unreachable'})
        self.assertEqual(answer['items'], [])


SERVICE_HARNESS = '''//@ pragma UseQApplication
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    StepTimer {
        interval: 200
        running: Config.ready
        property int ticks: 0
        onFired: {
            if (Downloads.state === "" && ++ticks < 100)
                return;
            console.log("TEST items: " + JSON.stringify(Downloads.items.map(item => [item.title, item.state])));
            console.log("TEST sources: " + JSON.stringify(Object.keys(Downloads.sources).sort().map(name => [name, Downloads.sources[name].state])));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class DownloadsServiceTest(Fixture, ShellHarnessTest):
    SHELL = SERVICE_HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Downloads.qml',)

    def setUp(self):
        path = os.environ['PATH']
        os.environ['PATH'] = self.make({'sonarr': SONARR_KEY, 'decypharr': DECYPHARR_LOGIN})
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.CONFIG = {'bar': {'downloads': {'enable': True, 'sonarrUrl': f'{self.fake.url}/sonarr',
                                             'radarrUrl': f'{self.fake.url}/radarr', 'decypharrUrl': f'{self.fake.url}/debrid'}}}
        super().setUp()

    def test_the_service_lists_the_downloads_and_each_sources_state(self):
        values = self.run_harness()
        self.assertEqual(json.loads(values['items']), [
            ['Severance · S02E07', 'failed'], ['Severance · S02E06', 'warning'], ['Severance · S02', 'downloading'],
            ['Severance · S02E05', 'downloading'], ['Big.Buck.Bunny.2008', 'downloading']])
        self.assertEqual(json.loads(values['sources']), [['decypharr', 'ok'], ['radarr', 'not_configured'], ['sonarr', 'ok']])


if __name__ == '__main__':
    unittest.main()
