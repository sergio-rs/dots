#!/usr/bin/env python3
"""The Docs tab's reads from Paperless-ngx in library.py, against a fake Paperless and keyring: `document-list` pages
every document newest added first and filters by type and correspondent, `document-page` gives one document's details
and its text, `document-open` downloads its PDF into the cache and hands it to xdg-open (or, where a browser is
the default for PDFs, to a PDF reader), and
`document-save` downloads its original into a folder without overwriting. They only read, with the token in a header
alone. Nothing reaches a real Paperless, keyring or desktop.

Run with: python3 tests/run.py library_document_reads
"""
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.parse
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE
from test_library_documents import CONTOSO, CORRESPONDENTS, HIDDEN, HOME, INBOX, INVOICE, NORTHWIND, POLICY, TAGS, TOKEN, TYPES
from test_library_documents import Paperless as InboxPaperless

SCRIPT = SOURCE / 'scripts/homeserver/library.py'
XDG_OPEN = '''#!/bin/sh
printf '%s\\n' "$*" >> "LOG"
'''


class Paperless(InboxPaperless):
    """The inbox's fake, with what the tab reads too: pages and filters of the documents, one document whole, its files."""

    def __init__(self, **options):
        super().__init__(**options)
        for item in self.documents:
            item.update(page_count=item['id'] % 3 + 1, original_file_name=f'scan-{item["id"]}.jpg',
                        archived_file_name=f'Document {item["id"]}.pdf')
        self.documents[0]['content'] = '\n\n  First line  \nSecond line\n' + '\n'.join(f'Line {n}' for n in range(3, 40))
        self.documents[2]['archived_file_name'] = None  # Paperless made no PDF of it

    def __call__(self, method, path, headers, body):
        url = urllib.parse.urlsplit(path)
        query = dict(urllib.parse.parse_qsl(url.query))
        parts = url.path.strip('/').split('/')
        if self.refuse or headers.get('Authorization') != f'Token {TOKEN}':
            return super().__call__(method, path, headers, body)
        if url.path in ('/api/correspondents/', '/api/document_types/', '/api/tags/') and 'id__in' not in query:
            self.queries.append((url.path, query))
            field = {'/api/correspondents/': 'correspondent', '/api/document_types/': 'document_type'}.get(url.path)
            if field is None:
                return super().__call__(method, path, headers, body)
            names = CORRESPONDENTS if field == 'correspondent' else TYPES
            counts = {id: sum(item[field] == id for item in self.documents) for id in names}
            return 200, listed([{'id': id, 'name': name, 'document_count': counts[id]} for id, name in names.items()], query)
        if url.path == '/api/tags/':
            self.queries.append((url.path, query))
            asked = {int(id) for id in query['id__in'].split(',')}
            return 200, listed([tag for tag in self.tags if tag['id'] in asked], query)
        if len(parts) >= 3 and parts[:2] == ['api', 'documents'] and parts[2].isdigit():
            item = next((item for item in self.documents if item['id'] == int(parts[2])), None)
            if item is None:
                return 404, {'detail': 'No Document matches the given query.'}
            if parts[3:] == ['download']:
                original = query.get('original') == 'true'
                kind = 'image/jpeg' if original or not item['archived_file_name'] else 'application/pdf'
                return 200, f'{"original" if original else "pdf"} of {item["id"]}'.encode(), kind
            if parts[3:] == []:
                self.queries.append((url.path, query))
                whole = dict(item)
                if 'fields' in query:
                    whole = {key: item[key] for key in query['fields'].split(',')}
                return 200, whole
        if url.path == '/api/documents/':
            found = self.documents
            for key, field in (('document_type__id', 'document_type'), ('correspondent__id', 'correspondent')):
                if key in query:
                    found = [item for item in found if item[field] == int(query[key])]
            self.queries.append((url.path, query))
            found = sorted(found, key=lambda item: item['added'], reverse=True)
            if 'fields' in query:
                found = [{key: item[key] for key in query['fields'].split(',')} for item in found]
            return 200, listed(found, query)
        return super().__call__(method, path, headers, body)


def listed(items, query):
    """A page as Paperless answers one: its page_size from its page'th."""
    size, number = int(query.get('page_size', 25)), int(query.get('page', 1))
    shown = items[(number - 1) * size:number * size]
    return {'count': len(items), 'next': 'more' if number * size < len(items) else None, 'previous': None, 'results': shown}


class LibraryDocumentReadsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='library-document-reads-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.secrets = self.home / 'secrets'
        install_secret_tool(self.home / 'bin', self.secrets)
        (self.secrets / 'paperless').write_text(TOKEN)
        self.opened = self.home / 'opened.log'
        xdg_open = self.home / 'bin/xdg-open'
        xdg_open.write_text(XDG_OPEN.replace('LOG', str(self.opened)))
        xdg_open.chmod(0o755)
        self.cache = self.home / 'cache/quickshell/media/library'

        self.pdfs_open_in('reader.desktop', 'Office;Viewer;')

    def pdfs_open_in(self, entry, categories):
        """The desktop's default app for PDFs, and the reader installed beside it"""
        apps = self.home / 'share/applications'
        apps.mkdir(parents=True, exist_ok=True)
        (apps / entry).write_text(f'[Desktop Entry]\nName=App\nCategories={categories}\n')
        for name, script in (('xdg-mime', f'#!/bin/sh\necho {entry}\n'), ('papers', XDG_OPEN.replace('$*', 'papers $*').replace('LOG', str(self.opened)))):
            (self.home / 'bin' / name).write_text(script)
            (self.home / 'bin' / name).chmod(0o755)

    def opened_with(self):
        for _ in range(50):
            if self.opened.exists() and self.opened.read_text().endswith('\n'):
                break
            time.sleep(0.1)
        return self.opened.read_text().splitlines()

    def run_script(self, *args):
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'),
                   XDG_DATA_HOME=str(self.home / 'share'), XDG_DATA_DIRS=str(self.home / 'none'))
        result = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def server(self, fake=None):
        self.fake = fake or Paperless()
        server = JsonServer(self.fake)
        self.addCleanup(server.close)
        return server

    def test_a_page_of_every_document_newest_added_first_with_the_filters_to_pick(self):
        server = self.server()
        first = self.run_script('document-list', server.url + '/', '1', '', '')
        self.assertEqual(first['state'], 'ok', first)
        self.assertEqual([item['id'] for item in first['documents']], list(range(15, 0, -1)), 'all fifteen fit one page')
        self.assertEqual((first['count'], first['more']), (15, False))
        nine = next(item for item in first['documents'] if item['id'] == 9)
        self.assertEqual(nine, {'id': 9, 'title': 'Document 9', 'correspondent': 'Contoso Insurance', 'type': 'Póliza',
                                'created': '2026-11-09', 'added': '2026-12-09T10:00:00.000000+01:00', 'cover': nine['cover'],
                                'url': f'{server.url}/documents/9/details'})
        self.assertEqual(Path(nine['cover']).read_bytes(), b'first page of 9')
        self.assertEqual(next(item for item in first['documents'] if item['id'] == 14)['correspondent'], '', 'one this token may not see')
        self.assertEqual(first['types'], [{'id': INVOICE, 'name': 'Factura', 'count': 1}, {'id': POLICY, 'name': 'Póliza', 'count': 1}])
        self.assertEqual(first['correspondents'], [{'id': CONTOSO, 'name': 'Contoso Insurance', 'count': 1},
                                                   {'id': NORTHWIND, 'name': 'Northwind Energy', 'count': 2}], 'by name')
        self.assertNotIn(HIDDEN, [item['id'] for item in first['correspondents']])

    def test_pages_follow_on(self):
        fake = Paperless()
        fake.documents += [dict(fake.documents[0], id=id, added=f'2026-10-{id - 15:02d}T10:00:00+01:00') for id in range(16, 46)]
        server = self.server(fake)
        first = self.run_script('document-list', server.url, '1', '', '')
        second = self.run_script('document-list', server.url, '2', '', '')
        self.assertEqual((len(first['documents']), first['more'], first['count']), (25, True, 45))
        self.assertEqual((len(second['documents']), second['more']), (20, False))
        self.assertFalse({item['id'] for item in first['documents']} & {item['id'] for item in second['documents']})
        asked = [query for path, query in fake.queries if path == '/api/documents/']
        self.assertEqual([(query['page'], query['ordering'], query['page_size']) for query in asked], [('1', '-added', '25'), ('2', '-added', '25')])
        self.assertNotIn('content', asked[0]['fields'], 'never the whole text of a page of them')

    def test_a_type_and_a_correspondent_filter_the_list(self):
        server = self.server()
        by_type = self.run_script('document-list', server.url, '1', str(POLICY), '')
        self.assertEqual(([item['id'] for item in by_type['documents']], by_type['count']), ([9], 1))
        from_northwind = self.run_script('document-list', server.url, '1', '', str(NORTHWIND))
        self.assertEqual([item['id'] for item in from_northwind['documents']], [5, 2])
        both = self.run_script('document-list', server.url, '1', str(INVOICE), str(NORTHWIND))
        self.assertEqual([item['id'] for item in both['documents']], [2])
        self.assertEqual(len(both['types']), 2, 'every type to pick, whatever the filter')

    def test_one_documents_page(self):
        server = self.server()
        nine = self.run_script('document-page', server.url, '9')['document']
        self.assertEqual({key: value for key, value in nine.items() if key != 'cover'}, {
            'id': 9, 'title': 'Document 9', 'correspondent': 'Contoso Insurance', 'type': 'Póliza', 'created': '2026-11-09',
            'added': '2026-12-09T10:00:00.000000+01:00', 'pages': 1, 'tags': ['Inbox', 'Hogar'], 'inbox': True,
            'typeId': POLICY, 'correspondentId': CONTOSO, 'tagIds': [INBOX, HOME], 'canChange': True,
            'fileName': 'scan-9.jpg', 'url': f'{server.url}/documents/9/details',
            'text': ('The whole text of it. ' * 200).strip(), 'textCut': False})
        self.assertEqual(Path(nine['cover']).read_bytes(), b'first page of 9')
        self.fake.documents[0]['user_can_change'] = False
        first = self.run_script('document-page', server.url, '1')['document']
        self.assertEqual((first['typeId'], first['correspondentId'], first['canChange']), (None, None, False))
        self.assertEqual(first['text'].splitlines(), ['First line  ', 'Second line', *(f'Line {n}' for n in range(3, 40))], 'every line, as it is')
        self.assertEqual((first['tags'], first['inbox'], first['correspondent']), ([], False, ''))
        self.assertEqual(self.run_script('document-page', server.url, '99')['state'], 'unreachable')

    def test_a_text_past_any_reading_is_cut_and_says_so(self):
        fake = Paperless()
        fake.documents[0]['content'], fake.documents[1]['content'], fake.documents[2]['content'] = 'x' * 300_000, 'y' * 300_001, None
        server = self.server(fake)
        whole, cut, none = (self.run_script('document-page', server.url, id)['document'] for id in '123')
        self.assertEqual([(len(page['text']), page['textCut']) for page in (whole, cut, none)], [(300_000, False), (300_000, True), (0, False)])

    def test_the_names_of_a_document_are_asked_for_at_once(self):
        fake, together, alone = Paperless(), threading.Barrier(3), []

        def answer(method, path, headers, body):
            if 'id__in' in path:
                try:
                    together.wait(2)
                except threading.BrokenBarrierError:
                    alone.append(path)
            return fake(method, path, headers, body)
        document = self.run_script('document-page', self.server(answer).url, '9')['document']
        self.assertEqual([document['tags'], document['correspondent'], document['type'], alone], [['Inbox', 'Hogar'], 'Contoso Insurance', 'Póliza', []])

    def test_open_downloads_the_pdf_into_the_cache_and_hands_it_to_the_default_viewer(self):
        server = self.server()
        answer = self.run_script('document-open', server.url, '9')
        self.assertEqual(answer['state'], 'ok', answer)
        path = Path(answer['path'])
        self.assertTrue(path.is_relative_to(self.cache))
        self.assertEqual((path.name, path.read_bytes()), ('9-Document_9.pdf', b'pdf of 9'))
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700, "the user's alone")
        self.assertEqual(self.opened_with(), [str(path)])
        downloads = [path for _, path, _, _ in server.requests if '/download/' in path]
        self.assertEqual(downloads, ['/api/documents/9/download/'], "Paperless's PDF, not the original scan")
        unarchived = Path(self.run_script('document-open', server.url, '3')['path'])
        self.assertEqual(unarchived.name, '3-scan-3.jpg', 'its original where Paperless made no PDF')

    def test_a_pdf_opens_in_a_reader_where_a_browser_is_its_default(self):
        self.pdfs_open_in('browser.desktop', 'Network;WebBrowser')
        path = self.run_script('document-open', self.server().url, '9')['path']
        self.assertEqual(self.opened_with(), [f'papers {path}'])

    def test_a_scan_with_no_pdf_opens_in_its_own_default(self):
        self.pdfs_open_in('browser.desktop', 'Network;WebBrowser;')
        path = self.run_script('document-open', self.server().url, '3')['path']
        self.assertEqual(self.opened_with(), [path])

    def test_save_downloads_the_original_without_overwriting(self):
        server = self.server()
        folder = self.home / 'Downloads'
        first = Path(self.run_script('document-save', server.url, '9', str(folder))['path'])
        second = Path(self.run_script('document-save', server.url, '9', str(folder))['path'])
        self.assertEqual((first, first.read_bytes()), (folder / 'scan-9.jpg', b'original of 9'))
        self.assertEqual(second, folder / 'scan-9 (1).jpg')
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ['scan-9 (1).jpg', 'scan-9.jpg'], 'nothing half written left')
        self.assertFalse(self.opened.exists(), 'saving opens nothing')

    def test_they_only_read_with_the_token_in_a_header(self):
        server = self.server()
        for args in (('document-list', '1', '', ''), ('document-page', '9'), ('document-save', '9', str(self.home / 'd'))):
            self.assertEqual(self.run_script(args[0], server.url, *args[1:])['state'], 'ok')
        self.assertEqual({method for method, *_ in server.requests}, {'GET'})
        self.assertEqual({headers['Authorization'] for _, _, headers, _ in server.requests}, {f'Token {TOKEN}'})
        self.assertTrue(all(TOKEN not in path for _, path, _, _ in server.requests))

    def test_states(self):
        server = self.server(Paperless(refuse=True))
        for args in (('document-list', '1', '', ''), ('document-page', '9'), ('document-open', '9')):
            self.assertEqual(self.run_script(args[0], server.url, *args[1:])['state'], 'rejected', args)
        self.assertFalse(self.opened.exists())
        (self.secrets / 'paperless').unlink()
        self.assertEqual(self.run_script('document-list', server.url, '1', '', '')['state'], 'not_configured')
        self.assertEqual(self.run_script('document-page', '', '9')['state'], 'not_configured', 'no address')
        server.close()
        (self.secrets / 'paperless').write_text(TOKEN)
        self.assertEqual(self.run_script('document-list', server.url, '1', '', '')['state'], 'unreachable')

    def test_ids_that_are_not_numbers_are_refused_before_anything_is_asked(self):
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}')
        for args in (('document-list', 'x', '0', '', ''), ('document-list', 'x', '1', 'a', ''), ('document-page', 'x', '../9'),
                     ('document-save', 'x', '9/../1', str(self.home))):
            result = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)
            self.assertNotEqual(result.returncode, 0, args)
            self.assertEqual(result.stdout, '', args)


if __name__ == '__main__':
    unittest.main()
