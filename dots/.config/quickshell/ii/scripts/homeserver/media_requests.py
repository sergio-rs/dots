#!/usr/bin/env python3
"""The films and series asked for, and how each stands: what the Watch tab's Requests page shows, as JSON on stdout.

    media_requests.py list <Sonarr URL> <Radarr URL> <Seerr URL>
    media_requests.py page <Sonarr URL> <Radarr URL> <Seerr URL> <Jellyfin URL> <item, as JSON>
    media_requests.py look sonarr <Sonarr URL> <series id> <season,season...> [episode id]
    media_requests.py look radarr <Radarr URL> <film id>

list and page only read. Every answer has library.py's "state" and "error", and "sources": {"seerr", "sonarr",
"radarr" (and "jellyfin" in a page's): {"state", "error"}}, as one that is down or not set up empties its own part alone.

list: {"items": [item]}, Seerr's latest REQUESTS requests, newest first, then what Sonarr and Radarr miss with no
request behind it, a series each. An item is {"key" ("request:<id>", "series:<Sonarr's id>" or "film:<Radarr's id>"),
"request" (Seerr's id, or null), "app" ("sonarr" or "radarr"), "kind" ("tv" or "movie"), "arrId" (its id there, or null
where it isn't), "tmdbId", "fourK" (for a 4K copy, library.py's SEERR_STATUS of it, else ""), "jellyfinId" ("" when Seerr knows none), "title", "year", "cover", "coverId", "seasons" (those asked for;
with no request, those that miss something), "state", "total", "here", "missing", "unaired", "unmonitored" (episodes of those
seasons, or the one film), "next" (when the next one airs or the film comes out, ISO or ""), "nextHow" ("digital", "disc" or
"expected", Radarr's own estimate, for a film), "looked" (when what is missing was last looked for), "at" (when it
arrived), "asked" (when it was asked for), "quality" and "languages" (a film's file's), "download" ({"progress", "eta",
"state", "error"}, or null)}.
Its "state" is one of STATES, from what was asked for alone: Seerr's own media status calls a series partly in for
seasons nobody asked for. Covers the cache lacks come after the answer, as {"covers": {coverId: file}} (library.py's land).

page: {"item" (read again), "steps": [step], "episodes": [episode], "play" ({"itemId", "title", "url"} or null)}. A step is
{"kind", "at" (ISO, or "" when nobody recorded it), ...}: "asked" and "declined" and "approved" ("by" a name, "you" whether
it's the account the shell's key acts as, "itself" for one approved as it was asked), "unsent" (Seerr couldn't hand it
over), "added" (to Sonarr or Radarr, for what no request asked for), "found" (a copy was grabbed), "arrived" (imported), "failed" ("why"), "removed" (its file was deleted), each with
"episodes" ([season, number] pairs), "quality", "languages", "size" and "copies" (how many of the same kind that day are
told as one); and "watchable" (in Jellyfin, with "count"). What it lacks now is the item's own counts. An episode is
{"id", "season", "number", "name", "state" ("here", "coming", "missing", "unaired" or "unmonitored"), "airs", "looked",
"quality", "languages", "progress", "jellyfinId"}.

look asks Sonarr or Radarr to search again for what is missing of a request (or one episode of it), and follows it to
its end: {"step": "looking"} once the server took it, then {"state": "ok", "looked": how many, 0 when nothing is missing
any more}, with "still": true where the server is at it yet after LOOK_WAIT, else "found": how many copies it took, where it says. What a search there already covers is followed,
not asked for again. It is the one command that writes, and runs only when Search now is chosen.

The keys come from the keyring as library.py's do, and stay in this process.
"""
import json
import re
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import library
from homeserver import Failure, arr_seconds, arr_state, request, secret
from library import cached, covered

REQUESTS = 100  # Seerr's latest requests: its largest page
WORKERS = 8  # Requests to the servers at once
WHOLE_SERIES = 4  # Seasons to ask the episodes of one by one; for more, the whole series' in one answer
OWNER = 1  # The Seerr account its API key acts as, so "you"
ADMIN = 2  # Seerr's permission whose requests are approved as they are made
PENDING, APPROVED, DECLINED, UNSENT, COMPLETED = 1, 2, 3, 4, 5  # Seerr's MediaRequestStatus
UNANSWERED = {PENDING: 'pending', DECLINED: 'declined', UNSENT: 'unsent'}  # Those Sonarr and Radarr have no say in
EVENTS = {'sonarr': (1, 3, 4, 5), 'radarr': (1, 3, 4, 6)}  # Each one's numbers for those a step tells: grabbed, imported, failed, deleted
STEP_OF = {'grabbed': 'found', 'downloadFolderImported': 'arrived', 'downloadFailed': 'failed',
           'episodeFileDeleted': 'removed', 'movieFileDeleted': 'removed'}
SENDING = timedelta(minutes=10)  # After its yes, in which Seerr may not have told Sonarr or Radarr yet
LOOK_WAIT = 180  # Seconds a search is followed, as one of a long season asks every indexer; RequestWords.look says how many
LOOK_EVERY = 2
# How something asked for stands. The shell groups them: Requests.sections
STATES = ('pending', 'approved', 'declined', 'unsent', 'gone', 'failed', 'stuck', 'downloading', 'complete', 'partial', 'airing',
          'missing', 'unaired', 'unmonitored', 'unknown')
QUEUE_STATE = {'failed': 'failed', 'warning': 'stuck'}  # homeserver.py's arr_state, where it isn't on its way


class Server:
    """One of Seerr, Sonarr and Radarr: what is asked of it goes with its key, and a first failure is its state."""
    def __init__(self, name, base, prefix):
        self.name, self.base, self.state, self.error = name, base.rstrip('/'), 'ok', ''
        self.prefix = prefix
        self.headers = {}
        try:
            if not base:
                raise Failure('not_configured', f'no {name.capitalize()} URL')
            self.headers = {'X-Api-Key': secret(name)}
        except Failure as failure:
            self.fail(failure)

    def fail(self, failure):
        if self.state == 'ok':
            self.state, self.error = failure.state, failure.error

    def get(self, path):
        return request(self.base + self.prefix + path, self.headers)

    def ask(self, path, empty, gone=False):
        """The answer, or `empty` from a server that is down, whose state then says so; or from one that no longer has
        it, where it can be `gone`."""
        if self.state != 'ok':
            return empty
        try:
            return self.get(path)
        except Failure as failure:
            if not (gone and failure.code == 404):
                self.fail(failure)
            return empty

    def detail(self, path):
        """A detail nothing depends on: one that fails says nothing of the server."""
        try:
            return self.get(path) if self.state == 'ok' else {}
        except Failure:
            return {}

    def told(self):
        return {'state': self.state, 'error': self.error}


def servers(sonarr, radarr, seerr):
    with ThreadPoolExecutor(3) as pool:  # Each reads its key from the keyring, a process of its own
        return list(pool.map(Server, ('sonarr', 'radarr', 'seerr'), (sonarr, radarr, seerr), ('/api/v3', '/api/v3', '/api/v1')))


def moment(text):
    """A server's UTC time, or None: Sonarr and Seerr write fractions of a second only sometimes."""
    try:
        at = datetime.fromisoformat(text or '')
    except ValueError:
        return None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def order(text):
    """What sorts times as the moments they are: as text, one with a fraction of its second comes before the whole one."""
    return moment(text) or datetime.min.replace(tzinfo=timezone.utc)


def latest(times):
    return max((time for time in times if time), key=order, default='')


def names(languages):
    return [language['name'] for language in languages or [] if language.get('name') and language['name'] != 'Unknown']


def quality(entry):
    """1080p from Sonarr's and Radarr's quality, or its own name (SDTV) where it has no lines."""
    found = (entry.get('quality') or {}).get('quality') or {}
    return f'{found["resolution"]}p' if found.get('resolution') else found.get('name') or ''


def episode_state(series, episode, queued, now):
    if episode.get('hasFile'):
        return 'here'
    if episode['id'] in queued:
        return 'coming'
    if not (series.get('monitored') and episode.get('monitored')):
        return 'unmonitored'
    airs = moment(episode.get('airDateUtc'))
    return 'missing' if airs and airs <= now else 'unaired'


def count(series, seasons, episodes, queued, now):
    """How many episodes of those seasons are here, missing and so on. `episodes` holds only the seasons that lack
    some, by season: of one that is whole, Sonarr's own figure is enough."""
    counts = {'total': 0, 'here': 0, 'missing': 0, 'unaired': 0, 'unmonitored': 0, 'coming': 0}
    waits, looked = [], []
    for season in seasons:
        if season not in episodes:
            whole = figures(series, season)['totalEpisodeCount']
            counts['total'] += whole
            counts['here'] += whole
            continue
        for episode in episodes[season]:
            state = episode_state(series, episode, queued, now)
            counts['total'] += 1
            counts[state] += 1
            if state == 'unaired' and moment(episode.get('airDateUtc')):
                waits.append(episode['airDateUtc'])
            if state == 'missing':
                looked.append(episode.get('lastSearchTime'))
    return {**counts, 'next': min(waits, key=order, default=''), 'looked': latest(looked)}


def figures(series, season):
    """Sonarr's figures of a season; one it doesn't have holds none."""
    found = next((entry for entry in series.get('seasons') or [] if entry['seasonNumber'] == season), {})
    return {name: (found.get('statistics') or {}).get(name) or 0 for name in ('episodeFileCount', 'episodeCount', 'totalEpisodeCount')}


def lacks(series, season):
    figure = figures(series, season)
    return figure['episodeFileCount'] < figure['totalEpisodeCount'] or figure['totalEpisodeCount'] == 0


def downloaded(records):
    """One download from the queue's records of a request: as far in as all of them, in the state that most needs a look."""
    if not records:
        return None
    states = [arr_state(record) for record in records]
    state = next((state for state in ('failed', 'warning', 'downloading', 'importing', 'paused', 'queued') if state in states))
    # A season pack is a record an episode, each with the pack's whole size
    packs = {record.get('downloadId') or record.get('id'): record for record in records}.values()
    size, left = (sum(record.get(field) or 0 for record in packs) for field in ('size', 'sizeleft'))
    record = records[states.index(state)]
    said = [message for part in record.get('statusMessages') or [] for message in part.get('messages') or []]
    return {'progress': max(0.0, min(1.0, 1 - left / size)) if size else 0.0, 'state': state,
            'eta': max((arr_seconds(record.get('timeleft')) or 0 for record in packs), default=0) or None,
            'error': record.get('errorMessage') or (said[0] if said else '')}


def standing(counts, download):
    """The state of what Sonarr or Radarr has, from its counts and its download."""
    if counts['total'] and counts['here'] == counts['total']:
        return 'complete'  # Whatever the queue holds then is a better copy
    if download:
        return QUEUE_STATE.get(download['state'], 'downloading')
    if counts['missing']:
        return 'missing'
    if counts['unaired']:
        return 'airing' if counts['here'] else 'unaired'
    if not counts['total']:
        return 'unaired'  # Asked for before its episodes are listed anywhere
    return 'partial' if counts['here'] else 'unmonitored'


def film_counts(film, queued):
    here = bool(film.get('hasFile'))
    state = 'here' if here else 'coming' if film['id'] in queued else 'unmonitored' if not film.get('monitored') \
        else 'missing' if film.get('isAvailable') else 'unaired'
    counts = {'total': 1, 'here': 0, 'missing': 0, 'unaired': 0, 'unmonitored': 0, 'coming': 0, state: 1}
    return {**counts, **release(film), 'looked': film.get('lastSearchTime') or ''}


def release(film):
    """When a film that isn't out comes out: its digital or disc date, or the one Radarr reckons from the cinemas'."""
    dates = [(film[field], how) for field, how in (('digitalRelease', 'digital'), ('physicalRelease', 'disc')) if film.get(field)]
    if not dates and film.get('releaseDate'):
        dates = [(film['releaseDate'], 'expected')]
    at, how = min(dates, key=lambda date: order(date[0]), default=('', ''))
    return {'next': at, 'nextHow': how}


# What an item says of what is in and what isn't, before its server has said
NOTHING = {'total': 0, 'here': 0, 'missing': 0, 'unaired': 0, 'unmonitored': 0, 'coming': 0, 'next': '', 'nextHow': '', 'looked': '', 'download': None}


def entry(app, **fields):
    """An item with every field, those it has none of empty."""
    return {'request': None, 'app': app, 'kind': 'tv' if app == 'sonarr' else 'movie', 'arrId': None, 'tmdbId': None,
            'fourK': '', 'jellyfinId': '', 'title': '', 'year': '', 'cover': '', 'coverId': '', 'seasons': [], 'state': 'unknown', 'at': '',
            'asked': '', 'quality': '', 'languages': [], **NOTHING, **fields}


def poster(server, found, item):
    """The item with its cover from Sonarr or Radarr: the cache's now, or fetched once the answer is out."""
    image = next((image for image in found.get('images') or [] if image.get('coverType') == 'poster'), None)
    if not image:
        return item
    stamp = urllib.parse.parse_qs(urllib.parse.urlsplit(image.get('url') or '').query).get('lastWrite', ['0'])[0]
    name = f'{found["id"]}-{stamp}.jpg'
    item['coverId'] = f'{server.name}:{found["id"]}'  # Shared by the requests of one series, so it's fetched once
    path = library.CACHE / server.name / library.filed(name)

    def fetch():
        return cached(server.name, name, f'{server.base}/api/v3/mediacover/{found["id"]}/poster-500.jpg', server.headers)
    if path.exists():
        return covered(item, item['coverId'], fetch(), None)
    return covered(item, item['coverId'], '', fetch)


def find(held, kind, media):
    """The series or film Seerr's media is: by the ids the databases give it, never by its name, which two can share."""
    for field in ('tvdbId', 'tmdbId') if kind == 'tv' else ('tmdbId',):
        found = next((item for item in held if media.get(field) and item.get(field) == media[field]), None)
        if found:
            return found
    return None


class Arrs:
    """What Sonarr and Radarr hold, read once for every item."""
    def __init__(self, pool, sonarr, radarr, now):
        self.pool, self.sonarr, self.radarr, self.now = pool, sonarr, radarr, now
        series = pool.submit(sonarr.ask, '/series', [])
        films = pool.submit(radarr.ask, '/movie', [])
        # Without includeUnknownSeriesItems: what no series claims is leftovers of whole packs, and no request's
        queues = [pool.submit(server.ask, '/queue?pageSize=1000', {}) for server in (sonarr, radarr)]
        self.series, self.films = series.result(), films.result()
        self.queues = [queue.result().get('records') or [] for queue in queues]
        self.episodes = {}  # By series and season, those of the seasons that lack some

    def find(self, kind, media):
        return find(self.series if kind == 'tv' else self.films, kind, media)

    def read_episodes(self, wanted):
        """The episodes of those (series, season) that lack some, in as few answers as that takes."""
        lacking = {}
        for series, season in wanted:
            if lacks(series, season):
                lacking.setdefault(series['id'], set()).add(season)
        asks = []
        for series, seasons in lacking.items():
            paths = [f'&seasonNumber={season}' for season in sorted(seasons)] if len(seasons) < WHOLE_SERIES else ['']
            asks += [(series, seasons, self.pool.submit(self.sonarr.ask, f'/episode?seriesId={series}{path}', [])) for path in paths]
        for series, seasons, answer in asks:
            for season in seasons:
                self.episodes.setdefault((series, season), [])
            for episode in answer.result():
                if episode['seasonNumber'] in seasons:
                    self.episodes[(series, episode['seasonNumber'])].append(episode)

    def series_item(self, series, seasons):
        """What Sonarr says of those seasons of a series."""
        records = [record for record in self.queues[0] if record.get('seriesId') == series['id'] and record.get('seasonNumber') in seasons]
        episodes = {season: self.episodes[(series['id'], season)] for season in seasons if (series['id'], season) in self.episodes}
        counts = count(series, seasons, episodes, {record.get('episodeId') for record in records}, self.now)
        download = downloaded(records)
        return {'arrId': series['id'], 'title': series.get('title') or '', 'year': str(series.get('year') or ''),
                'tmdbId': series.get('tmdbId'), 'seasons': seasons, **counts, 'download': download, 'state': standing(counts, download)}

    def film_item(self, film):
        records = [record for record in self.queues[1] if record.get('movieId') == film['id']]
        counts, download, file = film_counts(film, {film['id']} if records else set()), downloaded(records), film.get('movieFile') or {}
        return {'arrId': film['id'], 'title': film.get('title') or '', 'year': str(film.get('year') or ''), 'tmdbId': film.get('tmdbId'), **counts,
                'download': download, 'state': standing(counts, download), 'at': file.get('dateAdded') or '',
                'quality': quality(file), 'languages': names(file.get('languages'))}


def asked_seasons(asked):
    return sorted({season['seasonNumber'] for season in asked.get('seasons') or []})


def kind_of(asked):
    return (asked.get('media') or {}).get('mediaType') or asked.get('type') or 'movie'


def told_4k(asked):
    """What Seerr says of a request for a 4K copy, its only judge: the Sonarr and Radarr here hold the plain ones."""
    media, status = asked.get('media') or {}, asked.get('status')
    said = library.SEERR_STATUS.get(media.get('status4k'), 'requested')
    return {'fourK': said, 'jellyfinId': media.get('jellyfinMediaId4k') or '',
            'state': UNANSWERED.get(status) or ('complete' if said == 'available' or status == COMPLETED else 'approved')}


def not_found(asked, server, now):
    """The state of a request with its yes that its server doesn't have, or can't say."""
    if server.state != 'ok':  # Seerr closes a request once what it asked for has come
        return 'complete' if asked.get('status') == COMPLETED else 'unknown'
    return 'approved' if asked.get('status') == APPROVED and now - order(asked.get('updatedAt')) < SENDING else 'gone'


def request_item(asked, arrs, seerr):
    """How a request stands: Seerr's word while it waits for a yes, got a no or is for 4K, else Sonarr's or Radarr's."""
    media, kind, status = asked.get('media') or {}, kind_of(asked), asked.get('status')
    server = arrs.sonarr if kind == 'tv' else arrs.radarr
    found = arrs.find(kind, media)
    item = entry(server.name, key=f'request:{asked["id"]}', request=asked['id'], tmdbId=media.get('tmdbId'), asked=asked.get('createdAt') or '',
                 jellyfinId=media.get('jellyfinMediaId') or '', seasons=asked_seasons(asked) if kind == 'tv' else [])
    if found:
        item.update(title=found.get('title') or '', year=str(found.get('year') or ''))
        if server.state == 'ok' and not asked.get('is4k'):
            item.update(arrs.series_item(found, item['seasons']) if kind == 'tv' else arrs.film_item(found))
        poster(server, found, item)
    else:  # Its name is only Seerr's to give
        details = seerr.detail(f'/{kind}/{media.get("tmdbId")}')
        item.update(title=details.get('title') or details.get('name') or '',
                    year=(details.get('releaseDate') or details.get('firstAirDate') or '')[:4])
    if asked.get('is4k'):
        item.update(told_4k(asked))
    elif status in UNANSWERED:
        item['state'] = UNANSWERED[status]
    elif server.state != 'ok' or not found:
        item['state'] = not_found(asked, server, arrs.now)
    if item['state'] in ('complete', 'partial') and not item['at'] and status == COMPLETED:
        item['at'] = asked.get('updatedAt') or ''
    return item


def unrequested(arrs, items):
    """What Sonarr and Radarr miss that no request names, one that got a no included: what their Wanted lists hold, by series."""
    asked = {(item['app'], item['arrId'], season) for item in items for season in item['seasons'] or [None]}
    wanted = []
    for series in arrs.series:
        seasons = [season['seasonNumber'] for season in series.get('seasons') or [] if series.get('monitored')
                   and figures(series, season['seasonNumber'])['episodeFileCount'] < figures(series, season['seasonNumber'])['episodeCount']
                   and ('sonarr', series['id'], season['seasonNumber']) not in asked]
        if seasons:
            wanted.append((series, seasons))
    arrs.read_episodes([(series, season) for series, seasons in wanted for season in seasons])
    # One that answered only in part can't say what it misses
    found = [poster(arrs.sonarr, series, entry('sonarr', key=f'series:{series["id"]}', asked=series.get('added') or '',
                                               **arrs.series_item(series, seasons))) for series, seasons in wanted if arrs.sonarr.state == 'ok']
    return found + [poster(arrs.radarr, film, entry('radarr', key=f'film:{film["id"]}', asked=film.get('added') or '', **arrs.film_item(film)))
                    for film in arrs.films if arrs.radarr.state == 'ok' and film.get('monitored') and not film.get('hasFile') and ('radarr', film['id'], None) not in asked]


def list_items(sonarr, radarr, seerr):
    sonarr, radarr, seerr = servers(sonarr, radarr, seerr)
    now = datetime.now(timezone.utc)
    with ThreadPoolExecutor(WORKERS) as pool:
        asked = pool.submit(seerr.ask, f'/request?take={REQUESTS}&skip=0&sort=added', {})
        arrs = Arrs(pool, sonarr, radarr, now)
        asked = asked.result().get('results') or []
        series = [(arrs.find('tv', one.get('media') or {}), one) for one in asked if kind_of(one) == 'tv' and not one.get('is4k')]
        arrs.read_episodes([(found, season) for found, one in series if found for season in asked_seasons(one)])
        items = list(pool.map(lambda one: request_item(one, arrs, seerr), asked))
        items += unrequested(arrs, items)
    sources = {server.name: server.told() for server in (seerr, sonarr, radarr)}
    if all(source['state'] != 'ok' for source in sources.values()):  # Nothing answered: what the shell holds stays
        worst = next((source for source in sources.values() if source['state'] != 'not_configured'), sources['seerr'])
        return {**worst, 'sources': sources}
    return {'items': items, 'sources': sources}


def told_steps(asked):
    """What Seerr recorded of a request: who asked and when, and its answer. It keeps no time for a yes once the request
    has moved on (its updatedAt moves with it), but for an administrator's own, approved as it was asked."""
    def who(user):
        return {'by': (user or {}).get('displayName') or '', 'you': (user or {}).get('id') == OWNER}
    by, answered = asked.get('requestedBy') or {}, asked.get('modifiedBy')
    status, updated, created = asked.get('status'), asked.get('updatedAt') or '', asked.get('createdAt') or ''
    steps = [{'kind': 'asked', 'at': created, **who(by)}]
    if status == DECLINED:
        steps.append({'kind': 'declined', 'at': updated, **who(answered)})
    elif status in (APPROVED, UNSENT, COMPLETED):
        itself = bool(answered and answered.get('id') == by.get('id') and (by.get('permissions') or 0) & ADMIN)
        steps.append({'kind': 'approved', 'at': created if itself else updated if status == APPROVED else '', 'itself': itself, **who(answered)})
        if status == UNSENT:
            steps.append({'kind': 'unsent', 'at': updated})
    return steps


def history_steps(records, numbers):
    """Sonarr's or Radarr's history as steps, oldest first: a pack's records are one copy, and a day's copies of
    one kind one step, as a season that came an episode at a time, each found and then imported, was ninety."""
    downloads = {}
    for record in records:
        kind = STEP_OF.get(record.get('eventType'))
        data = record.get('data') or {}
        if not kind or (kind == 'removed' and data.get('reason') == 'Upgrade'):  # Its better copy says so
            continue
        step = downloads.setdefault((kind, record.get('downloadId') or record['id']), {
            'kind': kind, 'at': record.get('date') or '', 'episodes': [], 'quality': [], 'languages': [], 'size': 0, 'copies': 1,
            'why': data.get('message') or ''})
        step['at'] = latest((step['at'], record.get('date')))
        # A pack's records each carry the pack's size; each file it leaves, its own
        size = int(data['size']) if str(data.get('size') or '').isdigit() else 0
        step['size'] = step['size'] + size if kind == 'arrived' else max(step['size'], size)
        add(step['quality'], [quality(record)])
        add(step['languages'], names(record.get('languages')))
        if record.get('episodeId') in numbers:
            add(step['episodes'], [numbers[record['episodeId']]])
    days = {}
    for step in sorted(downloads.values(), key=lambda step: order(step['at'])):
        told = days.setdefault((step['kind'], local_day(step['at'])), step)
        if told is not step:
            for field in ('episodes', 'quality', 'languages'):
                add(told[field], step[field])
            told.update(at=step['at'], why=step['why'], size=told['size'] + step['size'], copies=told['copies'] + 1)
    for step in days.values():
        step['episodes'].sort()
        step['quality'] = [name for name in step['quality'] if name]
    return sorted(days.values(), key=lambda step: order(step['at']))


def add(held, new):
    held += [value for value in new if value not in held]


def local_day(text):
    at = moment(text)
    return at.astimezone().date() if at else None


def watchable(jellyfin_url, item, told):
    """What Jellyfin has of it: its episodes of the seasons asked for (or the film), and which to play."""
    if not item['jellyfinId'] and not item['here']:
        return [], None
    try:
        if not jellyfin_url:
            raise Failure('not_configured', 'no Jellyfin URL')
        jellyfin = library.Jellyfin(jellyfin_url)
        id = item['jellyfinId'] or jellyfin_id(jellyfin, item)
        if not id:
            return [], None
        if item['kind'] == 'movie':
            found = [jellyfin.get(f'/Items/{id}?userId={jellyfin.user}&Fields=DateCreated')]
        else:
            listed = jellyfin.get(f'/Shows/{id}/Episodes?userId={jellyfin.user}&Fields=DateCreated&isMissing=false').get('Items') or []
            found = [episode for episode in listed if episode.get('LocationType') != 'Virtual' and episode.get('ParentIndexNumber') in item['seasons']]
    except Failure as failure:
        # Jellyfin answers 404 for one it no longer has, though Seerr still names it
        if failure.code != 404:
            told.update(state=failure.state, error=failure.error)
        return [], None
    if not found:
        return [], None
    first = next((one for one in found if not (one.get('UserData') or {}).get('Played')), found[0])
    return found, {'itemId': first['Id'], 'title': item['title'],
                   'url': f'{jellyfin.base}/web/#/details?id={first["Id"]}&serverId={first.get("ServerId", "")}'}


def jellyfin_id(jellyfin, item):
    """Jellyfin's id of what no request names, by its TMDB id among those of its name."""
    kind = 'Series' if item['kind'] == 'tv' else 'Movie'
    listed = jellyfin.get(f'/Items?userId={jellyfin.user}&IncludeItemTypes={kind}&Recursive=true&Fields=ProviderIds'
                          f'&searchTerm={urllib.parse.quote(item["title"], safe="")}').get('Items') or []
    return next((one['Id'] for one in listed if (one.get('ProviderIds') or {}).get('Tmdb') == str(item['tmdbId'])), '')


def page(sonarr, radarr, seerr, jellyfin_url, given):
    sonarr, radarr, seerr = servers(sonarr, radarr, seerr)
    item = entry(**json.loads(given))
    series = item['kind'] == 'tv'
    server = sonarr if series else radarr
    now = datetime.now(timezone.utc)
    told = {'state': 'ok', 'error': ''}
    # Seerr first: whether it has its yes, for which seasons and of what is its to say
    asked = seerr.ask(f'/request/{item["request"]}', {}, True) if item['request'] else {}
    if asked and series and asked_seasons(asked) != item['seasons']:
        item.update(NOTHING, seasons=asked_seasons(asked), state='unknown')
    id, seasons = item['arrId'], item['seasons']
    if asked.get('is4k'):
        item.update(told_4k(asked))
    elif asked:
        item['jellyfinId'] = (asked.get('media') or {}).get('jellyfinMediaId') or item['jellyfinId']
        if not id and asked.get('status') not in UNANSWERED:
            id = held_id(server, item['kind'], asked.get('media') or {})
    with ThreadPoolExecutor(WORKERS) as pool:
        def ask(path, empty):
            return pool.submit(server.ask, path, empty, True) if id else None
        found = ask(f'/series/{id}' if series else f'/movie/{id}', {})
        queue = ask('/queue?pageSize=1000', {})
        listed = [ask(f'/episode?seriesId={id}&includeEpisodeFile=true{path}', []) for path in
                  ([f'&seasonNumber={season}' for season in seasons] if len(seasons) < WHOLE_SERIES else [''])] if series and id else []
        # The history of the events it tells alone: with those it ignored, a long series' takes seconds
        events = [ask(f'/history/{"series?seriesId" if series else "movie?movieId"}={id}&eventType={event}', [])
                  for event in EVENTS[item['app']]] if id else []
        watching = pool.submit(watchable, jellyfin_url, dict(item), told) if item['jellyfinId'] or item['here'] else None
        found, queue = (one.result() if one else {} for one in (found, queue))
        episodes = [episode for one in listed for episode in one.result() if episode['seasonNumber'] in seasons]
        records = [record for one in events for record in one.result()]
    if server.state != 'ok':  # Part of an answer decides nothing: what was known stays
        found = {}
    queue = queue.get('records') or []
    queued = {}  # An episode's downloads, by its id: one that failed stays beside its next try
    if found and series:
        by_season = {season: [] for season in seasons}
        for episode in episodes:
            by_season[episode['seasonNumber']].append(episode)
        mine = [record for record in queue if record.get('seriesId') == id and record.get('seasonNumber') in seasons]
        for record in mine:
            queued.setdefault(record.get('episodeId'), []).append(record)
        counts, download = count(found, seasons, by_season, queued, now), downloaded(mine)
    elif found:
        mine = [record for record in queue if record.get('movieId') == id]
        counts, download = film_counts(found, {id} if mine else set()), downloaded(mine)
        file = found.get('movieFile') or {}
        item.update(at=file.get('dateAdded') or item['at'], quality=quality(file), languages=names(file.get('languages')))
    if found:
        item.update(counts, arrId=id, download=download)
    known = item['state'] in UNANSWERED.values()  # Seerr's own word, when the list was read
    if item['request'] and not asked and seerr.state == 'ok':
        item['state'] = 'gone'
    elif asked.get('status') in UNANSWERED:
        item['state'] = UNANSWERED[asked['status']]
    elif not asked and known or asked.get('is4k'):
        pass
    elif found:
        item['state'] = standing(counts, download)
    elif asked and (server.state == 'ok' or known or item['state'] == 'unknown'):
        item['state'] = not_found(asked, server, now)
    elif id and server.state == 'ok':
        item['state'] = 'gone'
    in_jellyfin, play = watching.result() if watching else watchable(jellyfin_url, item, told)  # It may have come since the list was read
    steps = told_steps(asked) if asked else []
    if found and not item['request']:
        steps.append({'kind': 'added', 'at': found.get('added') or ''})
    rows = []
    if found and series:
        ids = {(one.get('ParentIndexNumber'), one.get('IndexNumber')): one['Id'] for one in in_jellyfin}
        rows = [episode_row(found, episode, queued, ids, now) for episode in sorted(episodes, key=lambda one: (one['seasonNumber'], one['episodeNumber']))]
        numbers = {episode['id']: [episode['seasonNumber'], episode['episodeNumber']] for episode in episodes}
        steps += history_steps([record for record in records if record.get('episodeId') in numbers], numbers)
    elif found:
        steps += history_steps(records, {})
    if in_jellyfin:
        steps.append({'kind': 'watchable', 'at': latest(one.get('DateCreated') for one in in_jellyfin), 'count': len(in_jellyfin)})
    return {'item': item, 'steps': steps, 'episodes': rows, 'play': play,
            'sources': {**{one.name: one.told() for one in (seerr, server)}, 'jellyfin': told}}


def held_id(server, kind, media):
    """Sonarr's or Radarr's id of Seerr's media, or None where it isn't there."""
    field = 'tvdbId' if kind == 'tv' and media.get('tvdbId') else 'tmdbId'
    path = f'/{"series" if kind == "tv" else "movie"}' + (f'?{field}={media[field]}' if media.get(field) and (kind, field) != ('tv', 'tmdbId') else '')
    return (find(server.ask(path, []), kind, media) or {}).get('id')


def episode_row(series, episode, queued, ids, now):
    file, download = episode.get('episodeFile') or {}, downloaded(queued.get(episode['id']))
    return {'id': episode['id'], 'season': episode['seasonNumber'], 'number': episode['episodeNumber'], 'name': episode.get('title') or '',
            'state': episode_state(series, episode, queued, now), 'airs': episode.get('airDateUtc') or '', 'looked': episode.get('lastSearchTime') or '',
            'quality': quality(file), 'languages': names(file.get('languages')), 'progress': download['progress'] if download else 0,
            'jellyfinId': ids.get((episode['seasonNumber'], episode['episodeNumber']), '')}


def covers(command, id, season, one):
    """Whether a search asks for that episode or film, by itself or with its season or series."""
    body, name = command.get('body') or {}, command.get('name')
    return one in (body.get('episodeIds') or body.get('movieIds') or []) or body.get('seriesId') == id and (
        name == 'SeriesSearch' or name == 'SeasonSearch' and body.get('seasonNumber') == season)


def look(app, base, id, seasons='', episode=None):
    server = Server(app, base, '/api/v3')
    if server.state != 'ok':
        raise Failure(server.state, server.error)
    queue = server.get('/queue?pageSize=1000').get('records') or []
    active = [command for command in server.get('/command') if command.get('status') in ('queued', 'started')]
    commands, running, looked = [], [], 0

    def wanted(ids, season=None):
        """Those no search it is at already covers; that one is followed instead."""
        nonlocal looked
        looked += len(ids)
        left = []
        for one in ids:
            at_it = next((command['id'] for command in active if covers(command, int(id), season, one)), None)
            if at_it is None:
                left.append(one)
            elif at_it not in running:
                running.append(at_it)
        return left

    if app == 'radarr':
        film = server.get(f'/movie/{id}')
        if left := wanted([film['id']] if film_counts(film, {record.get('movieId') for record in queue})['missing'] else []):
            commands.append({'name': 'MoviesSearch', 'movieIds': left})
    else:
        series, now = server.get(f'/series/{id}'), datetime.now(timezone.utc)
        queued = {record.get('episodeId') for record in queue}
        one_by_one = []
        for season in (int(season) for season in seasons.split(',')):
            episodes = server.get(f'/episode?seriesId={id}&seasonNumber={season}')
            left = wanted([one['id'] for one in episodes if episode_state(series, one, queued, now) == 'missing' and episode in (None, str(one['id']))], season)
            # A season missing whole is looked for as one, as packs are; else Sonarr would look for more than what's missing
            if len(left) == len(episodes) > 1:
                commands.append({'name': 'SeasonSearch', 'seriesId': int(id), 'seasonNumber': season})
            else:
                one_by_one += left
        if one_by_one:
            commands.append({'name': 'EpisodeSearch', 'episodeIds': one_by_one})
    headers = {**server.headers, 'Content-Type': 'application/json'}
    running += [request(f'{server.base}/api/v3/command', headers, json.dumps(command).encode())['id'] for command in commands]
    if not running:
        return {'looked': 0}
    print(json.dumps({'step': 'looking'}), flush=True)
    found, until = 0, time.monotonic() + LOOK_WAIT
    while running and time.monotonic() < until:
        try:
            command = server.get(f'/command/{running[0]}')
        except Failure:  # It was taken: one unread answer doesn't undo it
            command = {}
        if command.get('status') in ('failed', 'aborted', 'cancelled', 'orphaned') or command.get('result') == 'unsuccessful':
            raise Failure('failed', command.get('message') or f'{app.capitalize()} stopped looking')
        if command.get('status') == 'completed':
            running.pop(0)
            took = re.search(r'(\d+) reports? downloaded', command.get('message') or '')
            found = None if found is None or took is None else found + int(took[1])
        else:
            time.sleep(LOOK_EVERY)
    return {'looked': looked, **({'still': True} if running else {} if found is None else {'found': found})}


def digits(text):
    return text.isascii() and text.isdigit()


def main(args):
    commands = {'list': (list_items, (4,)), 'page': (page, (6,)), 'look': (look, (4, 5, 6))}
    if not args or args[0] not in commands or len(args) not in commands[args[0]][1]:
        sys.exit(__doc__)
    if args[0] == 'look' and not (args[1] in ('sonarr', 'radarr') and digits(args[3]) and (args[1] == 'sonarr') == (len(args) > 4)
                                  and all(digits(number) for part in args[4:] for number in part.split(','))):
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
    if answer['sources']['seerr']['state'] in ('ok', 'not_configured'):  # Else it lacks every request
        library.keep('requests', answer)
    if library.used:
        library.prune()


if __name__ == '__main__':
    main(sys.argv[1:])
