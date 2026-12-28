#!/usr/bin/env python3
"""Documents' search and its writes, `library.py document-search`, `document-reviewed`, `document-add` and
`document-edit` (with `document-choices`, what an edit picks from), against a fake Paperless-ngx and keyring: the
search's documents with their highlights in plain text, Reviewed taking every inbox tag off and keeping the rest, a file
followed through its task to added or refused, an edit writing only what it names over what Paperless has by then, its
new names made once, each way Paperless says no with nothing written, and a refused token or a server that is gone.
Nothing reaches a real Paperless, keyring or desktop.

Run with: python3 tests/run.py document_writes
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
import urllib.request
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE
from test_library_documents import (CONTOSO, CORRESPONDENTS, HOME, INBOX, INVOICE, NORTHWIND, OTHER_INBOX, POLICY, TOKEN,
                                    TYPES, Paperless)

SCRIPT = SOURCE / 'scripts/homeserver/library.py'
sys.path.insert(0, str(SCRIPT.parent))
from homeserver import OwnOrigin  # noqa: E402

TASK = '0b0c7c1e-6c1f-4a51-9d3e-2c1a1f6f5e10'
DUPLICATE = 'Not consuming factura.pdf: It is a duplicate of Factura de la luz (#9).'


class Writable(Paperless):
    """The fake Paperless, with its full-text search, a document's tags written with PATCH, and files taken in, each
    task going PENDING, STARTED and then to how it ends (ending), one step per ask."""

    def __init__(self, ending=('SUCCESS', 'Success. New document id 42 created', 42), refuse_file=None, **kwargs):
        super().__init__(**kwargs)
        self.ending = ending
        self.refuse_file = refuse_file  # Paperless's 400 for the file itself
        self.task_asks = 0
        self.names = {'/api/correspondents/': dict(CORRESPONDENTS), '/api/document_types/': dict(TYPES)}
        self.edits = []  # Each PATCH's body
        self.made = []  # (path, body) of each name made
        self.refuse_edit = None  # What a PATCH answers in place of writing: (status, body)
        self.refuse_name = None  # What it answers to a new name in place of making it: (status, body)
        self.on_name = None  # Called as a new name is made
        self.lose_edit = None  # A PATCH answers 502: "written", or "refused" with nothing written, or "silent", nothing read after
        self.keep_tags = False  # A PATCH answers 200 with the tags as they were
        self.omit_tags = False  # A PATCH answers 200 without the tags
        self.names_fail = False  # The names stop answering once the edit is written
        self.blips = 0  # Task asks to answer 502 first, as a proxy whose server didn't answer in time
        self.uploads = []  # (file name, bytes) of each file taken

    def __call__(self, method, path, headers, body):
        if self.refuse or headers.get('Authorization') != f'Token {TOKEN}':
            return 401, {'detail': 'Invalid token.'}
        url = urllib.parse.urlsplit(path)
        query = dict(urllib.parse.parse_qsl(url.query))
        if url.path == '/api/documents/' and 'query' in query:
            self.queries.append((url.path, query))
            words = query['query'].casefold()
            found = [item for item in self.documents if words in item['content'].casefold() or words in item['title'].casefold()]
            return 200, {'count': len(found), 'next': None, 'previous': None, 'results': [
                dict(item, content=item['content'][:300], __search_hit__={
                    'score': 1, 'rank': rank, 'highlights': f'Importe &amp; <span class="match">{query["query"]}</span>\n  de noviembre'})
                for rank, item in enumerate(found)]}
        document = re.fullmatch(r'/api/documents/(\d+)/', url.path)
        if document:
            item = next((item for item in self.documents if item['id'] == int(document[1])), None)
            if item is None:
                return 404, {'detail': 'No Document matches the given query.'}
            if method == 'PATCH':
                self.edits.append(json.loads(body))
                if self.refuse_edit:
                    return self.refuse_edit
                if self.lose_edit != 'refused':
                    item.update({key: value for key, value in self.edits[-1].items() if key != 'tags' or not self.keep_tags})
                if self.lose_edit:
                    return 502, {'detail': 'Bad gateway'}
            if self.lose_edit == 'silent' and self.edits:
                return 502, {'detail': 'Bad gateway'}
            return 200, {key: item[key] for key in query.get('fields', ','.join(item)).split(',')
                         if not (method == 'PATCH' and self.omit_tags and key == 'tags')}
        names = {**self.names, '/api/tags/': {tag['id']: tag['name'] for tag in self.tags}}.get(url.path)
        if names is not None and method == 'POST':
            asked = json.loads(body)
            if self.refuse_name:
                return self.refuse_name
            if asked['name'] in names.values():
                return 400, {'error': 'Object violates owner / name unique constraint'}
            self.made.append((url.path, asked))
            if self.on_name:
                self.on_name()
            id = 100 + len(self.made)
            if url.path == '/api/tags/':
                self.tags = [*self.tags, {'id': id, 'name': asked['name'], 'is_inbox_tag': False}]
            else:
                names[id] = asked['name']
            return 201, {'id': id, 'name': asked['name']}
        if names is not None and self.names_fail and self.edits:
            return 502, {'detail': 'Bad gateway'}
        if names is not None:
            inbox = {tag['id'] for tag in self.tags if tag['is_inbox_tag']}
            asked = [{'id': id, 'name': name, 'document_count': 1, 'is_inbox_tag': id in inbox} for id, name in names.items()
                     if query.get('name__iexact', name).casefold() == name.casefold() and str(id) in query.get('id__in', str(id)).split(',')]
            return 200, {'count': len(asked), 'next': None, 'previous': None, 'results': asked}
        if url.path == '/api/documents/post_document/':
            name, data = upload(headers['Content-Type'], body)
            if self.refuse_file:
                return 400, {'document': [self.refuse_file]}
            self.uploads.append((name, data))
            return 200, TASK
        if url.path == '/api/tasks/':
            if query.get('task_id') != TASK:
                return 200, []
            if self.blips:
                self.blips -= 1
                return 502, {'detail': 'Bad gateway'}
            self.task_asks += 1
            status, result, id = (('PENDING', None, None), ('STARTED', None, None), self.ending)[min(self.task_asks, 3) - 1]
            return 200, [{'id': 1, 'task_id': TASK, 'task_file_name': 'factura.pdf', 'type': 'file', 'status': status,
                          'result': result, 'acknowledged': False, 'related_document': id}]
        return super().__call__(method, path, headers, body)


def upload(kind, body):
    """The file name and bytes of a multipart upload's "document" field."""
    boundary = kind.split('boundary=')[1].encode()
    part = body.split(b'--' + boundary)[1]
    head, _, data = part.partition(b'\r\n\r\n')
    name = re.search(rb'name="document"; filename="((?:[^"\\]|\\.)*)"', head)[1].decode().replace('\\"', '"')
    return name, data[:-2]


class LibraryDocumentWritesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='library-document-writes-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.secrets = self.home / 'secrets'
        install_secret_tool(self.home / 'bin', self.secrets)
        (self.secrets / 'paperless').write_text(TOKEN)

    def library(self, *args, stdin=''):
        """library.py with the fake keyring first on its PATH, never the desktop's."""
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', XDG_CACHE_HOME=str(self.home / 'cache'))
        result = subprocess.run(['python3', str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30, input=stdin)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)
        return result

    def run_script(self, *args, stdin=''):
        """Every line it printed, the answer last."""
        return [json.loads(line) for line in self.library(*args, stdin=stdin).stdout.splitlines()]

    def server(self, fake):
        server = JsonServer(fake)
        self.addCleanup(server.close)
        return server

    def a_file(self, name='factura "nov".pdf'):
        path = self.home / name
        path.write_bytes(b'%PDF-1.7 the bill')
        return path

    def test_a_search_answers_documents_with_their_highlights_in_plain_text(self):
        server = self.server(Writable())
        [answer] = self.run_script('document-search', server.url, 'Document 9')
        self.assertEqual(answer['state'], 'ok', answer)
        self.assertEqual((answer['query'], answer['count']), ('Document 9', 1))
        self.assertEqual(answer['documents'], [{
            'id': 9, 'title': 'Document 9', 'correspondent': 'Contoso Insurance', 'type': 'Póliza', 'created': '2026-11-09',
            'added': '2026-12-09T10:00:00.000000+01:00', 'cover': answer['documents'][0]['cover'],
            'url': f'{server.url}/documents/9/details', 'highlights': 'Importe & Document 9 de noviembre'}])
        self.assertEqual(Path(answer['documents'][0]['cover']).read_bytes(), b'first page of 9')

    def test_a_search_asks_paperless_for_the_words_as_they_are(self):
        fake = Writable()
        self.run_script('document-search', self.server(fake).url, 'luz & "gas"')
        self.assertEqual([query.get('query') for path, query in fake.queries if path == '/api/documents/'], ['luz & "gas"'])

    def test_a_search_with_nothing_found(self):
        [answer] = self.run_script('document-search', self.server(Writable()).url, 'nothing like it')
        self.assertEqual((answer['state'], answer['documents'], answer['count']), ('ok', [], 0))

    def test_reviewed_takes_every_inbox_tag_off_and_keeps_the_others(self):
        fake = Writable()
        fake.documents[8]['tags'] = [INBOX, HOME, OTHER_INBOX]
        server = self.server(fake)
        [answer] = self.run_script('document-reviewed', server.url, '9')
        self.assertEqual(answer, {'state': 'ok', 'error': ''})
        self.assertEqual(fake.documents[8]['tags'], [HOME])
        self.assertEqual([(method, path) for method, path, *_ in server.requests if method != 'GET'], [('PATCH', '/api/documents/9/')])
        self.assertEqual({fake.documents[i]['tags'][0] for i in (1, 13)}, {INBOX}, 'the others left in the inbox')

    def test_reviewed_asks_only_for_a_document_id(self):
        server = self.server(Writable())
        result = self.library('document-reviewed', server.url, '9/../1')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((result.stdout, server.requests), ('', []))

    def edit(self, fake, id, **changes):
        [answer] = self.run_script('document-edit', self.server(fake).url, str(id), stdin=json.dumps(changes))
        return answer

    def test_the_choices_are_every_type_company_and_tag(self):
        server = self.server(Writable())
        [answer] = self.run_script('document-choices', server.url)
        self.assertEqual(answer, {'state': 'ok', 'error': '',
                                  'type': [{'id': INVOICE, 'name': 'Factura'}, {'id': POLICY, 'name': 'Póliza'}],
                                  'correspondent': [{'id': NORTHWIND, 'name': 'Northwind Energy'}, {'id': CONTOSO, 'name': 'Contoso Insurance'}],
                                  'tags': [{'id': HOME, 'name': 'Hogar'}, {'id': OTHER_INBOX, 'name': 'Escaneado'}, {'id': INBOX, 'name': 'Inbox'}]})
        self.assertEqual({method for method, *_ in server.requests}, {'GET'})

    def test_an_edit_writes_only_the_fields_it_names_and_answers_the_document_as_it_is_now(self):
        fake = Writable()
        fake.documents[8]['title'] = 'Changed in Paperless meanwhile'
        answer = self.edit(fake, 9, type=INVOICE)
        self.assertEqual(fake.edits, [{'document_type': INVOICE}])
        document = answer['document']
        self.assertEqual({key: document[key] for key in ('id', 'title', 'type', 'typeId', 'correspondent', 'correspondentId', 'tags', 'tagIds', 'inbox', 'canChange')},
                         {'id': 9, 'title': 'Changed in Paperless meanwhile', 'type': 'Factura', 'typeId': INVOICE, 'correspondent': 'Contoso Insurance',
                          'correspondentId': CONTOSO, 'tags': ['Inbox', 'Hogar'], 'tagIds': [INBOX, HOME], 'inbox': True, 'canChange': True})
        self.assertEqual(self.edit(fake, 9, title='Póliza 2027', correspondent=None)['document']['correspondent'], '')
        self.assertEqual(fake.edits[1:], [{'title': 'Póliza 2027', 'correspondent': None}])

    def test_an_edit_of_the_tags_leaves_the_ones_put_on_or_taken_off_meanwhile(self):
        fake = Writable()
        fake.tags = [*fake.tags, *({'id': id, 'name': f'Tag {id}', 'is_inbox_tag': False} for id in (20, 21, 22))]
        fake.documents[8]['tags'] = [20, HOME]  # Inbox was taken off and 20 put on since the shell read it
        self.edit(fake, 9, addTags=[21, HOME], removeTags=[INBOX, 22])
        self.assertEqual(fake.edits, [{'tags': [20, HOME, 21]}])

    def test_a_tag_both_put_on_and_taken_off_is_refused(self):
        for tag in (HOME, {'name': 'Hogar'}):  # Its number, or its name
            fake = Writable()
            self.assertEqual(self.edit(fake, 9, addTags=[tag], removeTags=[HOME]),
                             {'state': 'refused', 'error': "The same tag can't be put on and taken off at once.", 'field': 'tags'})
            self.assertEqual(fake.edits, [])

    def test_a_tag_still_there_once_written_isnt_said_to_be_off(self):
        fake = Writable()
        fake.keep_tags = True
        answer = self.edit(fake, 9, removeTags=[HOME])
        self.assertEqual((answer['state'], 'document' in answer, len(fake.edits)), ('unknown', False, 1))

    def test_an_answer_without_the_tags_only_leaves_a_removal_unknown(self):
        fake = Writable()
        fake.omit_tags = True
        self.assertEqual(self.edit(fake, 9, title='Otra')['state'], 'ok')
        self.assertEqual(self.edit(fake, 9, removeTags=[HOME])['state'], 'unknown')

    def test_a_tag_already_off_can_be_taken_off(self):
        fake = Writable()
        self.assertEqual(self.edit(fake, 9, removeTags=[OTHER_INBOX])['state'], 'ok')
        self.assertEqual(fake.documents[8]['tags'], [INBOX, HOME])

    def test_tags_changed_while_a_new_name_is_made_are_kept(self):
        fake = Writable()
        fake.tags = [*fake.tags, {'id': 20, 'name': 'Tag 20', 'is_inbox_tag': False}]
        fake.documents[8]['tags'] = [HOME, INBOX]
        fake.on_name = lambda: fake.documents[8].update(tags=[INBOX, 20])
        answer = self.edit(fake, 9, addTags=[{'name': 'Coche'}])
        self.assertEqual(fake.documents[8]['tags'], [INBOX, 20, 101])
        self.assertEqual(answer['document']['tagIds'], [INBOX, 20, 101])

    def test_an_edit_whose_answer_is_lost_is_looked_for_in_the_document(self):
        changes = dict(title='Póliza 2027', type=INVOICE, addTags=[OTHER_INBOX], removeTags=[INBOX])
        fake = Writable()
        fake.lose_edit = 'written'
        answer = self.edit(fake, 9, **changes)
        self.assertEqual((answer['state'], answer.get('document', {}).get('title')), ('ok', 'Póliza 2027'))
        self.assertEqual(len(fake.edits), 1, 'never written again')
        fake = Writable()
        fake.lose_edit = 'refused'
        self.assertEqual(self.edit(fake, 9, **changes), {'state': 'unreachable', 'error': 'the server answered 502'})
        fake = Writable()
        fake.lose_edit = 'silent'
        self.assertEqual((self.edit(fake, 9, **changes)['state'], len(fake.edits)), ('unknown', 1))

    def test_new_names_are_made_and_put_on_and_made_once(self):
        fake = Writable()
        answer = self.edit(fake, 9, type={'name': 'Recibo'}, correspondent={'name': 'Tailspin Bank'}, addTags=[{'name': 'Coche'}])
        self.assertEqual(sorted(path for path, _ in fake.made), ['/api/correspondents/', '/api/document_types/', '/api/tags/'])
        self.assertEqual([answer['document'][key] for key in ('type', 'correspondent', 'tags')], ['Recibo', 'Tailspin Bank', ['Inbox', 'Hogar', 'Coche']])
        self.edit(fake, 2, correspondent={'name': 'tailspin bank'})  # Tried again, or made in Paperless meanwhile
        self.assertEqual((len(fake.made), fake.edits[-1]), (3, {'correspondent': fake.edits[0]['correspondent']}))

    def test_of_names_that_differ_only_in_case_the_one_asked_for_is_put_on(self):
        fake = Writable()
        fake.names['/api/correspondents/'].update({50: 'Acme', 51: 'ACME'})
        fake.tags = [*fake.tags, *({'id': id, 'name': name, 'is_inbox_tag': False} for id, name in ((60, 'Car'), (61, 'CAR')))]
        self.edit(fake, 9, correspondent={'name': 'ACME'}, addTags=[{'name': 'CAR'}])
        self.edit(fake, 9, correspondent={'name': 'acme'})
        self.assertEqual((fake.made, fake.edits), ([], [{'correspondent': 51, 'tags': [INBOX, HOME, 61]}, {'correspondent': 50}]))

    def test_a_new_name_this_account_may_not_make_says_so_and_writes_nothing(self):
        for field, change in (('document_type', {'type': {'name': 'Recibo'}}), ('correspondent', {'correspondent': {'name': 'Tailspin Bank'}}),
                              ('tags', {'addTags': [{'name': 'Coche'}]})):
            fake = Writable()
            fake.refuse_name = 403, {'detail': 'You do not have permission to perform this action.'}
            self.assertEqual(self.edit(fake, 9, title='Póliza 2027', **change),
                             {'state': 'refused', 'error': "Your Paperless account can't create new names.", 'field': field})
            self.assertEqual(fake.edits, [])

    def test_an_edit_paperless_refuses_says_which_field_and_why(self):
        fake = Writable()
        fake.refuse_edit = 400, {'title': ['Ensure this field has no more than 128 characters.']}
        self.assertEqual(self.edit(fake, 9, title='x' * 129),
                         {'state': 'refused', 'error': 'Ensure this field has no more than 128 characters.', 'field': 'title'})

    def test_an_edit_with_no_permission_makes_and_writes_nothing(self):
        fake = Writable()
        fake.documents[8]['user_can_change'] = False
        answer = self.edit(fake, 9, correspondent={'name': 'Tailspin Bank'})
        self.assertEqual((answer['state'], fake.made, fake.edits), ('forbidden', [], []))
        fake = Writable()  # An account that may change no document: only the write says so
        fake.refuse_edit = 403, {'detail': 'You do not have permission to perform this action.'}
        self.assertEqual(self.edit(fake, 9, title='Póliza')['state'], 'forbidden')

    def test_an_edit_of_a_document_deleted_meanwhile(self):
        self.assertEqual(self.edit(Writable(), 99, title='Póliza')['state'], 'gone')

    def test_an_edit_that_was_written_is_never_said_to_have_failed(self):
        fake = Writable()
        fake.names_fail = True
        self.assertEqual(self.edit(fake, 9, title='Póliza 2027'), {'state': 'ok', 'error': ''})
        self.assertEqual(fake.documents[8]['title'], 'Póliza 2027')

    def test_an_edit_takes_no_changes_as_an_argument_where_any_user_reads_them(self):
        server = self.server(Writable())
        self.assertNotEqual(self.library('document-edit', server.url, '9', '{"title": "x"}').returncode, 0)
        self.assertEqual(server.requests, [])

    def test_an_edit_asks_only_for_changes_it_knows(self):
        server = self.server(Writable())
        for id, changes in (('9/../1', '{"title": "x"}'), ('9', '{"owner": 3}'), ('9', '{"type": "2"}'), ('9', '{"addTags": 3}'),
                            ('9', '{"removeTags": [{"name": "Hogar"}]}'), ('9', '{"removeTags": [0]}'), ('9', '{"removeTags": [-1]}'), ('9', '{"addTags": [0]}'), ('9', '{"title": 3}'), ('9', '[]'), ('9', '{')):
            result = self.library('document-edit', server.url, id, stdin=changes)
            self.assertNotEqual(result.returncode, 0, changes)
            self.assertEqual((result.stdout, server.requests), ('', []), changes)

    def test_a_file_is_followed_through_its_task_to_added(self):
        fake = Writable()
        lines = self.run_script('document-add', self.server(fake).url, str(self.a_file()))
        self.assertEqual(lines, [{'step': 'uploading'}, {'step': 'reading'}, {'state': 'ok', 'error': '', 'step': 'added', 'id': 42}])
        self.assertEqual(fake.uploads, [('factura "nov".pdf', b'%PDF-1.7 the bill')])
        self.assertEqual(fake.task_asks, 3, 'asked until it ended')

    def test_an_ask_of_the_task_that_gets_no_answer_is_asked_again(self):
        fake = Writable()
        fake.blips = 2
        lines = self.run_script('document-add', self.server(fake).url, str(self.a_file()))
        self.assertEqual(lines[-1], {'state': 'ok', 'error': '', 'step': 'added', 'id': 42})

    def test_a_file_name_that_would_break_the_header_goes_whole(self):
        fake = Writable()
        lines = self.run_script('document-add', self.server(fake).url, str(self.a_file('factura\\')))
        self.assertEqual(lines[-1]['step'], 'added')
        self.assertEqual(fake.uploads[0][0], 'factura_')

    def test_a_file_paperless_refuses_as_it_reads_it_says_why(self):
        fake = Writable(ending=('FAILURE', DUPLICATE, None))
        lines = self.run_script('document-add', self.server(fake).url, str(self.a_file()))
        self.assertEqual(lines[-1], {'state': 'ok', 'error': '', 'step': 'refused', 'reason': DUPLICATE})
        self.assertEqual(lines[:-1], [{'step': 'uploading'}, {'step': 'reading'}])

    def test_a_file_paperless_refuses_as_it_comes_says_why(self):
        fake = Writable(refuse_file='Unsupported mime type text/plain')
        lines = self.run_script('document-add', self.server(fake).url, str(self.a_file('notes.txt')))
        self.assertEqual(lines, [{'step': 'uploading'}, {'state': 'ok', 'error': '', 'step': 'refused', 'reason': 'Unsupported mime type text/plain'}])
        self.assertEqual(fake.task_asks, 0)

    def test_a_refused_token_and_a_server_that_is_gone(self):
        server = self.server(Writable(refuse=True))
        file = str(self.a_file())
        for args in (('document-search', 'luz'), ('document-reviewed', '9'), ('document-add', file), ('document-choices',),
                     ('document-edit', '9')):
            answer = self.run_script(args[0], server.url, *args[1:], stdin='{"title": "x"}')[-1]
            self.assertEqual((answer['state'], answer['error']), ('rejected', 'the server refused the token (401)'), args)
        server.close()
        for args in (('document-search', 'luz'), ('document-reviewed', '9'), ('document-add', file), ('document-choices',),
                     ('document-edit', '9')):
            answer = self.run_script(args[0], server.url, *args[1:], stdin='{"title": "x"}')[-1]
            self.assertEqual(answer['state'], 'unreachable', args)
            self.assertNotIn('step', answer, 'no step but the ones it got to')

    def test_a_redirect_takes_the_token_nowhere_else(self):
        other = self.server(lambda _, path, *__: (404 if path == '/upload' else 200, {}))
        ways = {'fetch': 'homeserver.fetch(url, headers)', 'cover': 'library.fetch(url, headers)',
                'revalidated': 'library.revalidated("kavita", "c1", url, headers)'}
        for target, kept in ((f'{other.url}/x', False), ('/moved', True)):
            for name, call in ways.items():
                with self.subTest(way=name, target=target):
                    server = self.server(lambda method, path, *_: (200, {}) if path == '/moved' else (302, b'', 'text/plain', {'Location': target}))
                    code = f'import sys; sys.path.insert(0, {str(SCRIPT.parent)!r}); import homeserver, library; url, headers = {server.url + "/a"!r}, {{"Authorization": {TOKEN!r}}}; {call}'
                    subprocess.run(['python3', '-c', code], check=True, timeout=30, env={**os.environ, 'XDG_CACHE_HOME': str(self.home / 'cache')})
                    last = (server if kept else other).requests[-1]
                    self.assertEqual([last[1], TOKEN in json.dumps(last[2])], ['/moved' if kept else '/x', kept])

        class Moved(Writable):
            def __call__(self, method, path, headers, body):
                if path == '/api/documents/post_document/':
                    return 302, b'', 'text/plain', {'Location': f'{other.url}/upload'}
                return super().__call__(method, path, headers, body)
        self.run_script('document-add', self.server(Moved()).url, str(self.a_file()))
        self.assertEqual(other.requests[-1][1], '/upload')
        self.assertNotIn(TOKEN, json.dumps(other.requests[-1][2]))

    def test_what_a_redirect_carries_by_where_it_goes(self):
        harmless = {'Range': 'bytes=5-', 'Accept': 'image/*', 'Accept-Encoding': 'gzip', 'User-Agent': 'shell', 'If-Modified-Since': 'today'}
        sent = {**harmless, 'Authorization': TOKEN, 'X-Api-Key': TOKEN, 'X-A-Services-Own': TOKEN}
        same, other = ({name.capitalize() for name in headers} for headers in (sent, harmless))
        for start, to, carried in (('http://nas/a', 'http://nas:80/b', same), ('http://nas/a', 'https://nas/a', same), ('http://nas:80/a', 'https://NAS:443/a', same),
                                   ('https://nas/a', 'http://nas/a', other), ('http://nas/a', 'https://other/a', other), ('http://nas:8096/a', 'https://nas/a', other),
                                   ('http://nas/a', 'https://nas:8443/a', other), ('https://nas/a', 'https://nas:8443/a', other), ('http://nas/a', 'http://nas:8096/a', other)):
            with self.subTest(start=start, to=to):
                followed = OwnOrigin().redirect_request(urllib.request.Request(start, headers=sent), None, 302, 'Found', {}, to)
                self.assertEqual(set(followed.headers), carried)

    def test_a_file_that_cant_be_read(self):
        [answer] = self.run_script('document-add', self.server(Writable()).url, str(self.home / 'gone.pdf'))
        self.assertEqual((answer['state'], answer['error']), ('unreachable', "gone.pdf can't be read"))

    def test_with_no_token_or_address(self):
        (self.secrets / 'paperless').unlink()
        self.assertEqual(self.run_script('document-search', 'http://127.0.0.1:9', 'luz')[-1]['state'], 'not_configured')
        self.assertEqual(self.run_script('document-reviewed', '', '9')[-1]['state'], 'not_configured')


if __name__ == '__main__':
    unittest.main()
