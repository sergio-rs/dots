#!/usr/bin/env python3
"""Documents' fetcher, `library.py documents`, against a fake Paperless-ngx and keyring: what it prints, which API
version it asks for (and how it gets by on a server that refuses it), where it caches the thumbnails and keeps its
answer, and that the token goes in its header alone. Nothing reaches a real Paperless, keyring or desktop.

Run with: python3 tests/run.py library_documents
"""
import json
import os
import subprocess
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/library.py'
TOKEN = 'paperless-test-token'
INBOX, OTHER_INBOX, HOME = 3, 7, 1
NORTHWIND, CONTOSO, HIDDEN = 4, 9, 12  # HIDDEN: a correspondent this token may not see
INVOICE, POLICY = 2, 5
# Tags as Paperless lists them: its tags can't be filtered by inbox, so every tag comes
TAGS = [{'id': HOME, 'name': 'Hogar', 'is_inbox_tag': False}, {'id': OTHER_INBOX, 'name': 'Escaneado', 'is_inbox_tag': True},
        {'id': INBOX, 'name': 'Inbox', 'is_inbox_tag': True}]
CORRESPONDENTS = {NORTHWIND: 'Northwind Energy', CONTOSO: 'Contoso Insurance'}
TYPES = {INVOICE: 'Factura', POLICY: 'Póliza'}


def document(id, tags=(), correspondent=None, kind=None):
    """Document id was added on day id of December; its creation date is a day earlier."""
    return {'id': id, 'title': f'Document {id}', 'correspondent': correspondent, 'document_type': kind, 'tags': list(tags),
            'created': f'2026-11-{id:02d}', 'added': f'2026-12-{id:02d}T10:00:00.000000+01:00',
            'modified': f'2026-12-{id:02d}T10:05:00.000000+01:00', 'content': 'The whole text of it. ' * 200, 'user_can_change': True}


DOCUMENTS = [document(id) for id in range(1, 16)]
DOCUMENTS[1] = document(2, [INBOX], NORTHWIND, INVOICE)
DOCUMENTS[8] = document(9, [INBOX, HOME], CONTOSO, POLICY)
DOCUMENTS[13] = document(14, [INBOX], HIDDEN)
DOCUMENTS[4] = document(5, [OTHER_INBOX], NORTHWIND)  # In the other inbox only


class Paperless:
    def __init__(self, refuse=False, versions=('9', '10'), tags=TAGS, sign_in=False):
        self.refuse = refuse
        self.sign_in = sign_in  # A sign-in page in front of it, answering 200 with HTML for the thumbnails
        self.versions = versions  # The API versions it serves; with none asked for, its default (an older one's datetime "created")
        self.tags = tags
        self.documents = [dict(item) for item in DOCUMENTS]
        self.queries = []  # (path, query) of each list asked for

    def __call__(self, method, path, headers, body):
        accept = headers.get('Accept', '')
        version = dict(part.strip().split('=', 1) for part in accept.split(';')[1:] if '=' in part).get('version')
        if version and version not in self.versions:
            return 406, {'detail': f'Invalid version in "Accept" header. Supported versions are {", ".join(self.versions)}.'}
        if self.refuse or headers.get('Authorization') != f'Token {TOKEN}':
            return 401, {'detail': 'Invalid token.'}
        url = urllib.parse.urlsplit(path)
        query = dict(urllib.parse.parse_qsl(url.query))
        if url.path.startswith('/api/documents/') and url.path.endswith('/thumb/'):
            if self.sign_in:
                return 200, b'<html>Sign in</html>', 'text/html'
            return 200, f'first page of {url.path.split("/")[3]}'.encode(), 'image/webp'
        self.queries.append((url.path, query))
        if url.path == '/api/tags/':
            return 200, page(self.tags, query)
        if url.path in ('/api/correspondents/', '/api/document_types/'):
            names = CORRESPONDENTS if url.path == '/api/correspondents/' else TYPES
            asked = [int(id) for id in query['id__in'].split(',')]
            return 200, page([{'id': id, 'name': names[id]} for id in asked if id in names], query)
        if url.path == '/api/documents/':
            inbox = {tag['id'] for tag in self.tags if tag['is_inbox_tag']}
            found = [item for item in self.documents if query.get('is_in_inbox') != 'true' or inbox & set(item['tags'])]
            if query.get('ordering') == '-added':
                found.sort(key=lambda item: item['added'], reverse=True)
            if not version:
                found = [dict(item, created=item['created'] + 'T00:00:00+01:00') for item in found]
            if 'fields' in query:
                found = [{key: item[key] for key in query['fields'].split(',')} for item in found]
            return 200, page(found, query)
        return 404, {'detail': 'Not found.'}


def page(items, query):
    size = int(query.get('page_size', 25))
    return {'count': len(items), 'next': 'more' if len(items) > size else None, 'previous': None, 'results': items[:size]}


class LibraryDocumentsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='library-documents-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.secrets = self.home / 'secrets'
        install_secret_tool(self.home / 'bin', self.secrets)
        (self.secrets / 'paperless').write_text(TOKEN)
        self.cache = self.home / 'cache/quickshell/media/library'

    def run_script(self, *args):
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'))
        result = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def server(self, fake):
        server = JsonServer(fake)
        self.addCleanup(server.close)
        return server

    def thumbnails(self, server):
        return [path for _, path, _, _ in server.requests if path.endswith('/thumb/')]

    def test_the_inbox_and_the_latest_newest_added_first(self):
        server = self.server(Paperless())
        answer = self.run_script('documents', server.url + '/')
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertEqual(answer['inboxTags'], [INBOX, OTHER_INBOX], 'every inbox tag')
        self.assertEqual([item['id'] for item in answer['waiting']], [14, 9, 5, 2], 'those with any inbox tag')
        self.assertEqual(answer['waitingCount'], 4)
        self.assertEqual([item['id'] for item in answer['latest']], list(range(15, 3, -1)), 'a page of twelve')
        self.assertEqual(answer['count'], 15, 'all there are')
        self.assertEqual(answer['waiting'][1], {
            'id': 9, 'title': 'Document 9', 'correspondent': 'Contoso Insurance', 'type': 'Póliza', 'created': '2026-11-09',
            'added': '2026-12-09T10:00:00.000000+01:00', 'cover': answer['waiting'][1]['cover'],
            'url': f'{server.url}/documents/9/details'})
        self.assertEqual(Path(answer['waiting'][1]['cover']).read_bytes(), b'first page of 9')
        self.assertTrue(Path(answer['waiting'][1]['cover']).is_relative_to(self.cache), 'in the cache')
        self.assertEqual((answer['waiting'][0]['correspondent'], answer['waiting'][0]['type']), ('', ''),
                         "a correspondent this token may not see, and no type")
        self.assertEqual((answer['latest'][-2]['id'], answer['latest'][-2]['correspondent']), (5, 'Northwind Energy'))

    def test_names_are_asked_for_only_the_ones_shown(self):
        fake = Paperless()
        self.run_script('documents', self.server(fake).url)
        asked = {path: query['id__in'] for path, query in fake.queries if 'id__in' in query}
        self.assertEqual(asked, {'/api/correspondents/': f'{NORTHWIND},{CONTOSO},{HIDDEN}', '/api/document_types/': f'{INVOICE},{POLICY}'})

    def test_every_request_asks_for_version_9_with_the_token_in_its_header(self):
        server = self.server(Paperless())
        self.assertEqual(self.run_script('documents', server.url)['state'], 'ok')
        self.assertEqual({(headers['Authorization'], headers['Accept']) for _, _, headers, _ in server.requests},
                         {(f'Token {TOKEN}', 'application/json; version=9')})
        self.assertTrue(all(TOKEN not in path for _, path, _, _ in server.requests), 'never in a URL')
        self.assertEqual({method for method, *_ in server.requests}, {'GET'}, 'it only reads')

    def test_a_server_that_serves_no_version_9_is_asked_once_more_with_none(self):
        server = self.server(Paperless(versions=('7', '8')))
        answer = self.run_script('documents', server.url)
        self.assertEqual(answer['state'], 'ok', answer)
        accepts = [headers['Accept'] for _, _, headers, _ in server.requests]
        self.assertEqual(accepts[0], 'application/json; version=9')
        self.assertEqual(set(accepts[1:]), {'application/json'}, 'refused once, then its own default for the rest')
        self.assertEqual(answer['waiting'][1]['created'], '2026-11-09', 'its "created" a datetime, read as the date')
        self.assertTrue(Path(answer['waiting'][1]['cover']).is_file())

    def test_with_no_inbox_tag_nothing_waits(self):
        fake = Paperless(tags=[TAGS[0]])
        answer = self.run_script('documents', self.server(fake).url)
        self.assertEqual((answer['inboxTags'], answer['waiting'], answer['waitingCount']), ([], [], 0))
        self.assertEqual(len(answer['latest']), 12)
        self.assertFalse([query for _, query in fake.queries if 'is_in_inbox' in query])

    def test_a_page_that_is_no_picture_is_no_cover(self):
        answer = self.run_script('documents', self.server(Paperless(sign_in=True)).url)
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertEqual({item['cover'] for item in answer['waiting'] + answer['latest']}, {''})

    def test_a_thumbnail_is_fetched_once_until_its_document_changes(self):
        fake = Paperless()
        server = self.server(fake)
        first = self.run_script('documents', server.url)
        self.assertEqual(len(self.thumbnails(server)), 13, 'one each, though 9 and 14 are in both lists')
        self.run_script('documents', server.url)
        self.assertEqual(len(self.thumbnails(server)), 13, 'a cached thumbnail is never fetched again')
        fake.documents[8]['modified'] = '2026-12-20T09:00:00.000000+01:00'
        again = self.run_script('documents', server.url)
        self.assertEqual(self.thumbnails(server)[13:], ['/api/documents/9/thumb/'])
        self.assertNotEqual(again['waiting'][1]['cover'], first['waiting'][1]['cover'])

    def test_the_last_good_answer_is_kept_for_the_next_start(self):
        server = self.server(Paperless())
        answer = self.run_script('documents', server.url)
        kept = self.cache / 'documents.json'
        self.assertAlmostEqual(json.loads(kept.read_text())['at'] / 1000, time.time(), delta=60, msg='with when it was kept')
        self.assertEqual(json.loads(kept.read_text()), answer | {'at': mock.ANY})
        server.close()
        self.assertEqual(self.run_script('documents', server.url)['state'], 'unreachable')
        self.assertEqual(json.loads(kept.read_text()), answer | {'at': mock.ANY}, 'a failure leaves the last good answer')

    def test_states(self):
        server = self.server(Paperless(refuse=True))
        self.assertEqual(self.run_script('documents', server.url)['state'], 'rejected')
        self.assertFalse((self.cache / 'documents.json').exists(), 'kept only when good')
        (self.secrets / 'paperless').unlink()
        self.assertEqual(self.run_script('documents', server.url)['state'], 'not_configured')
        self.assertEqual(self.run_script('documents', '')['state'], 'not_configured', 'no address')


if __name__ == '__main__':
    unittest.main()
