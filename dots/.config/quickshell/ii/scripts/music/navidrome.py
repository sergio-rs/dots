#!/usr/bin/env python3
"""The Music tab's way to Navidrome (its Subsonic API), as a process that lives as long as the shell's Music service.

    navidrome.py <Navidrome URL>

It reads one request per line on stdin, {"id", "command", ...}, and answers each with one line on stdout,
{"id", "state", "error", ...}, in the order they finish.  Its first line, before any request, is
{"id": 0, "state", "error", "proxy"}: whether the login works, and where its proxy listens.  Every
"state" is homeserver.py's: "ok", "not_configured" (no login in the keyring), "rejected" (the login
was refused) or "unreachable".

    library                          {"songs": [song], "albums": [album], "artists": [artist]}
    search {"words", "from"}         {"words", "songs", "albums", "artists", "more": {"songs", "albums", "artists"}}
    playlists                        {"playlists": [{"id", "name", "songCount", "duration", "readonly", "cover", "changed"
                                     (ISO), "smart" (it fills itself: Navidrome says until when what it holds is good,
                                     "validUntil", of no other), "comment"}]}
    playlist {"playlistId"}          {"playlist": {"id", "name", "readonly", "cover", "duration", "songs": [song]}}
    create {"name", "songs"}         {"playlist"}, a new playlist of yours with those song ids
    add {"playlistId", "songs"}      {"playlist", "added", "skipped", "previous"}, the songs it hasn't yet added
                                     at its end; "skipped" counts those it had, "previous" is its list before
    remove {"playlistId", "songs"}   {"playlist", "removed", "previous"}, every place those songs had in it taken
                                     out; "previous" is its list before, which save puts back (Undo)
    save {"playlistId", "name", "songs", "before"}
                                     {"playlist"}, renamed when the name differs, and its songs replaced by
                                     these in this order: Subsonic has no move, and createPlaylist with a
                                     playlistId rewrites the whole list.  "before" is the list the edit
                                     started from; songs only added after it since (from their phone) are kept at
                                     the end, and any other change writes nothing
    delete {"playlistId"}            {"deleted": id}
    starred                          {"songs": [song], "albums": [album]}, their favourites (Subsonic's starred songs
                                     and albums, which every Subsonic app on their login shares), as Navidrome orders them
    star {"songs", "albums", "on"}   {"songs", "albums"}, those song and album ids (either list may be left out)
                                     starred (on true) or unstarred in one call, then their favourites as starred
                                     answers them
    scrobble {"songId", "submission", "time"}
                                     {}, the song reported as playing now (submission false) or as played
                                     (true, "time" when it started, ms since 1970), for their play counts and
                                     recently played in every Subsonic app

A song is {"id", "title", "artist", "artistId", "album", "albumId", "duration" (s), "bpm" (0 when
untagged), "cover", "created" (when it came into the library, ISO), "genre" ("" when untagged), "year" (0 when
untagged), "format" (the file's suffix in lower case, "flac", or ""), "track" (its number on its album, 0 when
untagged), "disc" (its disc of the album, 0 when untagged)}, an album {"id", "name", "artist", "songCount", "cover", "created" (when it came into the library,
ISO), "year" (0 when untagged), "genre" ("" when untagged)}, an artist {"id", "name", "songCount"}; "cover" is Navidrome's cover id, or "".  Writes go to their own playlists, their favourites and the
plays the shell's player reports, nothing else: a playlist that is read-only (a smart playlist) or someone else's
answers "rejected".  A search answers SEARCHED of each kind
from where "from" says ({"song", "album", "artist"}: offsets, every kind from 0 when it's left out), and no
kind that "from" leaves out; "more" says of each kind whether a full page came, so another may follow.

The proxy serves http://127.0.0.1:<port>/stream/<song id> and /cover/<cover id> (?size=<px>), fetched
from Navidrome with the login, ranges passed through.  The login lives in this process alone (secret-tool,
service illogical-impulse-bar, account navidrome as "user:password"), and a salted token per request
never leaves it: mpv's MPRIS plugin publishes the URL it plays on the session bus, so mpv gets the
proxy's.
"""
import hashlib
import json
import re
import secrets
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'homeserver'))
from homeserver import Failure, request, secret  # noqa: E402

PAGE = 500  # Songs and albums asked for at once
SEARCHED = 20  # Of each kind a search answers with
STREAM_TIMEOUT = 30
CHUNK = 64 * 1024
ID = re.compile(r'[A-Za-z0-9_:-]+')  # A disc's cover is dc-<album>:<disc>
PASSED = ('Content-Type', 'Content-Length', 'Content-Range', 'Accept-Ranges', 'Last-Modified', 'ETag', 'Cache-Control')


class Navidrome:
    def __init__(self, base):
        self.base = base.rstrip('/')
        user, _, self.password = secret('navidrome').partition(':')
        if not user or not self.password:
            raise Failure('not_configured', 'the navidrome login in the keyring is not user:password')
        self.user = user

    def url(self, method, **params):
        salt = secrets.token_hex(6)
        token = hashlib.md5((self.password + salt).encode()).hexdigest()
        query = urllib.parse.urlencode({'u': self.user, 't': token, 's': salt, 'v': '1.16.1', 'c': 'illogical-impulse', 'f': 'json',
                                        **params}, doseq=True)
        return f'{self.base}/rest/{method}?{query}'

    def call(self, method, **params):
        answer = (request(self.url(method, **params)) or {}).get('subsonic-response', {})
        if answer.get('status') != 'ok':
            error = answer.get('error') or {}
            raise Failure('rejected' if error.get('code') in (40, 41, 50) else 'unreachable',
                          f'Navidrome: {error.get("message") or "no answer"}')
        return answer


def genre(item):  # Beatport's "Techno (Raw / Deep / Hypnotic)", which Navidrome splits at each slash, comes as "Techno (Raw"
    name = item.get('genre', '')
    return name + ')' if name.count('(') > name.count(')') else name


def song(item):
    return {'id': item.get('id', ''), 'title': item.get('title', ''), 'artist': item.get('artist', ''), 'artistId': item.get('artistId', ''),
            'album': item.get('album', ''), 'albumId': item.get('albumId', ''), 'duration': item.get('duration') or 0,
            'bpm': item.get('bpm') or 0, 'cover': item.get('coverArt', ''), 'created': item.get('created', ''), 'genre': genre(item),
            'year': item.get('year') or 0, 'format': (item.get('suffix') or '').lower(), 'track': item.get('track') or 0,
            'disc': item.get('discNumber') or 0}


def album(item):  # getStarred2's albums may come as songs do, named by "title"
    return {'id': item.get('id', ''), 'name': item.get('name') or item.get('title', ''), 'artist': item.get('artist', ''),
            'songCount': item.get('songCount') or 0, 'cover': item.get('coverArt', ''), 'created': item.get('created', ''), 'year': item.get('year') or 0,
            'genre': genre(item)}


def pages(fetch):
    found, offset = [], 0
    while True:
        page = fetch(offset)
        found += page
        if len(page) < PAGE:
            return found
        offset += PAGE


def library(navidrome):
    with ThreadPoolExecutor(3) as pool:
        songs = pool.submit(pages, lambda offset: navidrome.call('search3', query='', songCount=PAGE, songOffset=offset, albumCount=0,
                                                                 artistCount=0).get('searchResult3', {}).get('song', []))
        albums = pool.submit(pages, lambda offset: navidrome.call('getAlbumList2', type='alphabeticalByName', size=PAGE, offset=offset)
                             .get('albumList2', {}).get('album', []))
        indexes = pool.submit(navidrome.call, 'getArtists')
        songs = [song(item) for item in songs.result()]
        albums = [album(item) for item in albums.result()]
        indexes = indexes.result().get('artists', {}).get('index', [])
    counts = {}
    for item in songs:
        counts[item['artistId']] = counts.get(item['artistId'], 0) + 1
    artists = [{'id': artist.get('id', ''), 'name': artist.get('name', ''), 'songCount': counts.get(artist.get('id'), 0)}
               for index in indexes for artist in index.get('artist', [])]
    return {'songs': songs, 'albums': albums, 'artists': [artist for artist in artists if artist['songCount']]}


def search(navidrome, words, offsets):
    counts = {kind: SEARCHED if kind in offsets else 0 for kind in ('song', 'album', 'artist')}
    found = navidrome.call('search3', query=words, **{f'{kind}Count': count for kind, count in counts.items()},
                           **{f'{kind}Offset': int(offsets[kind]) for kind in counts if counts[kind]}).get('searchResult3', {})
    pages = {kind: found.get(kind, []) if counts[kind] else [] for kind in counts}
    return {'words': words, 'songs': [song(item) for item in pages['song']], 'albums': [album(item) for item in pages['album']],
            'artists': [{'id': item.get('id', ''), 'name': item.get('name', ''), 'songCount': 0} for item in pages['artist']],
            'more': {kind + 's': counts[kind] > 0 and len(pages[kind]) == SEARCHED for kind in counts}}


def playlists(navidrome):
    return {'playlists': [{'id': item.get('id', ''), 'name': item.get('name', ''), 'songCount': item.get('songCount') or 0,
                           'duration': item.get('duration') or 0, 'readonly': item.get('readonly', False) or item.get('owner') != navidrome.user,
                           'cover': item.get('coverArt', ''), 'changed': item.get('changed', ''),
                           'smart': bool(item.get('validUntil')), 'comment': item.get('comment') or ''}
                          for item in navidrome.call('getPlaylists').get('playlists', {}).get('playlist', [])]}


def playlist(navidrome, playlist_id):
    found = navidrome.call('getPlaylist', id=playlist_id).get('playlist', {})
    return {'playlist': {'id': found.get('id', playlist_id), 'name': found.get('name', ''),
                         'readonly': found.get('readonly', False) or found.get('owner') != navidrome.user,
                         'cover': found.get('coverArt', ''), 'duration': found.get('duration') or 0,
                         'songs': [song(item) for item in found.get('entry', [])]}}


def own(navidrome, playlist_id):
    found = playlist(navidrome, playlist_id)
    if found['playlist']['readonly']:
        raise Failure('rejected', 'that playlist is not yours to change')
    return found


def create(navidrome, name, songs):
    created = navidrome.call('createPlaylist', name=name, songId=songs).get('playlist', {})
    return playlist(navidrome, created['id']) if created.get('id') else playlists_named(navidrome, name)


def playlists_named(navidrome, name):
    # Subsonic 1.16 answers createPlaylist with the playlist; an older server answers with nothing, so find it.
    mine = [item for item in playlists(navidrome)['playlists'] if item['name'] == name and not item['readonly']]
    if not mine:
        raise Failure('unreachable', 'Navidrome made no playlist')
    return playlist(navidrome, mine[-1]['id'])


def add(navidrome, playlist_id, songs):
    previous = [item['id'] for item in own(navidrome, playlist_id)['playlist']['songs']]
    asked = list(dict.fromkeys(songs))  # Once each
    new = [song for song in asked if song not in previous]
    if new:
        navidrome.call('updatePlaylist', playlistId=playlist_id, songIdToAdd=new)
    return {**playlist(navidrome, playlist_id), 'added': len(new), 'skipped': len(asked) - len(new), 'previous': previous}


def remove(navidrome, playlist_id, songs):
    previous = [item['id'] for item in own(navidrome, playlist_id)['playlist']['songs']]
    gone = set(songs)
    at = [index for index, song in enumerate(previous) if song in gone]
    if at:
        navidrome.call('updatePlaylist', playlistId=playlist_id, songIndexToRemove=at)
    return {**playlist(navidrome, playlist_id), 'removed': len(at), 'previous': previous}


def save(navidrome, playlist_id, name, songs, before):
    held = own(navidrome, playlist_id)['playlist']
    now = [item['id'] for item in held['songs']]
    if before is not None and before != now:
        if now[:len(before)] != before:
            raise Failure('unreachable', 'the playlist changed while it was being edited; open it again')
        songs = songs + now[len(before):]  # Only added to meanwhile (from their phone): kept, at the end
    if name and name != held['name']:
        navidrome.call('updatePlaylist', playlistId=playlist_id, name=name)
    if songs != now and not songs:  # createPlaylist with no songs would leave them: take each out
        navidrome.call('updatePlaylist', playlistId=playlist_id, songIndexToRemove=list(range(len(now))))
    elif songs != now:
        navidrome.call('createPlaylist', playlistId=playlist_id, songId=songs)
    return playlist(navidrome, playlist_id)


def delete(navidrome, playlist_id):
    own(navidrome, playlist_id)
    navidrome.call('deletePlaylist', id=playlist_id)
    return {'deleted': playlist_id}


def starred(navidrome):
    found = navidrome.call('getStarred2').get('starred2', {})
    return {'songs': [song(item) for item in found.get('song', [])], 'albums': [album(item) for item in found.get('album', [])]}


def star(navidrome, songs, albums, on):
    if songs or albums:  # urlencode leaves an empty list out
        navidrome.call('star' if on else 'unstar', id=songs, albumId=albums)
    return starred(navidrome)


def scrobble(navidrome, song_id, submission, time):
    navidrome.call('scrobble', id=song_id, submission='true' if submission else 'false', **({'time': int(time)} if submission else {}))
    return {}


COMMANDS = {
    'library': lambda navidrome, ask: library(navidrome),
    'search': lambda navidrome, ask: search(navidrome, str(ask['words']), ask.get('from', {'song': 0, 'album': 0, 'artist': 0})),
    'playlists': lambda navidrome, ask: playlists(navidrome),
    'playlist': lambda navidrome, ask: playlist(navidrome, ask['playlistId']),
    'create': lambda navidrome, ask: create(navidrome, str(ask['name']), list(ask.get('songs', []))),
    'add': lambda navidrome, ask: add(navidrome, ask['playlistId'], list(ask['songs'])),
    'remove': lambda navidrome, ask: remove(navidrome, ask['playlistId'], list(ask['songs'])),
    'save': lambda navidrome, ask: save(navidrome, ask['playlistId'], str(ask.get('name', '')), list(ask['songs']),
                                        None if ask.get('before') is None else list(ask['before'])),
    'delete': lambda navidrome, ask: delete(navidrome, ask['playlistId']),
    'starred': lambda navidrome, ask: starred(navidrome),
    'star': lambda navidrome, ask: star(navidrome, list(ask.get('songs', [])), list(ask.get('albums', [])), bool(ask['on'])),
    'scrobble': lambda navidrome, ask: scrobble(navidrome, str(ask['songId']), ask.get('submission') is True, ask.get('time')),
}


def proxy(navidrome):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':  # A web page rebinding a name to here
                self.send_error(403)
                return
            path = urllib.parse.urlsplit(self.path)
            kind, _, id = path.path.strip('/').partition('/')
            if kind not in ('stream', 'cover') or not ID.fullmatch(id):
                self.send_error(404)
                return
            size = dict(urllib.parse.parse_qsl(path.query)).get('size', '')
            url = navidrome.url('stream', id=id) if kind == 'stream' \
                else navidrome.url('getCoverArt', id=id, **({'size': size} if size.isdigit() else {}))
            headers = {'Range': self.headers['Range']} if self.headers.get('Range') else {}
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=STREAM_TIMEOUT) as answer:
                    if answer.headers.get('Content-Type', '').startswith(('application/json', 'text/xml')):
                        self.send_error(404)  # Subsonic answers a missing song with an error document and 200
                        return
                    self.send_response(answer.status)
                    for name in PASSED:
                        if answer.headers.get(name):
                            self.send_header(name, answer.headers[name])
                    self.end_headers()
                    while chunk := answer.read(CHUNK):
                        self.wfile.write(chunk)
            except urllib.error.HTTPError as error:
                self.send_error(error.code)
            except (urllib.error.URLError, OSError):
                pass  # Navidrome out of reach, or mpv hung up (a seek opens a new range)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{server.server_port}'


def main(base):
    printing = threading.Lock()

    def answer(id, result):
        with printing:
            print(json.dumps({'id': id, **result}), flush=True)

    try:
        navidrome = Navidrome(base) if base else None
        if not navidrome:
            raise Failure('not_configured', 'no Navidrome URL')
        navidrome.call('ping')
        login = {'state': 'ok', 'error': '', 'proxy': proxy(navidrome)}
    except Failure as failure:
        navidrome, login = None, {'state': failure.state, 'error': failure.error, 'proxy': ''}
    answer(0, login)

    def run(ask):
        try:
            if not navidrome:
                raise Failure(login['state'], login['error'])
            result = {'state': 'ok', 'error': '', **COMMANDS[ask['command']](navidrome, ask)}
        except Failure as failure:
            result = {'state': failure.state, 'error': failure.error}
        except Exception:  # A request it doesn't know, or an answer of a shape it doesn't expect: still an answer
            result = {'state': 'unreachable', 'error': 'the helper could not do that'}
        answer(ask.get('id'), result)

    with ThreadPoolExecutor(4) as pool:
        for line in sys.stdin:
            try:
                ask = json.loads(line)
            except ValueError:
                continue
            if isinstance(ask, dict):
                pool.submit(run, ask)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
