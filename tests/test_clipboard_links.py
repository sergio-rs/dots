#!/usr/bin/env python3
"""scripts/clipboard/links.py: which copied links are asked about, what exactly goes to each site, and what is made of its
answer. Every site is one local server here, which a request reaches whatever host it is for: nothing leaves the computer.
Run with: python3 tests/run.py clipboard_links
"""
import http.client
import http.server
import json
import os
import socket
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/clipboard'))
import links  # noqa: E402

PICTURE = b'\xff\xd8\xff\xe0 a picture'
DRAWN = 'data:image/jpeg;base64,/9j/4CBhIHBpY3R1cmU='
VIDEO = {'title': 'How to bake focaccia', 'author_name': 'A kitchen', 'thumbnail_url': 'https://i.ytimg.com/vi/focaccia-01/hqdefault.jpg'}
POST = '<blockquote><p lang="en">Two &amp; <b>three</b><br>lines <a href="https://t.co/x">t.co/x</a></p>&mdash; User (@user) <a href="#">1 January</a></blockquote>'
CARD = {'tall': False, 'title': '', 'by': '', 'under': '', 'text': '', 'picture': ''}


class Sites:
    """The server: `answers` by the start of an address, each its status, headers and body."""
    def __init__(self, test):
        sites, self.asked, self.answers = self, [], {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                address = f"https://{self.headers['Host']}{self.path}"
                sites.asked.append((self.command, address, dict(self.headers)))
                status, headers, body = next((answer for start, answer in sites.answers.items() if address.startswith(start)), (500, {}, b''))
                self.send_response(status)
                for name, value in {'Content-Length': str(len(body)), **headers}.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *said):
                pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        test.addCleanup(server.server_close)
        test.addCleanup(server.shutdown)

        class Connection(http.client.HTTPConnection):
            def __init__(self, host, context=None, **options):
                super().__init__(host, **options)

            def connect(self):
                self.sock = socket.create_connection(server.server_address, self.timeout)
        for patch in (mock.patch('http.client.HTTPSConnection', Connection), mock.patch('http.client.HTTPConnection', Connection), mock.patch.dict(os.environ, {'no_proxy': '*'})):
            patch.start()
            test.addCleanup(patch.stop)

    def say(self, start, body, status=200, **headers):
        self.answers[start] = (status, headers, body if isinstance(body, bytes) else json.dumps(body).encode())

    def addresses(self):
        return [address for _, address, _ in self.asked]


class LinksTest(unittest.TestCase):
    def setUp(self):
        self.sites = Sites(self)

    def test_each_site_is_sent_an_address_made_from_the_ids_alone(self):
        video = 'https://www.youtube.com/oembed?format=json&url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3Dfocaccia-01'
        song = {'title': 'A song by A band', 'author_name': 'A band', 'thumbnail_url': 'https://i1.sndcdn.com/a.jpg'}
        person = {'login': 'user', 'avatar_url': 'https://avatars.githubusercontent.com/u/1?v=4'}
        github = {**CARD, 'by': 'user', 'picture': DRAWN}
        cases = [(link, video, VIDEO, {**CARD, 'tall': True, 'title': 'How to bake focaccia', 'by': 'A kitchen', 'picture': DRAWN}) for link in (
            'https://www.youtube.com/watch?v=focaccia-01&list=private&t=42&token=secret', 'http://youtube.com/watch?app=desktop&v=focaccia-01#secret', 'https://youtu.be/focaccia-01?si=secret',
            'https://m.youtube.com/shorts/focaccia-01', 'https://music.youtube.com/watch?v=focaccia-01', 'https://WWW.YouTube.com/live/focaccia-01/')]
        cases += [
            ('https://vimeo.com/76979871?share=copy', 'https://vimeo.com/api/oembed.json?width=640&url=https%3A%2F%2Fvimeo.com%2F76979871',
             {**VIDEO, 'thumbnail_url': 'https://i.vimeocdn.com/video/1'}, {**CARD, 'tall': True, 'title': 'How to bake focaccia', 'by': 'A kitchen', 'picture': DRAWN}),
            ('https://open.spotify.com/intl-es/track/4uLU6hMCjMI75M1A2tKUQC?si=secret', 'https://open.spotify.com/oembed?url=https%3A%2F%2Fopen.spotify.com%2Ftrack%2F4uLU6hMCjMI75M1A2tKUQC',
             {'title': 'A song', 'thumbnail_url': 'https://image-cdn-fa.spotifycdn.com/image/a'}, {**CARD, 'tall': True, 'title': 'A song', 'picture': DRAWN}),
            ('https://soundcloud.com/a-band/a-song?si=secret', 'https://soundcloud.com/oembed?format=json&url=https%3A%2F%2Fsoundcloud.com%2Fa-band%2Fa-song',
             song, {**CARD, 'tall': True, 'title': 'A song', 'by': 'A band', 'picture': DRAWN}),
            ('https://soundcloud.com/a-band/sets/an-album', 'https://soundcloud.com/oembed?format=json&url=https%3A%2F%2Fsoundcloud.com%2Fa-band%2Fsets%2Fan-album',
             song, {**CARD, 'tall': True, 'title': 'A song', 'by': 'A band', 'picture': DRAWN}),
            ('https://www.mixcloud.com/user/a-set/', 'https://app.mixcloud.com/oembed/?format=json&url=https%3A%2F%2Fwww.mixcloud.com%2Fuser%2Fa-set%2F',
             {'title': 'A set', 'author_name': 'User', 'thumbnail_url': 'https://thumbnailer.mixcloud.com/a.png'}, {**CARD, 'tall': True, 'title': 'A set', 'by': 'User', 'picture': DRAWN}),
            ('https://twitter.com/user/status/20?s=20&t=secret', 'https://publish.x.com/oembed?omit_script=1&dnt=true&url=https%3A%2F%2Fx.com%2Fuser%2Fstatus%2F20',
             {'author_name': 'User', 'author_url': 'https://x.com/user', 'html': POST}, {**CARD, 'by': 'User', 'under': '@user', 'text': 'Two & three\nlines t.co/x'}),
            ('https://bsky.app/profile/user.example.com/post/3l6oveex3ii2l', 'https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread?depth=0&parentHeight=0&uri=at://user.example.com/app.bsky.feed.post/3l6oveex3ii2l',
             {'thread': {'post': {'author': {'handle': 'user.example.com', 'avatar': 'https://cdn.bsky.app/a'}, 'record': {'text': 'Hello'}}}},
             {**CARD, 'by': 'user.example.com', 'under': '@user.example.com', 'text': 'Hello', 'picture': DRAWN}),
            ('https://old.reddit.com/r/gardening/comments/pg006s/a_title/?share_id=secret', 'https://www.reddit.com/oembed?format=json&url=https%3A%2F%2Fwww.reddit.com%2Fr%2Fgardening%2Fcomments%2Fpg006s%2F',
             {'title': 'A snail', 'author_name': 'user'}, {**CARD, 'by': 'u/user', 'title': 'A snail'}),
            ('https://github.com/user/dots?tab=readme#top', 'https://api.github.com/repos/user/dots', {'name': 'dots', 'description': 'A desktop', 'owner': person}, {**github, 'title': 'dots', 'text': 'A desktop'}),
            ('https://github.com/user/dots/pull/20', 'https://api.github.com/repos/user/dots/issues/20',
             {'title': 'A fix', 'number': 20, 'user': person, 'repository_url': 'https://api.github.com/repos/user/dots'}, {**github, 'title': 'A fix', 'under': 'user/dots #20'}),
            ('https://stackoverflow.com/questions/11227809/why-is-it?noredirect=1', 'https://api.stackexchange.com/2.3/questions/11227809?site=stackoverflow',
             {'items': [{'title': 'Why &quot;this&quot;?', 'owner': {'display_name': 'User'}}]}, {**CARD, 'by': 'User', 'title': 'Why "this"?'})]
        for link, address, answer, card in cases:
            with self.subTest(link=link):
                self.sites.asked.clear()
                self.sites.answers.clear()
                self.sites.say(address, answer)
                self.sites.say('https://', PICTURE)
                self.assertEqual(links.card(link), card)
                self.assertEqual(self.sites.addresses()[0], address)
                self.assertEqual(len(self.sites.asked), 1 + bool(card['picture']))
                self.assertNotIn('secret', repr(self.sites.asked))

    def test_a_request_says_nothing_else_and_keeps_no_cookie(self):
        self.sites.say('https://www.youtube.com/', VIDEO, **{'Set-Cookie': 'who=user'})
        self.sites.say('https://i.ytimg.com/', PICTURE)
        for _ in range(2):
            links.card('https://youtu.be/focaccia-01')
        self.assertEqual(len(self.sites.asked), 4)
        for method, address, headers in self.sites.asked:
            self.assertEqual((method, set(headers)), ('GET', {'Host', 'User-Agent', 'Accept-Encoding', 'Connection'}), address)
            self.assertRegex(headers['User-Agent'], r'^Python-urllib/[\d.]+$')

    def test_any_other_link_asks_no_one(self):
        for link in ('https://example.com/reset?token=once', 'https://user:hunter2@github.com/user/dots', 'https://user@youtu.be/focaccia-01', 'https://github.com:8443/user/dots', 'http://github.com:80/user/dots',
                     'https://github.com/settings/tokens', 'https://github.com/Settings/tokens', 'https://soundcloud.com/settings/account', 'https://soundcloud.com/You/library', 'https://soundcloud.com/messages/1',
                     'https://www.mixcloud.com/settings/profile', 'https://www.mixcloud.com/dashboard/stats', 'https://www.mixcloud.com/upload/new', 'https://github.com/login/device', 'https://github.com/orgs/a-club', 'https://github.com/password_reset/secret', 'https://github.com/user', 'https://github.com/user/..',
                     'https://github.com/user/dots/invitations', 'https://github.com/user/dots/blob/main/a.md', 'https://github.com/user/dots/pull/20/files', 'https://gist.github.com/user/0a1b',
                     'https://youtube.com.example.com/watch?v=focaccia-01', 'https://notyoutube.com/watch?v=focaccia-01', 'https://www.youtube.com/redirect?q=x', 'https://www.youtube.com/watch?v=short', 'https://accounts.youtube.com/watch?v=focaccia-01',
                     'https://vimeo.com/76979871/0a1b2c3d4e', 'https://soundcloud.com/a-band/a-song/s-SECRET', 'https://on.soundcloud.com/abc', 'https://t.co/abc', 'https://x.com/user', 'https://discord.gg/abc',
                     'https://youtu.be/focaccia-01 and more', 'see https://youtu.be/focaccia-01', 'ftp://youtu.be/focaccia-01', 'https://[::1', 'https://youtu.be:x/focaccia-01', 'https:///focaccia', 'text'):
            self.assertIsNone(links.card(link), link)
            link = links.split(link)
            self.assertFalse(link and links.parts(link)['known'])
        self.assertEqual(self.sites.asked, [])

    def test_an_answer_that_leads_elsewhere_is_not_followed(self):
        self.sites.say('https://www.youtube.com/', b'', 302, Location='https://example.com/')
        with self.assertRaises(HTTPError):
            links.card('https://youtu.be/focaccia-01')
        self.sites.say('https://www.youtube.com/', VIDEO)
        self.sites.say('https://i.ytimg.com/', b'', 301, Location='https://example.com/')
        self.assertEqual(links.card('https://youtu.be/focaccia-01')['picture'], '')
        self.assertFalse([address for address in self.sites.addresses() if 'example.com' in address])

    def test_what_is_not_there_is_nothing_and_what_cannot_be_known_now_is_an_error(self):
        for status in (400, 401, 404, 410):
            self.sites.say('https://www.youtube.com/', b'Not found', status)
            self.assertIsNone(links.card('https://youtu.be/focaccia-01'), status)
        self.sites.say('https://api.stackexchange.com/', {'items': []})
        self.assertIsNone(links.card('https://stackoverflow.com/questions/1'), 'a question that was deleted')
        for body, status, headers in ((b'{}', 403, {}), (b'{}', 429, {}), (b'{}', 500, {}), (b'<html>', 200, {}), (b'[]', 200, {}), (b'{}', 200, {}), (b'{"title": "x"', 200, {'Content-Length': '99'}), (b'"' + b'x' * 1_000_000 + b'"', 200, {})):
            self.sites.say('https://www.youtube.com/', body, status, **headers)
            with self.subTest(body=body[:20], status=status), self.assertRaises((OSError, ValueError)):
                links.card('https://youtu.be/focaccia-01')

    def test_a_site_that_says_nothing_is_not_waited_for(self):
        held = threading.Event()
        self.addCleanup(held.set)
        with mock.patch.object(links, 'WAIT', 0.2), mock.patch.object(http.server.BaseHTTPRequestHandler, 'send_response', lambda *said: held.wait(5)), self.assertRaises(OSError):
            links.card('https://youtu.be/focaccia-01')

    def test_a_picture_is_only_one_from_the_sites_own_hosts(self):
        self.sites.say('https://www.youtube.com/', VIDEO)
        for picture in ('https://example.com/a.jpg', 'https://i.ytimg.com.example.com/a.jpg', 'https://user@i.ytimg.com/a.jpg', 'http://i.ytimg.com/a.jpg', 'file:///etc/passwd', 'https://i.ytimg.com:8443/a', 'https://[', None, 7):
            self.sites.asked.clear()
            self.sites.say('https://www.youtube.com/', {**VIDEO, 'thumbnail_url': picture})
            self.assertEqual(links.card('https://youtu.be/focaccia-01')['picture'], '', picture)
            self.assertEqual(len(self.sites.asked), 1, picture)
        song = 'https://soundcloud.com/a-band/a-song'
        for picture, drawn in (('https://i1.sndcdn.com/a', DRAWN), ('https://user@i1.sndcdn.com/a', ''), ('https://user:hunter2@i1.sndcdn.com/a', ''), ('https://.sndcdn.com/a', ''), ('https://sndcdn.com/a', ''), ('https://i1.sndcdn.com:443/a', '')):
            self.sites.answers.clear()
            self.sites.say('https://soundcloud.com/', {'title': 'A song', 'thumbnail_url': picture})
            self.sites.say('https://', PICTURE)
            self.assertEqual(links.card(song)['picture'], drawn, picture)
        self.sites.answers.clear()
        self.sites.say('https://www.youtube.com/', VIDEO)
        for body in (b'<svg onload="x">', b'', PICTURE + b'x' * links.PICTURE):
            self.sites.say('https://i.ytimg.com/', body)
            self.assertEqual(links.card('https://youtu.be/focaccia-01')['picture'], '')

    def test_a_title_is_text_that_turns_nothing_around_and_has_an_end(self):
        self.sites.say('https://www.youtube.com/', {'title': '\u202e<img src="https://example.com/a">' + 'x' * 1000, 'author_name': ['odd']})
        card = links.card('https://youtu.be/focaccia-01')
        self.assertTrue(card['title'].startswith('<img src='))
        self.assertEqual((len(card['title']), card['by']), (300, ''))
        self.sites.say('https://www.youtube.com/', {'title': 'One\r\n line\x07\x1b[1m', 'author_name': 'A\nkitchen\x00'})
        card = links.card('https://youtu.be/focaccia-01')
        self.assertEqual((card['title'], card['by']), ('One line[1m', 'A kitchen'))
        self.sites.say('https://public.api.bsky.app/', {'thread': {'post': {'author': {'handle': 'user\n.example.com'}, 'record': {'text': 'Two\r\nlines\x07\n'}}}})
        card = links.card('https://bsky.app/profile/user.example.com/post/3l6oveex3ii2l')
        self.assertEqual((card['under'], card['text']), ('@user .example.com', 'Two\nlines'), 'a post keeps its lines')


class PartsTest(unittest.TestCase):
    def parts(self, link):
        said = links.parts(links.split(link))
        return [list(value) if isinstance(value, list) else value for value in (said['site'], said['user'], said['path'], [tuple(part) for part in said['parameters']], said['section'], said['more'])]

    def test_an_address_is_read_in_parts(self):
        self.assertEqual(self.parts('https://docs.example.com/garden/mis%20plantas/?lang=es&q=agua+y%20sol&empty=#top'),
                         ['docs.example.com', '', ['garden', 'mis plantas'], [('lang', 'es'), ('q', 'agua y sol'), ('empty', '')], 'top', 0])
        self.assertEqual(self.parts('http://user:hunter2@nas:8080'), ['http://nas:8080', 'user:hunter2', [], [], '', 0], 'all of it, as its row shows it')
        self.assertEqual(self.parts('https://example.com/a%0Ab%E2%80%AE?q%00=1%0A2#x%07y')[2:5], [['a%0Ab%E2%80%AE'], [('q%00', '1%0A2')], 'x%07y'], 'what has no shape stays as it was written')
        self.assertEqual(self.parts('https://example.com/?' + '&'.join(f'p{number}=1' for number in range(60)))[-1], 10)


if __name__ == '__main__':
    unittest.main()
