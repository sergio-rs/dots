"""What the scripts that speak to a requests service of the user's own share (book_requests.py, music_requests.py): asking it
with no key and following no redirect, what each refusal is, the answer kept while it is the same, and each field of what
it said taken as its type.
"""
import http.client
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

import library
from homeserver import Failure

TIMEOUT = 15
CLIENT = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64)'}  # Nothing of whose it is; AniList refuses Python's own
MOST = 4 * 1024 * 1024  # Bytes of an answer read
REFUSALS = {400: 'invalid', 401: 'rejected', 403: 'rejected', 404: 'gone', 409: 'mismatch', 429: 'busy', 503: 'busy'}


class Stays(urllib.request.HTTPRedirectHandler):
    """A redirect is a refusal: followed, a sign-in page would say 200 to an answer nobody took."""
    def redirect_request(self, *args):
        return None


opener = urllib.request.build_opener(Stays)


def ask(url, headers, data=None):
    """(status, body, headers) of a request, whatever its status; Failure when nothing answers."""
    try:
        with opener.open(urllib.request.Request(url, data, {**CLIENT, **headers}), timeout=TIMEOUT) as response:
            return response.status, response.read(MOST), response.headers
    except urllib.error.HTTPError as error:
        with error:
            try:
                return error.code, error.read(MOST), error.headers
            except (OSError, http.client.HTTPException):  # Cut short: its status is what counts
                return error.code, b'', error.headers
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError):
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


# ---- The service ----
def kept(name, base):
    try:
        answer = json.loads((library.CACHE / f'{name}.json').read_text())
        answer.pop('at', None)  # library.keep's, and put anew
        return answer if answer['base'] == base else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def read(name, base, path, make):
    """What the service at base says at path, as `make` has it, or what was kept while it says that is the same. `make`
    answers None for what is no answer of its (a sign-in page's JSON, or another service's)."""
    base = base.rstrip('/')
    before = kept(name, base)
    url = base + path
    status, body, headers = ask(url, {'Accept': 'application/json', **({'If-None-Match': before['etag']} if before and before['etag'] else {})})
    if status == 304 and before:
        return before
    if status != 200:
        raise refusal(status, url)
    made = make(parsed(body, url))
    if made is None:
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(url).netloc)
    return {'base': base, 'etag': headers.get('ETag') or '', **made}


def post(base, path, body):
    """(status, body) of what is sent, as the service's own page would; a sign-in page says 200, and only 204 is taken."""
    base = base.rstrip('/')
    whole = urllib.parse.urlsplit(base)
    status, said, _ = ask(base + path, {'Content-Type': 'application/json', 'Origin': f'{whole.scheme}://{whole.netloc}'}, json.dumps(body).encode())
    return status, said


def run(name, commands, usage, args):
    """One command, its answer on stdout, and a good list kept under `name`."""
    if not args or args[0] not in commands or len(args) != commands[args[0]][1]:
        sys.exit(usage)
    try:
        answer = {'error': '', 'state': 'ok', **commands[args[0]][0](*args[1:])}
    except Failure as failure:
        answer = {'state': failure.state, 'error': failure.error}
    print(json.dumps(answer), flush=True)
    if args[0] != 'list' or answer['state'] != 'ok':
        return
    library.land()
    sys.stdout.close()
    library.keep(name, answer)
    if library.used:
        library.prune()


# ---- What it said, each field of its type ----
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
