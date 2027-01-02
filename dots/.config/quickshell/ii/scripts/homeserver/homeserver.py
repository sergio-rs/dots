#!/usr/bin/env python3
"""The bar's way to the homeserver: what its widgets show, as one JSON object on stdout.

    homeserver.py status <Kuma URL> <status page slug>
    homeserver.py beszel <Beszel URL> <identity> <system name, or "" for the first> <seconds>
    homeserver.py alerts <ntfy URL> <topic>[,<topic>...] [<hours back, 24 by default>]
    homeserver.py site <the public status.json's URL>
    homeserver.py jellyfin <Jellyfin URL>
    homeserver.py ha <Home Assistant URL> <entity id>...
    homeserver.py ha-stream <Home Assistant URL> <entity id>...
    homeserver.py ha-history <Home Assistant URL> <entity id>...
    homeserver.py ha-call <Home Assistant URL> <domain.service> <entity id> [<service data as JSON>]
    homeserver.py ha-still <Home Assistant URL> <camera or image entity id>
    homeserver.py ha-live <Home Assistant URL> <camera entity id> <width in pixels> <the first decoder to try, 0 for the cheapest>
    homeserver.py downloads <Sonarr URL> <Radarr URL> <Decypharr URL>
    homeserver.py download <Sonarr or Radarr URL> <sonarr|radarr> <retry|remove> <queue id>[,<queue id>...]
    homeserver.py backrest <Backrest URL>
    homeserver.py backrest-backup <Backrest URL> <plan id>
    homeserver.py ntfy-action <ntfy URL> <an http action of a message, as alerts gives it, as JSON>
    homeserver.py ntfy-clear <ntfy URL> <topic> <sequence id>

Every answer has a "state": "ok", "not_configured" (no token in the keyring), "rejected" (the
token was refused), or "unreachable" (no answer within TIMEOUT, off the tailnet), with a short
"error" that is safe to show.  status gives each check once, whatever its groups: its state (KUMA_STATES, or "old" when
its last beat is long past, "none" before its first; one last seen down stays "down", and "stopped"), since when (ms;
"whole" when that is as far back as its beats go without a gap, so it may be longer), and its beats as strips of STRIP_SLOTS letters: "strip" over the window every check shares ("from" to
"to"), "own" over its own, which starts at its own "from".  alerts prints one line per ntfy message instead, as they come
(and {"cleared": sequence id, "topic"} when ntfy clears or deletes one), and keeps reconnecting until its stdin closes, that is when the shell does.  beszel prints the
machine's stats every <seconds>, and at once for each empty line on its stdin, until it closes; a line saying "history"
is answered with one marked "of": "history", the last HISTORY_HOURS as Beszel's 20-minute averages, null where it has none.  ha-stream prints ha's
answer at once and again after each change, live over Home Assistant's WebSocket API, and exits when the connection
drops (after a line with its state) or its stdin closes.  ha-history gives each entity's last HISTORY_HOURS as
HISTORY_POINTS readings, null where it had none (the Home tab's trend lines).  ha-call calls one of HOME_ASSISTANT_SERVICES for an entity
of homeAssistant.sections or homeAssistant.card (fork.json), of the service's domain, with data of the service's shape;
anything else is "refused" before Home Assistant is asked.  ha-still saves a camera's latest still or an image
entity's picture (a robot's map) into $XDG_RUNTIME_DIR, for a camera or image of those sections or a vacuum entry's
"map", and answers its "path"; anything else is "refused" before Home Assistant is asked.  ha-live plays the camera an
entry of those names as its "live": it reads Home Assistant's low-latency HLS, has ffmpeg decode it, and prints the
"path" of a pipe with the pictures (raw, that wide, no sound), the "decoder" (vaapi, cuda or software) and its "place" in
the order they're tried, then a line of state "part" for each second of video it hands on, until the video ends or its stdin closes.  The stream's address holds a token, so it stays in this process.

downloads answers for each of its three sources apart ("sources": {name: {state, error}}), so
one without a token or out of reach leaves the others' items; a Sonarr or Radarr item carries
its queue "ids", for download.  download takes a failed or stuck download out of Sonarr's or Radarr's queue:
retry also blocks that release and has them look for another, remove only drops it.

The Homeserver card's three writes, each answering {"state": "ok"} once it was taken, or why not:
backrest-backup starts a plan's backup now (it only starts: the backup reports in backrest later), with the
same Backrest login as backrest.  ntfy-action sends a message's http button (its method, POST by default, ntfy's
own headers of its headers, and its body) to its url, and only to the ntfy server itself (its scheme, host and port,
and under its URL's path): any other is "refused" before anything is sent.  ntfy-clear marks a message read and dismissed (PUT <topic>/<sequence id>/clear,
the card's Done), and every subscriber gets it as a message_clear, so the phone drops it too.  ntfy needs
no login here, as alerts reads it without one: if it refuses (401 or 403) the answer says a token is what's
missing.

The Jellyfin, Home Assistant, Sonarr and Radarr tokens, Beszel's password and the Backrest
and Decypharr logins ("user:password") are read from the keyring here (secret-tool, service
illogical-impulse-bar, account jellyfin, home-assistant, sonarr, radarr, beszel, backrest or
decypharr), so none reaches QML or a file; Beszel's and Decypharr's session tokens live in this
process alone.
"""
import base64
import glob
import gzip
import hashlib
import http.client
import http.cookiejar
import json
import os
import queue
import re
import resource
import select
import signal
import socket
import ssl
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone

TIMEOUT = 4
# ntfy sends a keepalive about every 45 s: a stream silent for longer is a dead connection.
STREAM_TIMEOUT = 90
SECRET_SERVICE = 'illogical-impulse-bar'
RETRY = 30
ADDED = 6  # Rows of what came in lately
ADDED_DAYS = 7  # How far back a series' new episodes count
TICKS_PER_SECOND = 10_000_000
CONTINUING = 12  # Covers of what to watch next, as many as the Watch tab's rows
POSTER_HEIGHT = 300  # Twice the media card's cover (150 px tall), for a sharp one at scale 2
HISTORY_HOURS = 24
HISTORY_POINTS = 48
HISTORY_TIMEOUT = 15  # A day of changes takes Home Assistant's recorder longer than a state read
BACKREST_OPERATIONS = 500  # The latest operations read, enough for each plan's last backup
# What the card needs of a message's button (ntfy's action fields)
ACTION_FIELDS = ('action', 'label', 'url', 'method', 'headers', 'body', 'clear')
# Backrest's statuses for a backup that ran to its end; one the user cancelled says nothing.
BACKUP_DONE = {'STATUS_SUCCESS': True, 'STATUS_WARNING': True, 'STATUS_ERROR': False, 'STATUS_SYSTEM_CANCELLED': False}


KUMA_STATES = {0: 'down', 1: 'up', 2: 'pending', 3: 'maintenance'}
STRIP_SLOTS = 50
STRIP_LETTERS = {'down': 'd', 'pending': 'p', 'maintenance': 'm', 'up': 'u'}  # Worst first: a slot says its worst beat
GAP = 2.5  # Of its own intervals: with no beat for longer, nothing is known of a check
OLD_AFTER = 5 * 60_000  # A check this long (ms) and three of its own intervals without a beat isn't being checked
BESZEL_STEP = 20 * 60_000  # Its 20m averages, the finest it keeps for a whole day


class Failure(Exception):
    def __init__(self, state, error, code=None):
        super().__init__(error)
        self.state = state
        self.error = error
        self.code = code  # The HTTP status the server answered, when it answered one


class OwnOrigin(urllib.request.HTTPRedirectHandler):
    """Follows a redirect to another scheme, host or port with the CARRIED headers alone: a token is for its own server.
    From http to https on the same host, at their own ports, it is the same server."""
    CARRIED = {'accept', 'accept-encoding', 'if-modified-since', 'range', 'user-agent'}  # What to keep, as each service names its token its own way

    def redirect_request(self, request, *args):
        def origin(url):
            parts = urllib.parse.urlsplit(url)
            return parts.scheme, parts.hostname, parts.port or {'http': 80, 'https': 443}.get(parts.scheme)

        followed = super().redirect_request(request, *args)
        if followed:
            (scheme, host, port), to = origin(request.full_url), origin(followed.full_url)
            if to != (scheme, host, port) and not ((scheme, port) == ('http', 80) and to == ('https', host, 443)):
                followed.headers = {name: value for name, value in followed.headers.items() if name.lower() in self.CARRIED}
        return followed


urllib.request.install_opener(urllib.request.build_opener(OwnOrigin))  # For urlopen, in every script that imports this one


def secret(account, run=subprocess.run):
    try:
        found = run(['secret-tool', 'lookup', 'service', SECRET_SERVICE, 'account', account],
                    capture_output=True, text=True, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        raise Failure('not_configured', 'secret-tool is not available')
    value = found.stdout.strip()
    if found.returncode != 0 or not value:
        raise Failure('not_configured', f'no {account} token in the keyring')
    return value


def fetch(url, headers=None, data=None, opener=None, method=None, limit=-1, timeout=TIMEOUT):
    """The answer's body (up to limit bytes) and its content type."""
    try:
        with (opener.open if opener else urllib.request.urlopen)(urllib.request.Request(url, data=data, headers=headers or {}, method=method),
                                                                  timeout=timeout) as response:
            body = response.read(limit)
            if response.headers.get('Content-Encoding', '').lower() == 'gzip':  # Only where the headers asked for it
                body = gzip.decompress(body)
            return body, response.headers.get_content_type()
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise Failure('rejected', f'the server refused the token ({error.code})', error.code)
        raise Failure('unreachable', f'the server answered {error.code}', error.code)
    except (urllib.error.URLError, OSError, ValueError, EOFError, zlib.error):
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(url).netloc)


def request(url, headers=None, data=None, opener=None, method=None, timeout=TIMEOUT):
    try:
        return json.loads(fetch(url, headers, data, opener, method, timeout=timeout)[0] or b'null')
    except ValueError:
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(url).netloc)


def utc_ms(text):
    """A UTC time as Uptime Kuma ("2026-12-24 12:00:00.123", no zone written) or PocketBase (the same and a Z) gives it, in
    ms; None for anything else."""
    try:
        return int(datetime.fromisoformat(text.removesuffix('Z')).replace(tzinfo=timezone.utc).timestamp() * 1000)
    except (AttributeError, TypeError, ValueError):
        return None


def strip(beats, interval, start, end):
    """Beats, (ms, state) in time order, as STRIP_SLOTS letters from start to end: each slot its worst beat, or the last
    one before it while that is recent enough for the check's interval, "-" with neither."""
    step = max(1, (end - start) / STRIP_SLOTS)
    letters, held, index = [], None, 0
    for slot in range(STRIP_SLOTS):
        at, until, found = start + step * slot, end + 1 if slot == STRIP_SLOTS - 1 else start + step * (slot + 1), []
        while index < len(beats) and beats[index][0] < until:
            held = beats[index]
            if held[0] >= at:
                found.append(held[1])
            index += 1
        if not found and held and at - held[0] <= GAP * interval:
            found = [held[1]]
        letters.append(next((letter for state, letter in STRIP_LETTERS.items() if state in found), '-'))
    return ''.join(letters)


def kuma_check(monitor, heartbeats, uptime, now):
    """A check of the status page and its beats, (ms, state), for strip()."""
    known = [(at, KUMA_STATES[beat['status']], beat) for beat in heartbeats
             if (at := utc_ms(beat.get('time'))) is not None and beat.get('status') in KUMA_STATES]
    beats = [(at, state) for at, state, _ in known]
    check = {'id': monitor['id'], 'name': monitor['name'], 'state': 'none', 'since': 0, 'whole': False, 'checked': 0, 'message': '',
             'uptime': uptime, 'ping': None, 'stopped': False, 'from': 0, 'own': '', 'lastDown': None}
    if not beats:
        return check, beats, 0
    interval = statistics.median([later[0] - at[0] for at, later in zip(beats, beats[1:])] or [60_000])
    # The runs of one state, the retries before a failure being part of it: that is when it stopped answering. A gap ends
    # one too, and what comes after it is "whole": it may have begun in the gap
    runs = []
    for at, state in beats:
        failing = state in ('down', 'pending')
        whole = not runs or at - runs[-1]['to'] > GAP * interval
        if whole or (runs[-1]['state'] != state and not (failing and runs[-1]['failing'])):
            runs.append({'state': state, 'failing': failing, 'down': False, 'from': at, 'whole': whole})
        runs[-1]['to'] = at
        runs[-1]['down'] = runs[-1]['down'] or state == 'down'
    checked, state, last = known[-1]
    ended = [{'from': run['from'], 'to': run['to'] if after['whole'] else after['from'], 'whole': run['whole'] or after['whole']}
             for run, after in zip(runs, runs[1:]) if run['down']]
    pings = [beat['ping'] for _, _, beat in known if isinstance(beat.get('ping'), (int, float))]
    check.update(state=state, since=runs[-1]['from'], whole=runs[-1]['whole'], checked=checked, message=last.get('msg') or '',
                 ping=round(statistics.median(pings)) if pings else None, own=strip(beats, interval, beats[0][0], checked),
                 lastDown=ended[-1] if ended else None)
    check['from'] = beats[0][0]
    if now - checked > max(OLD_AFTER, 3 * interval):
        check.update({'stopped': True} if state == 'down' else {'stopped': True, 'state': 'old', 'since': checked, 'whole': False})
    return check, beats, interval


def status(base, slug):
    base = base.rstrip('/')
    page = request(f'{base}/api/status-page/{slug}')
    history = request(f'{base}/api/status-page/heartbeat/{slug}')
    now = time.time() * 1000
    monitors = {monitor['id']: monitor for group in page.get('publicGroupList') or [] for monitor in group.get('monitorList') or []}
    checks = [kuma_check(monitor, (history.get('heartbeatList') or {}).get(str(key)) or [],
                         (history.get('uptimeList') or {}).get(f'{key}_24'), now) for key, monitor in monitors.items()]
    # The window they share: up to the newest beat, as long as most checks' own (a slower check's hundred beats reach
    # further back, a new one's not as far)
    spans = [beats[-1][0] - beats[0][0] for _, beats, _ in checks if beats]
    end = max((beats[-1][0] for _, beats, _ in checks if beats), default=0)
    start = end - int(statistics.median_low(spans)) if spans else 0
    for check, beats, interval in checks:
        check['strip'] = strip(beats, interval, start, end)
    found = [check for check, _, _ in checks]
    return {'monitors': found, 'down': sum(check['state'] == 'down' for check in found), 'from': start, 'to': end,
            'strip': ''.join(next((letter for letter in STRIP_LETTERS.values() if letter in slot), '-')
                             for slot in zip(*(check['strip'] for check in found)))}


def beszel_login(base, identity):
    if not identity:
        raise Failure('not_configured', 'no Beszel identity in fork.json (bar.homeserver.beszel.identity)')
    body = json.dumps({'identity': identity, 'password': secret('beszel')}).encode()
    try:
        return request(f'{base}/api/collections/users/auth-with-password', {'Content-Type': 'application/json'}, body)['token']
    except Failure as failure:
        # PocketBase answers a wrong password with 400.
        if failure.error.endswith('400'):
            raise Failure('rejected', 'Beszel refused the login')
        raise


def beszel_system(base, headers, name):
    systems = request(f'{base}/api/collections/systems/records?perPage=200', headers)['items']
    system = next((found for found in systems if not name or found['name'] == name), None)
    if system is None:
        raise Failure('not_configured', f'Beszel has no system called {name}' if name else 'Beszel has no systems')
    return system


def beszel_stats(base, token, name):
    headers = {'Authorization': token}
    system = beszel_system(base, headers, name)
    query = urllib.parse.urlencode({'perPage': 1, 'sort': '-created', 'filter': f"system='{system['id']}'&&type='1m'"})
    latest = request(f'{base}/api/collections/system_stats/records?{query}', headers)['items']
    info, stats = system.get('info') or {}, (latest[0]['stats'] if latest else {})
    load = info.get('la') or stats.get('la') or []
    return {'name': system['name'], 'up': system.get('status') == 'up', 'cpu': info.get('cpu', stats.get('cpu', 0)),
            'memPercent': info.get('mp', stats.get('mp', 0)), 'memUsed': stats.get('mu', 0), 'memTotal': stats.get('m', 0),
            'diskPercent': info.get('dp', stats.get('dp', 0)), 'diskUsed': stats.get('du', 0), 'diskTotal': stats.get('d', 0),
            'temperature': info.get('dt', 0), 'load': load[:3], 'uptime': info.get('u', 0)}


def beszel_history(base, token, name):
    """The last HISTORY_HOURS of the machine: its CPU, memory and disk (percent), temperature (its hottest sensor) and
    1-minute load, one reading per BESZEL_STEP."""
    headers = {'Authorization': token}
    system = beszel_system(base, headers, name)
    end = int(time.time() * 1000)
    start = end - HISTORY_HOURS * 3_600_000
    since = datetime.fromtimestamp(start / 1000, timezone.utc).strftime('%Y-%m-%d %H:%M:%S.000Z')
    query = urllib.parse.urlencode({'perPage': 200, 'sort': 'created', 'skipTotal': 1, 'fields': 'created,stats',
                                    'filter': f"system='{system['id']}'&&type='20m'&&created>='{since}'"})
    records = [(at, record.get('stats') or {}) for record in request(f'{base}/api/collections/system_stats/records?{query}', headers)['items']
               if (at := utc_ms(record.get('created'))) is not None]
    slots = (end - start) // BESZEL_STEP
    readings = {name: [None] * slots for name in ('cpu', 'memory', 'disk', 'temperature', 'load')}
    newest = max((at for at, _ in records), default=end)
    for at, stats in records:
        # Counted back from the newest, as they come a step apart: a slot's edge may fall right on one
        slot = slots - 1 - max(0, end - newest) // BESZEL_STEP - round((newest - at) / BESZEL_STEP)
        if not 0 <= slot < slots:
            continue
        for key, value in (('cpu', stats.get('cpu')), ('memory', stats.get('mp')), ('disk', stats.get('dp')),
                           ('temperature', max((stats.get('t') or {}).values(), default=None)), ('load', (stats.get('la') or [None])[0])):
            readings[key][slot] = value if isinstance(value, (int, float)) else None
    return dict(readings, **{'from': start, 'to': end})


def beszel(base, identity, name, seconds):
    """The machine's stats every <seconds>, and what each line on stdin asks for. The session token is
    kept here, logging in again when Beszel refuses it (expired, or the server restarted)."""
    base = base.rstrip('/')
    asked = queue.Queue()

    def listen():
        for line in sys.stdin:
            asked.put(line.strip())
        os._exit(0)

    threading.Thread(target=listen, daemon=True).start()
    token = None

    def answer(read):
        nonlocal token
        try:
            try:
                token = token or beszel_login(base, identity)
                return dict(read(base, token, name), state='ok')
            except Failure as failure:
                if failure.state != 'rejected' or token is None:
                    raise
                token = beszel_login(base, identity)
                return dict(read(base, token, name), state='ok')
        except Failure as failure:
            if failure.state == 'rejected':
                token = None
            return {'state': failure.state, 'error': failure.error}

    due = 0
    while True:
        try:
            wanted = asked.get(timeout=max(0, due - time.monotonic()))
        except queue.Empty:
            wanted = ''
        if wanted == 'history':
            print(json.dumps(dict(answer(beszel_history), of='history')), flush=True)
            continue
        print(json.dumps(answer(beszel_stats)), flush=True)
        due = time.monotonic() + float(seconds)


def jellyfin(base):
    base = base.rstrip('/')
    headers = {'Authorization': f'MediaBrowser Token="{secret("jellyfin")}"'}
    sessions = request(f'{base}/Sessions?ActiveWithinSeconds=960', headers)
    watching = []
    for session in sessions:
        item = session.get('NowPlayingItem')
        if not item:
            continue
        ticks = item.get('RunTimeTicks') or 0
        position = (session.get('PlayState') or {}).get('PositionTicks') or 0
        season, number = item.get('ParentIndexNumber'), item.get('IndexNumber')
        watching.append({'id': session.get('Id', ''), 'user': session.get('UserName', ''), 'device': session.get('DeviceName', ''),
                         'series': item.get('SeriesName') or '', 'title': item.get('Name', ''),
                         'episode': f'S{season}E{number}' if season is not None and number is not None else '',
                         'paused': bool((session.get('PlayState') or {}).get('IsPaused')),
                         'progress': position / ticks if ticks else 0,
                         'left': round((ticks - position) / TICKS_PER_SECOND) if ticks else 0})
    # /Items/Latest is per user and groups a batch of episodes under their series, so one series that
    # got 287 episodes at once is one row (the plain /Items list sorted by date was only that series).
    users = request(f'{base}/Users', headers)
    user = next((found for found in users if found.get('Policy', {}).get('IsAdministrator')), users[0] if users else {})
    since = (datetime.now(timezone.utc) - timedelta(days=ADDED_DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ')
    added = []
    for item in request(f'{base}/Items/Latest?userId={user.get("Id", "")}&Limit={ADDED}&Fields=DateCreated', headers):
        if item.get('Type') not in ('Series', 'Season'):
            added.append({'id': item.get('Id', ''), 'name': item.get('SeriesName') or item.get('Name', ''), 'count': 1, 'kind': item.get('Type', ''),
                          'added': item.get('DateCreated', '')})
            continue
        # A grouped series: how many of its episodes came in lately, and when the newest did. None in that
        # time is no date rather than the series' own, which is when its first episode came in.
        episodes = request(f'{base}/Items?ParentId={item.get("Id", "")}&Recursive=true&IncludeItemTypes=Episode'
                           f'&MinDateCreated={since}&SortBy=DateCreated&SortOrder=Descending&Limit=1&Fields=DateCreated',
                           headers)
        newest = (episodes.get('Items') or [{}])[0]
        added.append({'id': item.get('Id', ''), 'name': item.get('SeriesName') or item.get('Name', ''), 'count': episodes.get('TotalRecordCount', 0),
                      'kind': 'Series', 'added': newest.get('DateCreated', '')})
    # What to watch next: what was left half way, then each series' next episode, one row per series or
    # film. A poster needs no key, so its URL goes to QML as it is; the web page opens the item.
    # A call that fails leaves its rows out, not who is watching (/UserItems/Resume is Jellyfin 10.9's).
    continuing, seen = [], set()
    user_id = user.get('Id', '')
    for path in (f'/UserItems/Resume?userId={user_id}&MediaTypes=Video&Limit={CONTINUING}',
                 f'/Shows/NextUp?userId={user_id}&Limit={CONTINUING}&EnableResumable=false'):
        try:
            listing = request(base + path, headers)
        except Failure:
            continue
        for item in listing.get('Items') or []:
            key = item.get('SeriesId') or item.get('Id')
            if key in seen or len(continuing) == CONTINUING:
                continue
            seen.add(key)
            season, number = item.get('ParentIndexNumber'), item.get('IndexNumber')
            image, tag = ((item.get('SeriesId'), item.get('SeriesPrimaryImageTag')) if item.get('SeriesPrimaryImageTag')
                          else (item.get('Id'), (item.get('ImageTags') or {}).get('Primary')))
            ticks = item.get('RunTimeTicks') or 0
            position = (item.get('UserData') or {}).get('PlaybackPositionTicks') or 0
            continuing.append({'itemId': item.get('Id', ''), 'name': item.get('SeriesName') or item.get('Name', ''),
                               'episode': f'S{season}E{number}' if item.get('SeriesName') and season is not None and number is not None else '',
                               'progress': position / ticks if ticks else 0,
                               'left': round((ticks - position) / 10**7) if 0 < position < ticks else 0,
                               'image': f'{base}/Items/{image}/Images/Primary?fillHeight={POSTER_HEIGHT}&quality=90&tag={tag}' if tag else '',
                               'url': f'{base}/web/#/details?id={item.get("Id", "")}'})
    return {'watching': watching, 'added': added, 'continuing': continuing}


def home_assistant_entry(state, attributes):
    """What the shell keeps of an entity: its state, unit and name, and the attributes some rows read."""
    entry = {'state': state, 'unit': attributes.get('unit_of_measurement', ''), 'name': attributes.get('friendly_name', '')}
    if isinstance(attributes.get('meals'), list):  # The feeder's plan for today (the next meal's sensor)
        entry['meals'] = attributes['meals']
    # What a climate's, a vacuum's and a light's rows read besides their state
    for key, name in (('current_temperature', 'current'), ('temperature', 'target'), ('battery_level', 'battery'),
                      ('min_temp', 'min'), ('max_temp', 'max'), ('target_temp_step', 'step'), ('brightness', 'brightness')):
        if isinstance(attributes.get(key), (int, float)) and not isinstance(attributes.get(key), bool):
            entry[name] = attributes[key]
    # How its state reads (a binary sensor's "on" is Open for a window), a climate's action, a select's options
    for key, name in (('device_class', 'deviceClass'), ('state_class', 'stateClass'), ('hvac_action', 'action')):
        if isinstance(attributes.get(key), str):
            entry[name] = attributes[key]
    if isinstance(attributes.get('options'), list):
        entry['options'] = [str(option) for option in attributes['options']]
    return entry


def home_assistant(base, entities):
    """The entities asked for, from one read of every state; one Home Assistant doesn't have is left out."""
    headers = {'Authorization': f'Bearer {secret("home-assistant")}'}
    wanted = set(entities)
    return {'entities': {found['entity_id']: home_assistant_entry(found.get('state', ''), found.get('attributes') or {})
                         for found in request(f'{base.rstrip("/")}/api/states', headers) or []
                         if found.get('entity_id') in wanted}}


def trend(changes, start, end, points=HISTORY_POINTS):
    """A state's changes, (moment, reading or None) in time order, as `points` readings from start to end: each the
    mean of the readings in effect during its span, weighted by how long each held, None where there were none
    (unavailable, or not yet recorded)."""
    step = (end - start) / points
    readings, held, index = [], None, 0
    for bucket in range(points):
        at, until = start + step * bucket, start + step * (bucket + 1)
        while index < len(changes) and changes[index][0] <= at:
            held = changes[index][1]
            index += 1
        total = seconds = 0.0
        while at < until:
            following = changes[index][0] if index < len(changes) and changes[index][0] < until else until
            if held is not None:
                total += held * (following - at).total_seconds()
                seconds += (following - at).total_seconds()
            at = following
            if at < until:
                held = changes[index][1]
                index += 1
        readings.append(round(total / seconds, 2) if seconds else None)
    return readings


def reading(state):
    try:
        value = float(state)
    except (TypeError, ValueError):
        return None
    return value if value == value and abs(value) != float('inf') else None


def home_assistant_history(base, entities):
    """The entities' last HISTORY_HOURS from Home Assistant's recorder, in one read, each as trend() readings; one
    with no reading in that time is left out."""
    headers = {'Authorization': f'Bearer {secret("home-assistant")}'}
    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=HISTORY_HOURS)
    query = urllib.parse.urlencode({'filter_entity_id': ','.join(entities), 'end_time': end.isoformat()})
    found = request(f'{base.rstrip("/")}/api/history/period/{urllib.parse.quote(start.isoformat())}'
                    f'?{query}&minimal_response&no_attributes&significant_changes_only', headers, timeout=HISTORY_TIMEOUT)
    history = {}
    for states in found if isinstance(found, list) else []:
        if not isinstance(states, list) or not states or not isinstance(states[0], dict):
            continue
        changes = []
        for state in states:  # minimal_response: only the first names its entity
            try:
                at = datetime.fromisoformat(state.get('last_changed') or state.get('last_updated'))
            except (AttributeError, TypeError, ValueError):
                continue
            changes.append((at, reading(state.get('state'))))
        readings = trend(sorted(changes, key=lambda change: change[0]), start, end)
        if isinstance(states[0].get('entity_id'), str) and any(value is not None for value in readings):
            history[states[0].get('entity_id')] = readings
    return {'history': history}


class WebSocket:
    """The client side of RFC 6455, enough for Home Assistant's API: text messages, pings, close. The standard
    library has none, and the shell's Python has no package for one."""

    def __init__(self, url):
        parts = urllib.parse.urlsplit(url)
        secure = parts.scheme == 'https'
        port = parts.port or (443 if secure else 80)
        self.sock = socket.create_connection((parts.hostname, port), timeout=TIMEOUT)
        if secure:
            self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=parts.hostname)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f'GET {parts.path.rstrip("/")}/api/websocket HTTP/1.1\r\nHost: {parts.netloc}\r\n'
                           f'Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n'
                           'Sec-WebSocket-Version: 13\r\n\r\n').encode())
        self.buffer = bytearray()
        while b'\r\n\r\n' not in self.buffer:
            self.receive()
        head, _, rest = bytes(self.buffer).partition(b'\r\n\r\n')
        self.buffer = bytearray(rest)
        accept = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
        lines = head.decode('latin-1').split('\r\n')
        headers = {name.strip().lower(): value.strip() for name, _, value in (line.partition(':') for line in lines[1:])}
        if lines[0].split()[1:2] != ['101'] or headers.get('sec-websocket-accept') != accept:
            raise OSError('not a WebSocket')

    def receive(self):
        data = self.sock.recv(65536)
        if not data:
            raise OSError('closed')
        self.buffer += data

    def send(self, opcode, payload=b''):
        mask = os.urandom(4)
        size = len(payload)
        head = bytes([0x80 | opcode]) + (bytes([0x80 | size]) if size < 126 else
                                         bytes([0xFE]) + size.to_bytes(2, 'big') if size < 65536 else
                                         bytes([0xFF]) + size.to_bytes(8, 'big'))
        self.sock.sendall(head + mask + bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload)))

    def frame(self):
        """The next frame as (fin, opcode, payload); a timeout leaves a partial one in the buffer for the next call."""
        while True:
            buffer = self.buffer
            if len(buffer) >= 2:
                size, offset = buffer[1] & 0x7F, 2
                if size >= 126:
                    width = 2 if size == 126 else 8
                    size = int.from_bytes(buffer[2:2 + width], 'big') if len(buffer) >= 2 + width else None
                    offset += width
                mask_size = 4 if buffer[1] & 0x80 else 0
                if size is not None and len(buffer) >= offset + mask_size + size:
                    fin, opcode = bool(buffer[0] & 0x80), buffer[0] & 0x0F
                    mask = bytes(buffer[offset:offset + mask_size])
                    payload = bytes(buffer[offset + mask_size:offset + mask_size + size])
                    del buffer[:offset + mask_size + size]
                    if mask:
                        payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
                    return fin, opcode, payload
            self.receive()

    def message(self):
        """The next text message, parsed. A ping is answered, and a connection quiet for the socket's timeout is
        pinged; one quiet for another, or closed, raises OSError."""
        parts, waiting = [], False
        while True:
            try:
                fin, opcode, payload = self.frame()
            except socket.timeout:
                if waiting:
                    raise OSError('no answer to a ping')
                self.send(0x9)
                waiting = True
                continue
            waiting = False
            if opcode == 0x8:
                raise OSError('closed')
            if opcode == 0x9:
                self.send(0xA, payload)
            if opcode in (0x0, 0x1):
                parts.append(payload)
                if fin:
                    return json.loads(b''.join(parts))

    def send_json(self, value):
        self.send(0x1, json.dumps(value).encode())


def home_assistant_stream(base, entities):
    """Home Assistant's entities, live: after its first snapshot, the whole map again each time one of them changes,
    as the ha read's answer. It only reads (subscribe_entities); it exits, after a line saying why, when the
    connection drops, for the shell to start it again."""
    token = secret('home-assistant')
    wanted = set(entities)
    try:
        ws = WebSocket(base)
        ws.sock.settimeout(TIMEOUT)
        if ws.message().get('type') != 'auth_required':
            raise OSError('not Home Assistant')
        ws.send_json({'type': 'auth', 'access_token': token})
        if ws.message().get('type') != 'auth_ok':
            raise Failure('rejected', 'Home Assistant refused the token')
        ws.send_json({'id': 1, 'type': 'subscribe_entities', 'entity_ids': sorted(wanted)})
        ws.sock.settimeout(STREAM_TIMEOUT / 2)
        # entity id: {s: state, a: attributes}, Home Assistant's compressed states, the diffs applied
        states, printed = {}, None
        while True:
            message = ws.message()
            if message.get('type') == 'result' and not message.get('success'):
                raise Failure('unreachable', 'Home Assistant refused the subscription')
            if message.get('type') != 'event':
                continue
            event = message.get('event') or {}
            for entity, state in (event.get('a') or {}).items():
                states[entity] = {'s': state.get('s', ''), 'a': state.get('a') or {}}
            for entity, diff in (event.get('c') or {}).items():
                if entity not in states:
                    continue
                added, removed = diff.get('+') or {}, (diff.get('-') or {}).get('a') or []
                attributes = {key: value for key, value in states[entity]['a'].items() if key not in removed}
                states[entity] = {'s': added.get('s', states[entity]['s']), 'a': dict(attributes, **(added.get('a') or {}))}
            for entity in event.get('r') or []:
                states.pop(entity, None)
            # A change to what the shell doesn't keep (an attribute it doesn't read) prints nothing.
            line = json.dumps({'state': 'ok', 'entities': {entity: home_assistant_entry(state['s'], state['a'])
                                                           for entity, state in states.items() if entity in wanted}})
            if line != printed:
                print(line, flush=True)
                printed = line
    except (OSError, ValueError):
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(base).netloc)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) < 1000


def option(value):
    return isinstance(value, str) and 0 < len(value) <= 255


def clock_time(value):
    return isinstance(value, str) and re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?', value) is not None


def day(value):
    return isinstance(value, str) and re.fullmatch(r'\d{4}-\d\d-\d\d', value) is not None


# The services the Home tab and card may call, each with the shapes of data it takes (one key set of them exactly):
# a short list on purpose. Never a dashboard, an automation, a setting, a camera's stream or PTZ, or a
# consumable's reset.
HOME_ASSISTANT_SERVICES = {
    ('light', 'toggle'): [{}], ('switch', 'toggle'): [{}], ('input_boolean', 'toggle'): [{}],
    ('button', 'press'): [{}], ('input_button', 'press'): [{}], ('script', 'turn_on'): [{}],
    ('climate', 'set_temperature'): [{'temperature': number}],
    ('climate', 'set_hvac_mode'): [{'hvac_mode': lambda mode: mode in ('heat', 'off')}],
    ('vacuum', 'start'): [{}], ('vacuum', 'pause'): [{}], ('vacuum', 'return_to_base'): [{}],
    ('input_select', 'select_option'): [{'option': option}], ('select', 'select_option'): [{'option': option}],
    ('input_datetime', 'set_datetime'): [{'time': clock_time}, {'date': day}, {'date': day, 'time': clock_time}],
}


def home_assistant_entries():
    """Every entry the Home tab's and card's sections list, from fork.json as the shell reads it, each as a dict."""
    config = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'illogical-impulse/fork.json')
    try:
        with open(config) as file:
            home = json.load(file).get('homeAssistant') or {}
    except (OSError, ValueError, AttributeError):
        raise Failure('refused', "fork.json can't be read")
    sections = [section for key in ('sections', 'card') if isinstance(home.get(key), list) for section in home[key]]
    entries = [entry for section in sections if isinstance(section, dict) and isinstance(section.get('entities'), list)
               for entry in section['entities']]
    return [{'entity': entry} if isinstance(entry, str) else entry for entry in entries if isinstance(entry, (str, dict))]


def home_assistant_configured():
    """Every entity the Home tab's and card's sections list."""
    return {entry.get('entity') for entry in home_assistant_entries()}


def home_assistant_call(base, action, entity, data='{}'):
    """Call a service of HOME_ASSISTANT_SERVICES for one of the configured entities, refusing anything else unasked."""
    domain, _, service = action.partition('.')
    shapes = HOME_ASSISTANT_SERVICES.get((domain, service))
    if shapes is None:
        raise Failure('refused', f'{action} is not a service the Home tab calls')
    if entity.split('.')[0] != domain:
        raise Failure('refused', f'{action} is not for {entity}')
    if entity not in home_assistant_configured():
        raise Failure('refused', f'{entity} is not in the Home sections')
    try:
        fields = json.loads(data)
    except ValueError:
        fields = None
    if not isinstance(fields, dict) or not any(fields.keys() == shape.keys() and all(check(fields[key]) for key, check in shape.items())
                                               for shape in shapes):
        raise Failure('refused', f'{action} takes no such data')
    headers = {'Authorization': f'Bearer {secret("home-assistant")}', 'Content-Type': 'application/json'}
    request(f'{base.rstrip("/")}/api/services/{domain}/{service}', headers, json.dumps(dict(fields, entity_id=entity)).encode())
    return {}


# Where a still comes from, by its entity's domain (Home Assistant's REST API), and what it may be
STILL_PROXIES = {'camera': 'camera_proxy', 'image': 'image_proxy'}
STILL_TYPES = {'image/jpeg': 'jpg', 'image/png': 'png'}
STILL_BYTES = 8 * 1024 * 1024


def home_assistant_still(base, entity):
    """Save a configured camera's latest still, or an image entity's picture, into $XDG_RUNTIME_DIR, refusing anything
    else unasked: the shell's Image can't send the token, and a picture of the home never goes to a disk."""
    proxy = STILL_PROXIES.get(entity.split('.')[0])
    if proxy is None or not re.fullmatch(r'[a-z0-9_]+\.[a-z0-9_]+', entity):
        raise Failure('refused', f'{entity} is not a camera or an image')
    entries = home_assistant_entries()
    if entity not in {entry.get('entity') for entry in entries} | {entry.get('map') for entry in entries}:
        raise Failure('refused', f'{entity} is not in the Home sections')
    runtime = os.environ.get('XDG_RUNTIME_DIR')
    if not runtime or not os.path.isdir(runtime):
        raise Failure('refused', 'no XDG_RUNTIME_DIR to keep the still in')
    body, kind = fetch(f'{base.rstrip("/")}/api/{proxy}/{entity}', {'Authorization': f'Bearer {secret("home-assistant")}'},
                       limit=STILL_BYTES + 1)
    if kind not in STILL_TYPES or len(body) > STILL_BYTES:
        raise Failure('unreachable', "the server's answer is no picture")
    folder = os.path.join(runtime, 'ii-home-stills')
    os.makedirs(folder, mode=0o700, exist_ok=True)
    path = os.path.join(folder, f'{entity}.{STILL_TYPES[kind]}')
    partial = f'{path}.{os.getpid()}.part'
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})  # Told to end now, it leaves no part of a picture behind
    with open(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'wb') as file:
        file.write(body)
    os.replace(partial, path)
    for other in set(STILL_TYPES.values()) - {STILL_TYPES[kind]}:  # A camera that changed its picture's type
        try:
            os.unlink(os.path.join(folder, f'{entity}.{other}'))
        except FileNotFoundError:
            pass
    return {'path': path}


LIVE_START_TIMEOUT = 30  # Until its first picture, in all: Home Assistant opens the camera when it's asked for
LIVE_TIMEOUT = 5  # Home Assistant gives up waiting for a part after two seconds
LIVE_BYTES = 32 * 1024 * 1024  # A part is a second of video, and it starts with two or three
LIVE_PLAYLIST_BYTES = 1024 * 1024


class LowLatencyPlaylist:
    """An HLS playlist as Home Assistant writes it: the parts (about a second of video each) it lists, in order."""

    def __init__(self, text):
        self.parts = []  # (its segment, its number in it, its URI, whether a decoder can start at it, its seconds)
        self.stream = 0  # Goes up each time Home Assistant opened the camera again, whose video doesn't follow on
        self.start = ''  # The URI of the header every part needs
        segment, part = 0, 0
        for line in text.splitlines():
            tag, _, value = line.partition(':')
            uri = re.search(r'URI="([^"]+)"', value)
            if tag in ('#EXT-X-MEDIA-SEQUENCE', '#EXT-X-DISCONTINUITY-SEQUENCE'):
                if tag == '#EXT-X-MEDIA-SEQUENCE':
                    segment = int(value)
                else:
                    self.stream += int(value)
            elif tag == '#EXT-X-DISCONTINUITY':
                self.stream += 1
            elif tag == '#EXT-X-MAP' and uri:
                self.start = uri[1]
            elif tag == '#EXT-X-PART' and uri:
                self.parts.append((segment, part, uri[1], 'INDEPENDENT=YES' in value, float(re.search(r'DURATION=([\d.]+)', value)[1])))
                part += 1
            elif line and not line.startswith('#'):
                segment, part = segment + 1, 0


def home_assistant_live_url(base, entity):
    """Where Home Assistant serves the camera's video, which holds a token of its own: it stays in this process."""
    ws = WebSocket(base)
    try:
        ws.sock.settimeout(LIVE_START_TIMEOUT)
        if ws.message().get('type') != 'auth_required':
            raise OSError('not Home Assistant')
        ws.send_json({'type': 'auth', 'access_token': secret('home-assistant')})
        if ws.message().get('type') != 'auth_ok':
            raise Failure('rejected', 'Home Assistant refused the token')
        ws.send_json({'id': 1, 'type': 'camera/stream', 'entity_id': entity, 'format': 'hls'})
        answer = ws.message()
    finally:
        ws.sock.close()
    path = (answer.get('result') or {}).get('url') if answer.get('success') else None
    if not isinstance(path, str) or not path.startswith('/api/hls/'):
        raise Failure('unreachable', 'Home Assistant has no video of the camera')
    # The master playlist waits for a whole segment, six seconds; the one it names has the first part as it comes
    return urllib.parse.urljoin(path, 'playlist.m3u8')


def video_decoders(width):
    """ffmpeg's options for each way this machine may decode the video and bring it down to WIDTH, the cheapest first: a
    graphics card's own decoder through VA-API, NVIDIA's, and the processor, which takes four times as much of it."""
    size = f'{width}:-2'
    for node in sorted(glob.glob('/dev/dri/renderD*')):
        yield 'vaapi', ['-hwaccel', 'vaapi', '-hwaccel_device', node, '-hwaccel_output_format', 'vaapi'], f'scale_vaapi={size}:format=nv12,hwdownload'
    if os.path.exists('/proc/driver/nvidia/version'):
        yield 'cuda', ['-hwaccel', 'cuda', '-hwaccel_output_format', 'cuda'], f'scale_cuda={size}:format=nv12,hwdownload'
    yield 'software', [], f'scale={size}:flags=fast_bilinear'


decoding = []  # The ffmpegs, each from the moment it starts
starting_decoder = threading.Lock()


def stop_decoding():
    """Ends them for good: the lock is kept, so no other starts as this process ends."""
    starting_decoder.acquire()
    for decoder in decoding:
        decoder.kill()
        decoder.wait()


def feed(decoder, video):
    try:
        decoder.stdin.write(video)
    except BrokenPipeError:  # It gave up on it, which shows as no picture
        pass


def start_decoder(head, skip, width, first):
    """Start ffmpeg on the video's first bytes, HEAD, with the first decoder from place FIRST on that gives a picture (the
    last, past them all): the answer that says so, its process, and the thread that still hands it HEAD: ffmpeg takes the
    rest of it only as its pictures are read. The first SKIP seconds are decoded and dropped. It takes no sound and one thread of its own, as each
    more holds a picture back."""
    ways = list(enumerate(video_decoders(width)))
    for place, (name, hardware, scale) in ways[min(first, len(ways) - 1):]:
        reader, writer = os.pipe()
        # The kernel ends it with this process, should this one be killed outright
        with starting_decoder:
            decoder = subprocess.Popen(['setpriv', '--pdeathsig', 'KILL', 'ffmpeg', '-v', 'error', '-threads', '1', '-flags', 'low_delay', '-probesize', '65536', '-fpsprobesize', '0',
                                        *hardware, '-f', 'mp4', '-i', 'pipe:0', '-an', '-vf', f'trim=start={skip:.3f},setpts=PTS-STARTPTS,{scale},format=nv12', '-fps_mode', 'passthrough',
                                        '-c:v', 'rawvideo', '-flush_packets', '1', '-f', 'nut', 'pipe:1'],
                                       stdin=subprocess.PIPE, stdout=writer, stderr=subprocess.DEVNULL, bufsize=0)
            decoding.append(decoder)
        os.close(writer)
        feeding = threading.Thread(target=feed, args=(decoder, head), daemon=True)
        feeding.start()
        waiting = select.poll()
        waiting.register(reader, select.POLLIN)
        if any(event & select.POLLIN for _, event in waiting.poll(LIVE_TIMEOUT * 1000)):
            return {'path': f'/proc/{os.getpid()}/fd/{reader}', 'decoder': name, 'place': place}, decoder, feeding
        decoder.kill()
        decoder.wait()
        os.close(reader)
    raise Failure('unreachable', "ffmpeg can't decode the video")


def home_assistant_live(base, entity, width, first):
    """Hand a configured camera's live video to the shell's player, refusing any other unasked. It prints the path of a
    pipe with the pictures, decoded and WIDTH pixels wide, and the decoder that makes them, then goes on until the stream
    ends, its stdin closes or it's killed, and its decoder ends with it. The player gets no token and no address, and
    nothing is written to a disk."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))  # A core dump would hold the token, and ffmpeg's the pictures
    if not re.fullmatch(r'camera\.[a-z0-9_]+', entity) or not re.fullmatch(r'[1-9]\d{1,3}', width) or not re.fullmatch(r'\d', first):
        raise Failure('refused', f'{entity} is not a camera')
    if entity not in {entry.get('live') for entry in home_assistant_entries()}:
        raise Failure('refused', f'{entity} is no "live" of the Home sections')
    host = urllib.parse.urlsplit(base)

    def end():
        stop_decoding()
        os._exit(0)

    answering = threading.Lock()  # The first to take it answers, and keeps it: the other waits for the end

    def end_late():
        answering.acquire()
        print(json.dumps({'state': 'unreachable', 'error': 'no answer from ' + host.netloc}), flush=True)
        end()

    # On threads of their own, as the main one may be waiting for an answer
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
    for asked in (sys.stdin.read, lambda: signal.sigwait({signal.SIGTERM})):
        threading.Thread(target=lambda asked=asked: (asked(), end()), daemon=True).start()
    starting = threading.Timer(LIVE_START_TIMEOUT, end_late)
    starting.daemon = True
    starting.start()
    try:
        playlist = home_assistant_live_url(base, entity)
        connection = (http.client.HTTPSConnection if host.scheme == 'https' else http.client.HTTPConnection)(host.netloc, timeout=LIVE_START_TIMEOUT)

        def get(url, limit=LIVE_BYTES):
            if urllib.parse.urlsplit(url)[:2] != ('', ''):
                raise Failure('refused', 'the video is at another address')
            connection.request('GET', url)
            response = connection.getresponse()
            body = response.read(limit + 1)
            if response.status != 200:
                raise Failure('unreachable', f'the video stopped ({response.status})', response.status)
            if response.headers.get('Content-Encoding', '').lower() == 'gzip':  # A playlist is, asked for or not
                body = zlib.decompressobj(zlib.MAX_WBITS | 16).decompress(body, limit + 1)
            if len(body) > limit:
                raise Failure('unreachable', "the video is larger than a camera's")
            return body

        def after(segment, part):
            """The playlist once it has that part: Home Assistant answers then, or 404 when two seconds bring none."""
            until = time.monotonic() + LIVE_TIMEOUT
            while True:
                try:
                    return LowLatencyPlaylist(get(f'{playlist}?_HLS_msn={segment}&_HLS_part={part}', LIVE_PLAYLIST_BYTES).decode())
                except Failure as failure:
                    if failure.code != 404 or time.monotonic() > until:
                        raise
                    time.sleep(0.2)  # It answers at once for a stream it ended

        found = after(0, 0)
        # A decoder starts at a keyframe, up to two seconds back. Only the newest part is shown, or the video would stay
        # that much further behind for as long as it plays.
        keyframe = max((index for index, part in enumerate(found.parts) if part[3]), default=None)
        if keyframe is None:
            raise Failure('unreachable', "Home Assistant's low-latency video is off")
        parts = found.parts[keyframe:]
        stream, last = found.stream, parts[-1][:2]
        head = b''
        for uri in [found.start, *(part[2] for part in parts)]:
            head += get(urllib.parse.urljoin(playlist, uri), LIVE_BYTES - len(head))
        answer, decoder, feeding = start_decoder(head, sum(part[4] for part in parts[:-1]), width, int(first))
        answering.acquire()
        starting.cancel()
        print(json.dumps(dict(answer, state='ok')), flush=True)
        feeding.join()
        while True:
            for segment, part, uri, *_ in found.parts:
                if (segment, part) > last:
                    video = get(urllib.parse.urljoin(playlist, uri))
                    print(json.dumps({'state': 'part'}), flush=True)
                    decoder.stdin.write(video)
                    last = segment, part
            found = after(last[0], last[1] + 1)
            if found.stream != stream:
                raise Failure('unreachable', 'the camera started again')
    except (OSError, ValueError, http.client.HTTPException, zlib.error):
        raise Failure('unreachable', 'no answer from ' + host.netloc)
    finally:
        stop_decoding()


# The order the popup lists downloads in: what failed or needs a look first, what waits last.
DOWNLOAD_STATES = ('failed', 'warning', 'downloading', 'importing', 'paused', 'queued')


def arr_seconds(text):
    """Seconds in Sonarr's and Radarr's timeleft, [d.]hh:mm:ss; None without one."""
    match = re.fullmatch(r'(?:(\d+)\.)?(\d+):(\d+):(\d+)(?:\.\d+)?', text or '')
    if not match:
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def arr_state(record):
    status = (record.get('status') or '').lower()
    tracked = (record.get('trackedDownloadState') or '').lower()
    if status == 'failed' or (record.get('trackedDownloadStatus') or '').lower() == 'error' or tracked.startswith('failed'):
        return 'failed'
    if (record.get('trackedDownloadStatus') or '').lower() == 'warning' or tracked == 'importblocked':
        return 'warning'
    if tracked in ('importpending', 'importing'):
        return 'importing'
    if status == 'paused':
        return 'paused'
    if status in ('queued', 'delay', 'downloadclientunavailable'):
        return 'queued'
    return 'downloading'


def arr_queue(kind, base):
    """One item per download in Sonarr's or Radarr's queue, with its torrent hash: Sonarr lists a
    season pack once per episode, and those are one download."""
    base = base.rstrip('/')
    page = request(f'{base}/api/v3/queue?pageSize=200&includeSeries=true&includeEpisode=true&includeMovie=true',
                   {'X-Api-Key': secret(kind)})
    downloads = {}
    for record in page.get('records', []):
        downloads.setdefault(record.get('downloadId') or str(record.get('id')), []).append(record)
    items = []
    for download_id, records in downloads.items():
        record = records[0]
        if kind == 'radarr':
            movie = record.get('movie') or {}
            title = f'{movie["title"]} ({movie["year"]})' if movie.get('title') and movie.get('year') else movie.get('title')
        else:
            series, episode = (record.get('series') or {}).get('title'), record.get('episode') or {}
            if not series:
                title = None
            elif len(records) > 1 or not episode:
                title = f'{series} · S{record.get("seasonNumber", episode.get("seasonNumber", 0)):02}'
            else:
                title = f'{series} · S{episode.get("seasonNumber", 0):02}E{episode.get("episodeNumber", 0):02}'
        size = record.get('size') or 0
        items.append({'title': title or record.get('title', ''), 'source': kind,
                      'progress': max(0.0, min(1.0, 1 - (record.get('sizeleft') or 0) / size)) if size else 0.0,
                      'eta': arr_seconds(record.get('timeleft')), 'state': arr_state(record), 'hash': download_id.lower(),
                      'ids': [entry['id'] for entry in records if 'id' in entry]})
    return items


def download(base, kind, action, ids):
    if kind not in ('sonarr', 'radarr') or action not in ('retry', 'remove') or not all(id.isascii() and id.isdigit() for id in ids.split(',')):
        sys.exit(__doc__)
    retry = action == 'retry'
    request(f'{base.rstrip("/")}/api/v3/queue/bulk?removeFromClient=true&blocklist={str(retry).lower()}&skipRedownload={str(not retry).lower()}',
            {'X-Api-Key': secret(kind), 'Content-Type': 'application/json'}, json.dumps({'ids': [int(id) for id in ids.split(',')]}).encode(),
            method='DELETE')
    return {}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def decypharr_queue(base):
    """What Decypharr is fetching from a debrid now. Its API takes an API token or the session cookie
    its login form sets (POST /login with the user and password as JSON, answered with a 303); this
    keyring holds the login, user:password."""
    base = base.rstrip('/')
    user, _, password = secret('decypharr').partition(':')
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), NoRedirect)
    try:
        request(f'{base}/login', {'Content-Type': 'application/json'},
                json.dumps({'username': user, 'password': password}).encode(), opener)
    except Failure as failure:
        if failure.state == 'rejected':
            raise Failure('rejected', 'Decypharr refused the login')
        if failure.error != 'the server answered 303':
            raise
    page = request(f'{base}/api/torrents?state=downloading&limit=100', opener=opener)
    items = []
    for torrent in page.get('torrents') or []:
        progress = max(0.0, min(1.0, torrent.get('progress') or 0))
        speed, size = torrent.get('speed') or 0, torrent.get('bytes') or torrent.get('size') or 0
        items.append({'title': torrent.get('name', ''), 'source': 'decypharr', 'progress': progress,
                      'eta': round(size * (1 - progress) / speed) if speed and size else None, 'state': 'downloading',
                      'hash': (torrent.get('info_hash') or '').lower()})
    return items


def downloads(sonarr, radarr, decypharr):
    """Sonarr's, Radarr's and Decypharr's downloads. Decypharr is the arrs' download client, so one
    of theirs is listed once, as theirs; Decypharr's own list adds what was added to it by hand."""
    items, sources = [], {}
    for name, fetch in (('sonarr', lambda: arr_queue('sonarr', sonarr)), ('radarr', lambda: arr_queue('radarr', radarr)),
                        ('decypharr', lambda: decypharr_queue(decypharr))):
        try:
            found = fetch()
        except Failure as failure:
            sources[name] = {'state': failure.state, 'error': failure.error}
            continue
        sources[name] = {'state': 'ok', 'error': ''}
        known = {item['hash'] for item in items}
        items += [item for item in found if name != 'decypharr' or item['hash'] not in known]
    items.sort(key=lambda item: DOWNLOAD_STATES.index(item['state']))
    return {'items': [{key: value for key, value in item.items() if key != 'hash'} for item in items], 'sources': sources}


def backrest(base):
    """Backrest's last finished backup: of each plan's latest, the newest that failed, else the newest."""
    login = base64.b64encode(secret('backrest').encode()).decode()
    headers = {'Authorization': f'Basic {login}', 'Content-Type': 'application/json'}
    body = json.dumps({'selector': {}, 'lastN': BACKREST_OPERATIONS}).encode()
    operations = request(f'{base.rstrip("/")}/v1.Backrest/GetOperations', headers, body).get('operations', [])
    latest = {}
    for operation in operations:
        backup = operation.get('operationBackup')
        if backup is None or backup.get('dryRun') or operation.get('status') not in BACKUP_DONE:
            continue
        # protojson writes int64 as a string.
        operation = dict(operation, end=int(operation.get('unixTimeEndMs') or operation.get('unixTimeStartMs') or 0))
        plan = operation.get('planId', '')
        if plan not in latest or operation['end'] > latest[plan]['end']:
            latest[plan] = operation
    if not latest:
        return {'last': None}
    failed = [operation for operation in latest.values() if not BACKUP_DONE[operation['status']]]
    last = max(failed or latest.values(), key=lambda operation: operation['end'])
    return {'last': {'plan': last.get('planId', ''), 'at': last['end'], 'ok': BACKUP_DONE[last['status']],
                     'error': last.get('displayMessage') or ''}}


def backrest_backup(base, plan):
    """Start a plan's backup now: Backrest's Backup RPC (BackupRequest, whose plan id is "value", as the
    types.StringValue it took before), with the login backrest reads. Backrest answers only once the backup has
    ended, and a plan it doesn't know at once, so one sent and not answered within TIMEOUT has started. It goes on
    when the request is dropped: the handler only waits on the task's callback (scheduleTaskAndWait in
    internal/api/backresthandler.go), and the task runs on the orchestrator's own context (Orchestrator.Run), not
    the request's."""
    login = base64.b64encode(secret('backrest').encode()).decode()
    sent = urllib.request.Request(f'{base.rstrip("/")}/v1.Backrest/Backup', json.dumps({'value': plan}).encode(),
                                  {'Authorization': f'Basic {login}', 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(sent, timeout=TIMEOUT):
            pass
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise Failure('rejected', f'Backrest refused the login ({error.code})')
        raise Failure('unreachable', f'Backrest answered {error.code}')
    except urllib.error.URLError:  # Not sent: no connection, or none in time
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(base).netloc)
    except TimeoutError:  # Sent, and still running
        pass
    except (OSError, ValueError):
        raise Failure('unreachable', 'no answer from ' + urllib.parse.urlsplit(base).netloc)
    return {}


def origin(url):
    parts = urllib.parse.urlsplit(url)
    try:
        port = parts.port or {'http': 80, 'https': 443}.get(parts.scheme)
    except ValueError:
        port = None
    return parts.scheme.lower(), (parts.hostname or '').lower(), port


# The headers a message's button may send: ntfy's own publishing ones (X-Title and the like, and their short names),
# never a login (Authorization, Cookie), another host (Host, which would reach whatever else its proxy serves) or a
# proxy's (X-Forwarded-*, X-Real-IP).
NTFY_HEADERS = {'title', 't', 'ti', 'priority', 'prio', 'p', 'tags', 'tag', 'ta', 'message', 'm', 'click', 'actions', 'action',
                'attach', 'a', 'icon', 'filename', 'file', 'f', 'delay', 'x', 'at', 'in', 'markdown', 'md', 'cache',
                'firebase', 'content-type'}
NTFY_ID = re.compile(r'[A-Za-z0-9_-]{1,64}')  # A topic's or a message's (sequence) id, as ntfy allows them


def ntfy_header(name):
    name = name.lower()
    return name in NTFY_HEADERS or name.startswith('x-') and name[2:] in NTFY_HEADERS


def ntfy_write(url, method, headers=None, body=b''):
    try:
        # Never redirected: a redirect would take the button, its headers too, off the ntfy server. Only the status
        # counts: a write that went through is never reported as failed, to be sent again.
        fetch(url, headers, body, urllib.request.build_opener(NoRedirect), method)
    except Failure as failure:
        if failure.state == 'rejected':
            raise Failure('rejected', failure.error.replace('the token', 'it') + ': ntfy wants an access token, which the shell doesn\'t send')
        raise


def ntfy_action(base, action):
    """A message's http button, sent to its url only when that is on the ntfy server itself."""
    try:
        action = json.loads(action)
    except ValueError:
        action = None
    if not isinstance(action, dict) or action.get('action') != 'http' or not isinstance(action.get('url'), str):
        raise Failure('refused', 'not an http action')
    prefix = urllib.parse.urlsplit(base).path.rstrip('/') + '/'
    if origin(action['url']) != origin(base) or origin(base)[0] not in ('http', 'https') \
            or not (urllib.parse.urlsplit(action['url']).path.rstrip('/') + '/').startswith(prefix):
        raise Failure('refused', f"{urllib.parse.urlsplit(action['url']).netloc or 'its address'} isn't the ntfy server")
    method = str(action.get('method') or 'POST').upper()
    headers = action.get('headers') or {}
    if not method.isalpha() or not isinstance(headers, dict):
        raise Failure('refused', 'not an http action')
    body = str(action.get('body') or '').encode()
    ntfy_write(action['url'], method, {str(key): str(value) for key, value in headers.items() if ntfy_header(str(key))}, body if body or method not in ('GET', 'HEAD') else None)
    return {}


def ntfy_clear(base, topic, sequence):
    """Mark a message read and dismissed everywhere: ntfy's clear (PUT /<topic>/<sequence id>/clear)."""
    if not NTFY_ID.fullmatch(topic) or not NTFY_ID.fullmatch(sequence):
        raise Failure('refused', 'not an ntfy topic and message id')
    ntfy_write(f'{base.rstrip("/")}/{topic}/{sequence}/clear', 'PUT')
    return {}


def site(url):
    """The homeserver's public status.json: its newest deploy, its CI's state and how many agents are at work,
    each null while the file leaves it out."""
    # Behind Cloudflare, which refuses urllib's own User-Agent.
    doc = request(url, {'User-Agent': SECRET_SERVICE})
    if not isinstance(doc, dict):
        raise Failure('unreachable', 'no status in ' + urllib.parse.urlsplit(url).netloc)

    def ms(text):
        try:
            return int(datetime.fromisoformat(str(text).replace('Z', '+00:00')).timestamp() * 1000)
        except ValueError:
            return 0

    deploys = [{'name': name, 'ok': value['state'] == 'ok', 'at': ms(value.get('at'))}
               for name, value in (doc.get('deploys') or {}).items()
               if isinstance(value, dict) and value.get('state') in ('ok', 'failed')]
    agents = doc.get('agents')
    return {'deploy': max(deploys, key=lambda deploy: deploy['at'], default=None),
            'ci': (doc.get('ci') or {}).get('state') or None,
            'agents': sum(int(machine.get('running') or 0) for machine in agents.values() if isinstance(machine, dict))
            if isinstance(agents, dict) else None}


def alerts(base, topics, hours='24'):
    """ntfy's messages from the last <hours> (past), then each new one as it comes."""
    base = base.rstrip('/')
    since = start = f'{max(1, int(hours))}h'
    past = True
    while True:
        url = f'{base}/{topics}/json?since={since}' + ('&poll=1' if past else '')
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT if past else STREAM_TIMEOUT) as response:
                for line in response:
                    message = json.loads(line)
                    if message.get('event') == 'open':
                        print(json.dumps({'state': 'ok'}), flush=True)
                    if message.get('event') in ('message_clear', 'message_delete'):
                        print(json.dumps({'cleared': message.get('sequence_id', ''), 'topic': message.get('topic', '')}), flush=True)
                    if message.get('event') != 'message':
                        continue
                    since = message['id']
                    # Its buttons that work here: a view opens a web page, an http one is sent (ntfy-action)
                    actions = [{key: action[key] for key in ACTION_FIELDS if key in action}
                               for action in message.get('actions') or [] if isinstance(action, dict)
                               and (action.get('action') == 'http' or action.get('action') == 'view'
                                    and re.match(r'https?://', str(action.get('url', ''))))]
                    print(json.dumps({'id': message['id'], 'sequence': message.get('sequence_id') or message['id'],
                                      'time': message.get('time', 0), 'topic': message.get('topic', ''),
                                      'title': message.get('title', ''), 'message': message.get('message', ''),
                                      'priority': message.get('priority', 3), 'click': message.get('click', ''),
                                      'markdown': message.get('content_type') == 'text/markdown',
                                      'actions': actions, 'past': past}), flush=True)
            if past:
                past = False
                if since == start:
                    since = str(int(time.time()))
                continue
        except Exception:
            print(json.dumps({'state': 'unreachable', 'error': 'no answer from ' + urllib.parse.urlsplit(base).netloc}), flush=True)
        time.sleep(RETRY)


def main(args):
    if args[:1] == ['alerts'] and len(args) in (3, 4):
        threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
        alerts(*args[1:])
        return
    if args[:1] == ['beszel'] and len(args) == 5:
        beszel(*args[1:])
        return
    commands = {'status': (status, 3), 'jellyfin': (jellyfin, 2), 'downloads': (downloads, 4), 'download': (download, 5),
                'backrest': (backrest, 2), 'site': (site, 2), 'backrest-backup': (backrest_backup, 3),
                'ntfy-action': (ntfy_action, 3), 'ntfy-clear': (ntfy_clear, 4)}
    try:
        if args[:1] == ['ha-stream'] and len(args) >= 3:
            threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
            home_assistant_stream(args[1], args[2:])
            return
        elif args[:1] == ['ha-live'] and len(args) == 5:
            home_assistant_live(*args[1:])
            return
        elif args[:1] == ['ha'] and len(args) >= 3:
            answer = home_assistant(args[1], args[2:])
        elif args[:1] == ['ha-history'] and len(args) >= 3:
            answer = home_assistant_history(args[1], args[2:])
        elif args[:1] == ['ha-call'] and len(args) in (4, 5):
            answer = home_assistant_call(*args[1:])
        elif args[:1] == ['ha-still'] and len(args) == 3:
            answer = home_assistant_still(*args[1:])
        elif args[:1] and args[0] in commands and len(args) == commands[args[0]][1]:
            answer = commands[args[0]][0](*args[1:])
        else:
            sys.exit(__doc__)
        print(json.dumps(dict(answer, state='ok')))
    except Failure as failure:
        print(json.dumps({'state': failure.state, 'error': failure.error}))


if __name__ == '__main__':
    main(sys.argv[1:])
