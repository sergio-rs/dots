"""What the clipboard's preview says of a link (clipboard.py): its address in parts, and a card of what it leads to.

A link can work once, or hold a secret, so it is never opened. Only SITES are asked for a card, each through its own
public address for this, which needs no key. What is sent is an address made again from the ids in the link, so nothing
else in it (a parameter, a fragment) goes along, and a link with a user, a password or a port has no card. A request has
no cookie, follows no redirect and has a limit of size and time; a picture is only from the site's own hosts.
"""
import json
import re
from base64 import b64encode
from html.parser import HTMLParser
from typing import Callable, NamedTuple
from urllib.parse import parse_qsl, quote, unquote, urlsplit

PARTS = 50  # Parameters shown
ANSWER, PICTURE = 1_000_000, 3_000_000  # Bytes of each that are read
WAIT = 5  # Seconds without a byte; the whole is clipboard.py's to end
NOTHING = {400, 401, 404, 410}  # The site has nothing public there: how each says it (YouTube 400, GitHub 404)
TITLE, TEXT = 300, 2_000  # Characters kept of each
UNSEEN = re.compile('[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069]')  # They have no shape: a new line, or what turns the text after it around
DRAWN = ((b'\x89PNG\r\n', 'png'), (b'\xff\xd8\xff', 'jpeg'), (b'GIF8', 'gif'))


def picture_type(start):
    """The kind of picture Qt draws that starts so, '' for anything else."""
    if (start[:4], start[8:12]) == (b'RIFF', b'WEBP'):
        return 'webp'
    return next((kind for mark, kind in DRAWN if start.startswith(mark)), '')


def said(value):
    """A line of text a site answered, whatever it put there."""
    return UNSEEN.sub('', ' '.join(value.split())).strip()[:TITLE] if isinstance(value, str) else ''


def written(value):
    """And one that can have more lines."""
    return '\n'.join(UNSEEN.sub('', line) for line in value.splitlines()).strip()[:TEXT] if isinstance(value, str) else ''


class Words(HTMLParser):
    """The text of a post's first paragraph, which is all of it."""
    def __init__(self, html):
        super().__init__()
        self.text, self.inside = '', False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.inside |= tag == 'p'
        if self.inside and tag == 'br':
            self.text += '\n'

    def handle_endtag(self, tag):
        self.inside &= tag != 'p'

    def handle_data(self, data):
        if self.inside:
            self.text += data


# ---- What each site's answer says: `tall` for a picture over its title, else a post, its author first ----
def media(answer):
    by = said(answer.get('author_name'))
    return {'tall': True, 'title': said(answer['title']).removesuffix(f' by {by}'), 'by': by, 'picture': answer.get('thumbnail_url')}


def x(answer):
    return {'by': said(answer['author_name']), 'under': '@' + said(answer['author_url']).rpartition('/')[2], 'text': written(Words(answer['html']).text)}


def bluesky(answer):
    post = answer['thread']['post']
    author = post['author']
    return {'by': said(author.get('displayName')) or said(author['handle']), 'under': '@' + said(author['handle']),
            'text': written(post['record']['text']), 'picture': author.get('avatar')}


def reddit(answer):
    return {'by': 'u/' + said(answer['author_name']), 'title': said(answer['title'])}


def repository(answer):
    return {'by': said(answer['owner']['login']), 'title': said(answer['name']), 'text': written(answer.get('description')),
            'picture': answer['owner'].get('avatar_url')}


def issue(answer):  # A pull request is one too
    return {'by': said(answer['user']['login']), 'title': said(answer['title']), 'picture': answer['user'].get('avatar_url'),
            'under': '/'.join(said(answer['repository_url']).split('/')[-2:]) + f' #{int(answer["number"])}'}


def question(answer):
    if not answer['items']:  # Deleted, or never there
        return {}
    found = answer['items'][0]
    return {'by': said(found['owner'].get('display_name')), 'title': said(plain(found['title']))}


def plain(text):
    from html import unescape
    return unescape(text)


class Site(NamedTuple):
    link: str  # What a link of its looks like, past https:// and www.; its groups are the ids
    address: str  # The address made again from them
    ask: str  # Where it is asked about, the address after it; '' where the address answers by itself
    read: Callable
    pictures: tuple = ()  # The hosts of its pictures, or what they end in from a dot


OWNER, NAME = r'([A-Za-z0-9][A-Za-z0-9-]*)', r'((?!\.+(?:/|$))[\w.-]+)'
# A site's own pages, its account's too, which look like an owner's
PAGES = '(?!(?i:activate|advertise|artists|categories|charts|checkout|connect|contact|dashboard|discover|download|favorites|feed|genres|help|history|invite|jobs|legal|library|live|messages|oauth2?|pages|people|premium|privacy|pro|purchases|register|select|sets|signin|signup|stations|stream|subscriptions|support|tag|tags|terms|tracks|trending|upload|uploads|you|settings|login|logout|join|signup|sessions|orgs|organizations|enterprises|users|account|marketplace|notifications|sponsors|topics|features|apps|search|explore|collections|codespaces|gist|stars|new|about)/)'
SITES = (
    Site(r'(?:(?:m\.|music\.)?youtube\.com/(?:watch\?v=|shorts/|live/)|youtu\.be/)([\w-]{11})', 'https://www.youtube.com/watch?v={}',
         'https://www.youtube.com/oembed?format=json&url=', media, ('i.ytimg.com',)),
    Site(r'vimeo\.com/(\d+)', 'https://vimeo.com/{}', 'https://vimeo.com/api/oembed.json?width=640&url=', media, ('i.vimeocdn.com',)),
    Site(r'open\.spotify\.com/(?:intl-\w+/)?(track|album|playlist|artist|episode|show)/(\w{22})', 'https://open.spotify.com/{}/{}',
         'https://open.spotify.com/oembed?url=', media, ('.spotifycdn.com', '.scdn.co')),
    Site(rf'(?:m\.)?soundcloud\.com/{PAGES}([\w-]+/(?!sets$)(?:sets/)?[\w-]+)', 'https://soundcloud.com/{}',
         'https://soundcloud.com/oembed?format=json&url=', media, ('.sndcdn.com',)),
    Site(rf'mixcloud\.com/{PAGES}([\w-]+/[\w-]+)', 'https://www.mixcloud.com/{}/', 'https://app.mixcloud.com/oembed/?format=json&url=', media,
         ('thumbnailer.mixcloud.com',)),
    Site(r'(?:(?:mobile\.)?twitter|x)\.com/(\w{1,15})/status/(\d+)', 'https://x.com/{}/status/{}', 'https://publish.x.com/oembed?omit_script=1&dnt=true&url=', x),
    Site(r'bsky\.app/profile/([\w.:-]+)/post/(\w+)', 'https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread?depth=0&parentHeight=0&uri=at://{}/app.bsky.feed.post/{}',
         '', bluesky, ('cdn.bsky.app',)),
    Site(r'(?:old\.|new\.)?reddit\.com/r/(\w+)/comments/(\w+)(?:/[^/]*)?', 'https://www.reddit.com/r/{}/comments/{}/', 'https://www.reddit.com/oembed?format=json&url=', reddit),
    Site(rf'github\.com/{PAGES}{OWNER}/{NAME}', 'https://api.github.com/repos/{}/{}', '', repository, ('avatars.githubusercontent.com',)),
    Site(rf'github\.com/{PAGES}{OWNER}/{NAME}/(?:issues|pull)/(\d+)', 'https://api.github.com/repos/{}/{}/issues/{}', '', issue, ('avatars.githubusercontent.com',)),
    Site(r'stackoverflow\.com/(?:questions|q)/(\d+)(?:/[^/]*)?', 'https://api.stackexchange.com/2.3/questions/{}?site=stackoverflow', '', question),
)


def split(text):
    """The address a text is, None if it is anything else or one no browser takes."""
    text = text.strip()
    try:
        link = urlsplit(text) if re.fullmatch(r'https?://\S+', text, re.IGNORECASE) else None
        return link if link and link.hostname and link.port != 0 else None  # Each can refuse it too
    except ValueError:
        return None


def site_of(link):
    """The site that can be asked about it, and the address it is asked with; None for any other."""
    if link.scheme != 'https' and link.scheme != 'http' or link.netloc.lower() != link.hostname:  # A user, a password or a port
        return None
    video = next((value for name, value in parse_qsl(link.query) if name == 'v'), '') if link.path == '/watch' else ''
    address = link.hostname.removeprefix('www.') + (f'/watch?v={video}' if video else link.path.rstrip('/'))
    for site in SITES:
        ids = re.fullmatch(site.link, address, re.ASCII)
        if ids:
            made = site.address.format(*ids.groups())
            return site, site.ask + quote(made, safe='') if site.ask else made
    return None


def parts(link):
    """What a link says, to read: its site, the steps of its path and its parameters, decoded but for what has no shape."""
    def read(part):
        return UNSEEN.sub(lambda unseen: quote(unseen[0]), unquote(part))
    asked = [(read(quote(name)), read(quote(value))) for name, value in parse_qsl(link.query, keep_blank_values=True)]
    user, _, site = link.netloc.rpartition('@')
    return {'site': ('' if link.scheme == 'https' else f'{link.scheme}://') + site, 'user': read(user), 'path': [read(step) for step in link.path.split('/') if step],
            'parameters': asked[:PARTS], 'more': max(0, len(asked) - PARTS),
            'section': read(link.fragment), 'known': site_of(link) is not None}


def fetch(address, most):
    import urllib.request  # Slow to load, and only a card needs it
    from http.client import HTTPException

    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *asked):
            return None  # An error, as any other answer that isn't what was asked for
    try:
        with urllib.request.build_opener(Stay).open(address, timeout=WAIT) as response:
            data = response.read(most + 1)
    except HTTPException as why:  # Cut short, or not HTTP at all
        raise OSError('no answer') from why
    if len(data) > most:
        raise ValueError('too large')
    return data


def drawing(address, hosts):
    """A picture as an address that holds it, so it is in no file; '' if it isn't one of the site's, or can't be had."""
    try:
        link = urlsplit(address if isinstance(address, str) else '')
        if link.scheme != 'https' or not any(re.fullmatch((r'[\w.-]*\w' if host[0] == '.' else '') + re.escape(host), link.netloc) for host in hosts):
            return ''
        data = fetch(address, PICTURE)
    except (OSError, ValueError):
        return ''
    kind = picture_type(data[:12])
    return f'data:image/{kind};base64,{b64encode(data).decode()}' if kind else ''


def card(text):
    """What a link's site says it leads to, None if that is nothing. Raises OSError or ValueError if it can't be known now."""
    from urllib.error import HTTPError
    link = split(text)
    found = site_of(link) if link else None
    if not found:
        return None
    site, address = found
    try:
        answer = json.loads(fetch(address, ANSWER))
    except HTTPError as why:
        if why.code in NOTHING:
            return None
        raise
    try:
        said_there = {'tall': False, 'title': '', 'by': '', 'under': '', 'text': '', **site.read(answer)}
    except (KeyError, TypeError, AttributeError) as why:
        raise ValueError('not the answer it gives') from why
    if not said_there['title'] and not said_there['text']:
        return None
    return {**said_there, 'picture': drawing(said_there.get('picture'), site.pictures)}
