#!/usr/bin/env python3
"""The playlists followed and the better copies looked for, from the music's requests service (docs/music-requests.md says
what one answers): what the Music tab's Requests page shows, as JSON on stdout.

    music_requests.py list <service URL>
    music_requests.py act <service URL> links <{"url"}, as JSON>
    music_requests.py act <service URL> better <{"id", "do"}, as JSON>
    music_requests.py act <service URL> followed <{"url", "do"} or {"url", "do", "id"}, as JSON>

list only reads, and asks with If-None-Match: what was kept is the answer while the service says it is the same. Every
answer has "state" and "error". list: {"base", "etag", "checked" ({"followed", "better": {"at", "ok"}}, the last pass of each,
or null), "followed" ([{"key", "name", "url", "playlist" (Navidrome's id, or ""), "tracks" (or null), "coming", "missing" ([song] each),
"can", "pending"}]),
"waiting" ([{"key", "url", "at"}]), "refused" (the same with "why"), "counts" ({state: how many}), "songs" ([{"key" (its id there), "artist",
"title", "format", "state", "percent" (or null), "searched", "can" ([act]), "pending" (the act that waits for it, or "")}]), "swapped"
([song with "from", "to"])}. A song is {"key", "artist", "title", "at"}, and a missing one has its "id" there, the "list" it is of,
"can" and "pending" too. A time is in milliseconds, 0 when there is none. "followed", "refused", "songs" and "swapped" are
null before their pass has written anything; every other field is there and of its type whatever the service said.

act sends one link or one act, as it is given. "state" is "ok" once the service took it, which is not yet done; "link" (400,
not a playlist's), "invalid" (400), "rejected" (403), "gone" (404), "list" (404 to a missing song's search: its playlist isn't followed), "mismatch" (409), "busy" (503) or "unreachable", when it may
have arrived all the same. It is the one command that writes, and nothing here sends it twice.
"""
import json
import re
import sys

from homeserver import Failure
from requests_service import listed, number, post, read, refusal, rows, run, text, whole

KEPT = 'music-requests'
PATHS = {'links': '/api/links', 'better': '/api/better', 'followed': '/api/followed'}
PLAYLIST = re.compile(r'[A-Za-z0-9_-]{1,64}')
LINK = re.compile(r'https?://[^\s<>"]{1,2000}', re.I)
LATEST = 4e9  # Seconds: a date past it is none (a time in milliseconds)
MANY = 10 ** 6


def moment(value):
    value = number(value)
    return int(value * 1000) if value is not None and 0 < value < LATEST else 0


def link(value):
    return value.strip() if isinstance(value, str) and LINK.fullmatch(value.strip()) else ''


def once(found):
    """The rows with each its own key: the list tells them apart by it."""
    seen = {}
    for one in found:
        seen[one['key']] = seen.get(one['key'], 0) + 1
        if seen[one['key']] > 1:
            one['key'] += f'\n{seen[one["key"]]}'
    return found


def asked(raw, *acts):
    """What it takes, of the acts the shell knows for one of its kind, and the one that waits."""
    return {'can': [act for act in acts if act in listed(raw.get('can'))], 'pending': raw.get('pending') if raw.get('pending') in acts else ''}


def song(at):
    def made(raw):
        if not isinstance(raw, dict) or not text(raw.get('title')) and not text(raw.get('artist')):
            return None
        artist, title = text(raw.get('artist')), text(raw.get('title'))
        return {'key': f'{artist}\n{title}', 'artist': artist, 'title': title, 'at': moment(raw.get(at))}
    return made


def missing(url):
    """A song of the playlist at url that never arrived. Its key holds the playlist's: two can lack one song."""
    def made(raw):
        found = song('at')(raw)
        id = text(raw.get('id')) if found else ''
        return found and {**found, 'id': id, 'list': url, **asked(raw if id and url else {}, 'search'), 'key': f'{url}\n{id or found["key"]}'}
    return made


def followed(raw):
    if not isinstance(raw, dict) or not text(raw.get('name')) and not link(raw.get('url')):
        return None
    playlist, tracks = text(raw.get('playlist')), raw.get('tracks')
    return {'key': link(raw.get('url')) or text(raw.get('name')), 'name': text(raw.get('name')), 'url': link(raw.get('url')),
            'playlist': playlist if PLAYLIST.fullmatch(playlist) else '', 'tracks': 0 if tracks == 0 and type(tracks) is int else whole(tracks, MANY),
            'coming': once(rows(raw.get('coming'), song('since'))), 'missing': once(rows(raw.get('missing'), missing(link(raw.get('url'))))),
            **asked(raw if link(raw.get('url')) else {}, 'unfollow')}


def handed(raw):
    if not isinstance(raw, dict) or not link(raw.get('url')):
        return None
    return {'key': link(raw['url']), 'url': link(raw['url']), 'at': moment(raw.get('at')), 'why': text(raw.get('why'))}


def wanted(raw):
    if not isinstance(raw, dict) or not text(raw.get('id')):
        return None
    percent = number(raw.get('percent'))
    return {'key': text(raw['id']), 'artist': text(raw.get('artist')), 'title': text(raw.get('title')), 'format': text(raw.get('format')), 'state': text(raw.get('state')),
            'percent': int(percent) if percent is not None and 0 <= percent <= 100 else None, 'searched': moment(raw.get('searched')),
            **asked(raw, 'forget', 'search')}


def swapped(raw):
    made = song('at')(raw)
    return made and {**made, 'from': text(raw.get('from')), 'to': text(raw.get('to'))}


def last(raw):
    return {'at': moment(raw.get('at')), 'ok': raw.get('ok') is True} if isinstance(raw, dict) else None


def table(value):
    return value if isinstance(value, dict) else {}


def whole_answer(raw):
    if 'followed' not in raw or 'better' not in raw:  # A sign-in page's JSON, or another service's
        return None
    checked, inbox, better = table(raw.get('checked')), table(raw.get('inbox')), raw.get('better')
    counts = table(table(better).get('counts'))
    return {'checked': {name: last(checked.get(name)) for name in ('followed', 'better')},
            'followed': once(rows(raw['followed'], followed)) if isinstance(raw['followed'], list) else None,
            'waiting': once(rows(inbox.get('waiting'), handed)), 'refused': once(rows(inbox.get('refused'), handed)) if isinstance(raw.get('inbox'), dict) else None,
            'counts': {state: many for state, many in counts.items() if type(many) is int and 0 <= many <= MANY},
            'songs': list({one['key']: one for one in rows(better.get('songs'), wanted)}.values()) if isinstance(better, dict) else None,
            'swapped': once(rows(better.get('swapped'), swapped)) if isinstance(better, dict) else None}


# ---- The commands ----
def list_requests(base):
    return read(KEPT, base, '/api/requests', whole_answer)


def act(base, where, given):
    if where not in PATHS:
        sys.exit(__doc__)
    status, said = post(base, PATHS[where], json.loads(given))
    if status == 400 and b'"link"' in said:
        raise Failure('link', 'not a link to a playlist')
    if status == 404 and where == 'followed' and 'id' in json.loads(given) and b'"list"' in said:
        raise Failure('list', 'the playlist is not followed')
    if status != 204:
        raise refusal(status, base)
    return {}


def main(args):
    run(KEPT, {'list': (list_requests, 2), 'act': (act, 4)}, __doc__, args)


if __name__ == '__main__':
    main(sys.argv[1:])
