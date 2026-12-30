#!/usr/bin/env python3
"""The books and manga asked for, from the library's requests service (docs/library-requests.md says what one answers): what
the Read tab's Requests page shows, as JSON on stdout.

    book_requests.py list <service URL>
    book_requests.py act <service URL> <act, as JSON>
    book_requests.py find <words>

list only reads, and asks with If-None-Match: what was kept is the answer while the service says it is the same. Every
answer has "state" and "error". list: {"base", "etag", "checked" (ISO, or ""), "counts" ({state: how many}), "need", "way",
"lost" ([row] each), "arrived", "followed", "lists", "waiting"}, each field there and of its type whatever the service
said. A row is {"key" (its id there), "kind" ("book" or "manga"), "title" (a manga's series), "volume" (or null), "author",
"state", "answered" (the act that waits for it, or ""), "coverUrl", "coverId", "cover", "by" (names: an account's part before its @), "from" ("", "series" or "lists"),
"ahead", "copy", "copies" (numbers, or null), "why" ([code]), "tried" (ISO, or ""), "choices" ([copy])}, a copy {"md5", "file",
"title", "publisher", "format", "size", "pages", "px", "words", "translator", "year", "text", "look" (how many pictures),
"refused", "reasons" ([[code, fact...]])}. Covers the cache lacks come after it, as {"covers": {coverId: file}}.

act sends one answer or request, as it is given and with whom it is for. "state" is "ok" once the service took it, which is
not yet done; "invalid" (400), "rejected" (403), "mismatch" (409, somebody else is signed in), "busy" (503) or "unreachable",
when it may have arrived all the same. It is the one command that writes, and nothing here sends it twice.

find asks Open Library for books and AniList for manga, with the words and nothing else: {"items": [{"key", "kind",
"name", "names" (all it is known by), "author", "last" (a finished manga's volumes, or null), "foreign" (no edition in
EDITIONS' language), "cover" (a URL)}], "sources": {"books", "manga": {"state", "error"}}}.
"""
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import library
from homeserver import Failure

KEPT = 'read-requests'
TIMEOUT = 15
CLIENT = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)'}  # Nothing of whose it is; AniList refuses Python's own
MOST = 4 * 1024 * 1024  # Bytes of an answer read
COVER = re.compile(r'https://(?:covers\.openlibrary\.org|s4\.anilist\.co)/[A-Za-z0-9_./-]{1,200}')  # The catalogues' own, where every cover is from
KEEPER = re.compile(r'https://(?:[a-z0-9-]+\.)*archive\.org/.*')  # Open Library's covers are there, and it redirects to them
MARK = re.compile(r'[0-9a-f]{32}')  # A copy, or its file, as the service names them
REFUSALS = {400: 'invalid', 401: 'rejected', 403: 'rejected', 409: 'mismatch', 429: 'busy', 503: 'busy'}
BOOKS, MANGA = 'https://openlibrary.org/search.json', 'https://graphql.anilist.co'
EDITIONS = ('es', 'spa')  # The language whose editions are looked for first, by its two codes
ANSWERS = ('approve', 'drop', 'retry')
SEARCHED = 8  # Results of each catalogue
VOLUMES = 999  # More is no count of a series'
MANGA_QUERY = '''query($q:String){Page(perPage:%d){media(search:$q,type:MANGA,isAdult:false,format_in:[MANGA,ONE_SHOT],sort:SEARCH_MATCH){
id title{romaji english} synonyms volumes status coverImage{large} staff(perPage:2,sort:RELEVANCE){nodes{name{full}}}}}}''' % SEARCHED


class Stays(urllib.request.HTTPRedirectHandler):
    """A redirect is a refusal: followed, a sign-in page would say 200 to an answer nobody took."""
    def redirect_request(self, *args):
        return None


class Covers(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, asked, answer, code, message, headers, url):
        return super().redirect_request(asked, answer, code, message, headers, url) if KEEPER.fullmatch(url) else None


opener = urllib.request.build_opener(Stays)
covers = urllib.request.build_opener(Covers)


def fetch_cover(url, headers):
    """The picture at a cover's address; None when it can't be had or is too large to be one."""
    try:
        with covers.open(urllib.request.Request(url, headers=headers), timeout=TIMEOUT) as response:
            data = response.read(MOST + 1)
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return data if len(data) <= MOST else None


def ask(url, headers, data=None):
    """(status, body, headers) of a request, whatever its status; Failure when nothing answers."""
    try:
        with opener.open(urllib.request.Request(url, data, {**CLIENT, **headers}), timeout=TIMEOUT) as response:
            return response.status, response.read(MOST), response.headers
    except urllib.error.HTTPError as error:
        with error:
            return error.code, b'', error.headers
    except (urllib.error.URLError, OSError, ValueError):
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(url).netloc)


def refusal(status, url):
    host = urllib.parse.urlsplit(url).netloc
    kind = 'rejected' if 300 <= status < 400 else REFUSALS.get(status, 'unreachable')
    return Failure(kind, f'{host} answered {status}')


def answered(url, headers, data=None):
    """A JSON object from a server, or Failure."""
    status, body, _ = ask(url, headers, data)
    if status != 200:
        raise refusal(status, url)
    return parsed(body, url)


def parsed(body, url):
    try:
        found = json.loads(body)
    except ValueError:
        found = None
    if not isinstance(found, dict):
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(url).netloc)
    return found


# ---- What the service said, each field of its type ----
def text(value):
    return str(value).strip() if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ''


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def whole(value, most):
    return value if type(value) is int and 0 < value <= most else None


def listed(value):
    return value if isinstance(value, list) else []


def rows(value, make):
    return [made for made in map(make, listed(value)) if made]


def picture(value):
    return value if isinstance(value, str) and COVER.fullmatch(value) else ''


def mark(value):
    return value if isinstance(value, str) and MARK.fullmatch(value) else ''


def copy(raw):
    if not isinstance(raw, dict):
        return None
    reasons = [[text(part) for part in reason] for reason in listed(raw.get('reasons')) if isinstance(reason, list) and reason]
    return {**{name: text(raw.get(name)) for name in ('title', 'publisher', 'format', 'size', 'px', 'translator', 'year', 'text')},
            **{name: number(raw.get(name)) for name in ('pages', 'words')}, 'md5': mark(raw.get('md5')), 'file': mark(raw.get('file')),
            'look': int(number(raw.get('look')) or 0), 'refused': raw.get('refused') is True, 'reasons': reasons}


def row(raw):
    if not isinstance(raw, dict) or not text(raw.get('id')):
        return None
    by = raw.get('by') if isinstance(raw.get('by'), list) else [raw.get('by')]
    return {'key': text(raw['id']), 'kind': 'manga' if raw.get('kind') == 'manga' else 'book', 'title': text(raw.get('series')) or text(raw.get('title')),
            'volume': number(raw.get('volume')), 'author': text(raw.get('author')), 'state': text(raw.get('state')), 'answered': raw.get('answered') if raw.get('answered') in ANSWERS else '', 'cover': '',
            'coverUrl': picture(raw.get('cover')), 'coverId': '', 'by': [who.split('@')[0] for who in map(text, by) if who],
            'from': text(raw.get('from')), **{name: number(raw.get(name)) for name in ('ahead', 'copy', 'copies')},
            'why': [text(code) for code in listed(raw.get('why')) if text(code)], 'tried': text(raw.get('tried')), 'choices': rows(raw.get('choices'), copy)}


def arrival(raw):
    if not isinstance(raw, dict) or number(raw.get('id')) is None:
        return None
    return {'key': str(raw['id']), 'seriesId': raw['id'], 'kind': 'manga' if raw.get('kind') == 'manga' else 'book', 'title': text(raw.get('name')),
            'author': text(raw.get('author')), 'newest': number(raw.get('newest')), 'added': text(raw.get('added'))}


def press(raw):
    if not isinstance(raw, dict) or not text(raw.get('act')):
        return None
    return {'act': text(raw['act']), 'id': text(raw.get('id')), 'kind': 'manga' if raw.get('series') else 'book',
            'title': text(raw.get('series')) or text(raw.get('title')), 'author': text(raw.get('author')), 'by': text(raw.get('by')).split('@')[0]}


def followed(raw):
    return {'key': text(raw['series']), 'title': text(raw['series']), 'last': number(raw.get('last'))} if isinstance(raw, dict) and text(raw.get('series')) else None


def filled(raw):
    return {'key': text(raw['id']), 'title': text(raw.get('name')), 'titles': int(number(raw.get('titles')) or 0)} if isinstance(raw, dict) and text(raw.get('id')) else None


def desk(raw):
    counts = raw.get('counts') if isinstance(raw.get('counts'), dict) else {}
    return {'checked': text(raw.get('checked')), 'counts': {state: many for state, many in counts.items() if number(many) is not None},
            **{name: rows(raw.get(name), row) for name in ('need', 'way', 'lost')}, 'arrived': rows(raw.get('arrived'), arrival),
            'followed': rows(raw.get('followed'), followed), 'lists': rows(raw.get('lists'), filled), 'waiting': rows(raw.get('waiting'), press)}


# ---- The commands ----
def kept(base):
    try:
        answer = json.loads((library.CACHE / f'{KEPT}.json').read_text())
        answer.pop('at', None)  # library.keep's, and put anew
        return answer if answer['base'] == base else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def list_requests(base):
    base = base.rstrip('/')
    before = kept(base)
    url = f'{base}/api/desk'
    status, body, headers = ask(url, {'Accept': 'application/json', **({'If-None-Match': before['etag']} if before and before['etag'] else {})})
    if status == 304 and before:
        answer = before
    elif status == 200:
        found = parsed(body, url)
        if not isinstance(found.get('need'), list):  # A sign-in page's JSON, or another service's
            raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(url).netloc)
        answer = {'base': base, 'etag': headers.get('ETag') or '', **desk(found)}
    else:
        raise refusal(status, url)
    for one in answer['need'] + answer['way'] + answer['lost']:
        if one['coverUrl']:
            cover(one)
    return answer


def cover(one):
    """The row with its cover: the cache's now, or fetched once the answer is out."""
    name = urllib.parse.urlsplit(one['coverUrl']).path
    one['coverId'] = one['coverUrl']  # Shared by the volumes of one series, so it's fetched once

    def fetch():
        return library.cached(KEPT, name, one['coverUrl'], CLIENT, fetch_cover)
    there = (library.CACHE / KEPT / library.filed(name)).exists()
    library.covered(one, one['coverId'], fetch() if there else '', None if there else fetch)


def act(base, given):
    base = base.rstrip('/')
    whole = urllib.parse.urlsplit(base)
    url = f'{base}/api/act'
    body = json.dumps({**json.loads(given), 'for': ''}).encode()  # "": the library's owner, whose desktop this is
    status, _, _ = ask(url, {'Content-Type': 'application/json', 'Origin': f'{whole.scheme}://{whole.netloc}'}, body)
    if status != 204:  # A sign-in page says 200
        raise refusal(status, url)
    return {}


def plain(name):
    """A name as it is compared: with no accents, capitals or marks (ReadRequests.plain)."""
    bare = ''.join(c for c in unicodedata.normalize('NFKD', name) if not unicodedata.combining(c)).lower()
    return ' '.join(re.sub(r'[\W_]+', ' ', bare).split())


def latin(name):
    return bool(name) and all(c < '\u0250' or '\u2000' <= c <= '\u206f' for c in name)


def manga(words):
    data = json.dumps({'query': MANGA_QUERY, 'variables': {'q': words}}).encode()
    found = answered(MANGA, {'Content-Type': 'application/json', 'Accept': 'application/json'}, data)
    items, typed = [], plain(words)
    for media in found['data']['Page']['media']:
        names = [name for name in (media['title'].get('english'), media['title'].get('romaji'), *(media.get('synonyms') or [])) if latin(name)]
        if not names:
            continue
        # Asked for by the name it was looked for by, when that is one of its own
        name = next((n for n in names if plain(n) == typed), None) or next((n for n in names if plain(n).startswith(typed)), names[0])
        staff = dict.fromkeys(node['name']['full'] for node in (media.get('staff') or {}).get('nodes') or [] if node['name'].get('full'))
        items.append({'key': f"m{media['id']}", 'kind': 'manga', 'name': name, 'names': names, 'author': ', '.join(staff),
                      'last': whole(media.get('volumes'), VOLUMES) if media.get('status') == 'FINISHED' else None, 'foreign': False, 'cover': picture((media.get('coverImage') or {}).get('large'))})
    return items


def books(words):
    fields = 'key,title,author_name,cover_i,editions,editions.title,editions.language,editions.cover_i'
    found = answered(f'{BOOKS}?' + urllib.parse.urlencode({'q': words, 'lang': EDITIONS[0], 'limit': SEARCHED, 'fields': fields}), {'Accept': 'application/json'})
    items = []
    for work in found['docs']:
        edition = next(iter((work.get('editions') or {}).get('docs') or []), {})
        ours = EDITIONS[1] in (edition.get('language') or [])
        names = [bare(name) for name in ((edition.get('title') if ours else None), work.get('title')) if name]
        authors = work.get('author_name') or []
        author = next(filter(latin, authors), next(iter(authors), ''))
        if not author or not names or not latin(names[0]):
            continue
        cover = (edition.get('cover_i') if ours else None) or work.get('cover_i')
        items.append({'key': work['key'], 'kind': 'book', 'name': names[0], 'names': names, 'author': author, 'last': None, 'foreign': not ours,
                      'cover': f'https://covers.openlibrary.org/b/id/{cover}-M.jpg' if type(cover) is int and cover > 0 else ''})
    return items


def bare(title):
    """A title with no "[Paperback]" or "(Classics)" after it."""
    return re.sub(r'\s*[\[(].*$', '', title, flags=re.S).strip() or title


def worth(found):
    """The manga, then the books with an edition in our language, or all where none has one; not a manga's single volumes,
    which Open Library lists as books; and each once."""
    artists = [plain(name) for item in found if item['kind'] == 'manga' for name in item['author'].split(', ') if plain(name)]
    novels = [item for item in found if item['kind'] == 'book' and not any(artist in plain(item['author']) for artist in artists)]
    ours = [item for item in novels if not item['foreign']]
    once = {}
    for item in [item for item in found if item['kind'] == 'manga'] + (ours or novels):
        once.setdefault((item['kind'], plain(item['name']), plain(item['author'])), item)
    return list(once.values())


def find(words):
    def look(catalogue):
        try:
            return catalogue(words), {'state': 'ok', 'error': ''}
        except Failure as failure:
            return [], {'state': failure.state, 'error': failure.error}
        except (KeyError, TypeError, AttributeError):  # Not the answer it gives
            return [], {'state': 'unreachable', 'error': 'an answer that could not be read'}

    with ThreadPoolExecutor(2) as pool:
        (some, manga_state), (more, books_state) = pool.map(look, (manga, books))
    return {'items': worth(some + more), 'sources': {'books': books_state, 'manga': manga_state}}


def main(args):
    commands = {'list': (list_requests, 2), 'act': (act, 3), 'find': (find, 2)}
    if not args or args[0] not in commands or len(args) != commands[args[0]][1]:
        sys.exit(__doc__)
    try:
        answer = {'error': '', 'state': 'ok', **commands[args[0]][0](*args[1:])}
    except Failure as failure:
        answer = {'state': failure.state, 'error': failure.error}
    print(json.dumps(answer), flush=True)
    if args[0] != 'list' or answer['state'] != 'ok':
        return
    library.land()
    sys.stdout.close()
    library.keep(KEPT, answer)
    if library.used:
        library.prune()


if __name__ == '__main__':
    main(sys.argv[1:])
