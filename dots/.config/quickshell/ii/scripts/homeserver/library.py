#!/usr/bin/env python3
"""The media cards' and the left sidebar's way to the homeserver: what they show, as one JSON object on stdout.

    library.py read <Kavita URL>
    library.py watch <Jellyfin URL> <Sonarr URL> <Radarr URL> <Seerr URL>
    library.py search <Kavita URL> <Jellyfin URL> <words> [full]
    library.py videos <Jellyfin URL> <words> <start>
    library.py video-list <Jellyfin URL> <newest|title|year|unwatched> <all|film|series> <genre, or ""> <next, or ""> <count>
    library.py sets <sets folder>
    library.py save-playlist <Navidrome URL> <name>    (the tracks as JSON on stdin: [{"artist", "title"}])
    library.py shelves <Kavita URL>
    library.py genre-series <Kavita URL> <genre id>
    library.py authors <Kavita URL>
    library.py book <Kavita URL> <read|unread|later|not-later|off-deck|collect> <series id> [collection id]
    library.py video <Jellyfin URL> <watched|unwatched|forget> <item id>
    library.py item <Jellyfin URL> <item id> [season id]
    library.py series <Kavita URL> <series id>
    library.py request <Seerr URL> <approve|decline> <request id>
    library.py seerr-search <Seerr URL> <words>
    library.py ask <Seerr URL> <movie|tv> <TMDB id>
    library.py photos <Immich URL>
    library.py album <Immich URL> <album id> <asc|desc> <cursor, or "">
    library.py photo-preview <Immich URL> <asset id>
    library.py photo-play <Immich URL> <asset id>
    library.py photo-save <Immich URL> <asset id> <folder>
    library.py favourite <Immich URL> <asset id> <on|off>
    library.py documents <Paperless URL>
    library.py document-search <Paperless URL> <words>
    library.py document-reviewed <Paperless URL> <document id>
    library.py document-add <Paperless URL> <file>
    library.py document-list <Paperless URL> <page> <document type id, or ""> <correspondent id, or "">
    library.py document-page <Paperless URL> <document id>
    library.py document-open <Paperless URL> <document id>
    library.py document-save <Paperless URL> <document id> <folder>
    library.py document-choices <Paperless URL>
    library.py document-edit <Paperless URL> <document id> < <the changes, as JSON>

Every answer has a "state" and an "error" as homeserver.py's do: "ok", "not_configured" (no key in
the keyring), "rejected" (the key was refused) or "unreachable".  Each item carries what the shell
draws and does: a "title", a "cover" (a file on this computer, or "" while there is none) and a "url"
to open.

read: {"continue": [item], "libraries": [{"id", "name"}], "genres": [{"id", "title"}], "series": [item]}, the series of every
library, the newest added to Kavita first (by name among those of one moment, one with no date
last), and the genres any has, by name (left out when Kavita can't say them); an item is {"seriesId", "libraryId", "kind" ("book" or "manga"),
"title", "subtitle", "cover", "progress" (0..1), "url"}, a series with its "sort" too, what its title sorts by (sortable).  A "continue" item's url opens the chapter to read next in Kavita's
reader; a series' url opens its page.
watch: {"resume": [item], "nextUp": [item], "calendar": {...}, "requests": {...}};
an item is {"itemId", "title", "subtitle", "episode" ("S2E7", or ""), "left" (minutes left of it, 0 when not started),
"cover", "progress", "played" (watched to the end), "kind", "url"} (kind is Jellyfin's:
Episode, Movie, Series, Season), its url its page in Jellyfin's web client (jellyfin_player.py plays it in
a window of its own).  "calendar" is this week's (Monday to Sunday)
episodes and films from Sonarr and Radarr, "requests" Seerr's latest; each is {"state", "error",
"items"} of its own, so one without a key leaves the rest: a calendar item is {"title", "subtitle",
"date" (ISO, UTC), "source" ("sonarr" or "radarr"), "itemId" (the series or film in Jellyfin, told by its TVDB, TMDB or
IMDb id, or "" when Jellyfin hasn't it)}, a request {"id", "title", "subtitle" (its status, to
show), "status" (available, partial, requested, pending, declined or failed), "year", "kind" ("movie"
or "tv")}.  An empty URL is a source that isn't set up.
search: {"words", "items": [{"title", "subtitle", "kind", "url", ...}]}, the series in Kavita (with their "seriesId"
and "libraryId") and the films and series in Jellyfin (with their "itemId" and "played") whose names have the
words, Kavita's first; kind is "manga", "book", "film" or "series",
subtitle its library (Kavita) or year (Jellyfin), url what the shell opens for it.  A source that
fails leaves the other's items, its reason in "error"; the state is the failure only when both fail.
"videoTotal" is how many films and series Jellyfin has for the words, of which the first few are in "items".
A film or series has its "tmdbId" too ("" when Jellyfin knows none), as a match of Seerr's does.
With "full" (the cards' and tabs' search, not the launcher's) a film or series has its "cover", its poster's address in
Jellyfin, which needs no key, so a row fetches it after it shows; the series whose writer has the words come after those whose names do,
"byAuthor" and their writer before the library in "subtitle", whatever the accents of either; and each book says its
"authors", so what a catalogue finds of the same name can be told from it.
videos: {"words", "items", "total"}, the next page of Jellyfin's films and series for the words, with their covers, from the
start'th (counted from 0), as search lists them: Watch's search takes it as its end comes near.
video-list: {"order", "items", "next", "total", "genres"}, `count` of Jellyfin's films and series in that order, of that kind and
genre, from where "next" says (the first ones for ""), each as watch's items; its own "next" is where the following ones
start, "" after the last, and "total" how many there are in all.  "newest" is by when a film or a series' newest episode
came, "unwatched" those not watched to the end first, by title.  "genres" are those any of that kind has, by name, with the first
items alone, and left out when Jellyfin can't say them.
seerr-search: {"words", "items": [{"tmdbId", "kind" ("movie" or "tv"), "title", "year", "status", "itemId", "cover"}]}, what Seerr
finds for the words, searched in Spanish (Spain), then in English if that finds nothing; a year
at the end of words that find nothing ("juegos del hambre 2012") is searched without, and picks the matches of that year.
Those whose title is the words come first; status is "available", "partial", "requested" or "" (not asked for yet), as
watch's requests say, "itemId" Jellyfin's id of it, or "", and "cover" its poster's address in Seerr, which fetches it as for
its own pages, so the matches are asked for nowhere else, or "".
item: {"item", "seasons", "season", "episodes"}, what the Watching card's page shows of a film, series or episode, read
only.  "item" is {"itemId" (what Play, Mark as watched and Remove from Continue watching act on: the film, or the
series' episode to watch next), "kind" ("film" or "series"), "title" (the film's or series' name), "next" (the episode to
watch next, "S2E7 · Name", or ""), "year", "genres", "minutes" (its length), "left" (minutes left of it, 0 when not
started), "progress" (0..1), "played", "overview" (the series' for an episode), "cover", "url" (its page in Jellyfin's
web client)}.  A series' "seasons" are [{"id", "name"}], "season" the one shown (the next episode's,
or the given season id) and "episodes" its [{"itemId", "number", "name", "minutes", "left", "progress", "played",
"url"}]; a film has none.
series: {"item", "parts"}, what the Reading card's page shows of a series in Kavita, read only.  "item" is {"seriesId",
"libraryId", "kind" ("book" or "manga", as search says), "title", "next" (the chapter Continue reading opens, without the
series' name, or "" for a book of one part), "year", "writers", "genres", "summary" (plain text), "pages", "pagesRead",
"progress" (0..1), "read" (read to the end), "url" (that chapter in Kavita's reader)}.  "parts" are its volumes in
order, then the chapters in no volume, each {"id", "kind" ("volume" or "chapter"), "number", "title", "chapters" (a
volume's), "pages", "pagesRead", "progress", "read", "url" (its first chapter not read to the end, else its first, in the
reader)}; its specials are left out.
sets: {"sets": [{"name", "path", "recorded" (s), "seconds", "tracks": [track]}]}, the recorded DJ sets
in the folder, newest first; a track is {"time" (s into the set), "artist", "title", "bpm", "key",
"file"}, from the set's .decks.json (when each track went on air, with its BPM and
key) or else its .cue (rekordbox: no BPM or key), or none.
save-playlist: saves the tracks to Navidrome as the playlist of that name, adding them to one of
yours that has it, else a new one: {"playlist": {"id", "name"}, "added", "missing": [track]}; a track
Navidrome doesn't have (matched by artist and title; it files songs by their tags, not the DJ folders)
is left out and listed in "missing".
It runs only when a set's "Save as playlist" is chosen in Music.
shelves: {"collections": [{"id", "title", "cover", "seriesIds"}], "later": [series id]}, Kavita's collections
(the ones you own, by title) with the series in each, and its "Want to read" list, which the shell calls Read later.
genre-series: {"seriesIds"}, the series of a genre (one of read's).
authors: who wrote each series.  Kavita says it a series at a time, so what it said is kept (authors.json) and only a series that is
new, changed, or asked about long ago is asked again, so a run stopped halfway is carried on by the next.  Before its answer it prints
{"kept": authors, "at"}, all it kept and when it last wrote it (ms), and then a line of {"authors": authors} for each batch that comes, "authors" being
{"<series id>": {"names" (to show), "sort" (what the first sorts by)}}.  A run that got no answer about some series asks for the rest,
and with Kavita still answering it ends as "incomplete": all that can be had now.
photos: {"memories": [memory], "recent": [photo], "albums": [album]}, what the Photos tab shows from Immich (its
memories, a search and its albums).  A memory is today's On this day, one a year, newest first: {"id", "year", "title"
("3 years ago"), "subtitle" (its count, to show), "count", "cover" (its first photo's), "url", "assets" (its photos,
each a photo without a cover)}; a photo is one of the RECENT latest on the timeline (not archived, hidden or in the
trash): {"id", "cover", "video", "favorite", "taken" (ISO, UTC), "url"}; an album {"id", "title", "subtitle" ("12
items"), "count", "order" (its photos', "asc" or "desc" by day), "cover", "url"}, the one with the newest photo first.
Each url opens it in Immich's web client (/memories/<id>, /photos/<id>, /albums/<id>).
album: {"photos": [photo], "next"}, a page of ALBUM_PAGE of an album's photos in that order, archived ones too, as
Immich shows it; "next" is the cursor its next page starts at, or "" after the last.  As read, it answers with the
covers the cache has and sends the others after, by photo id.
photo-preview: {"path"}, the photo's preview (Immich's large thumbnail; a video's is a still) as a file in the cache,
for the shell's viewers.  photo-play: plays a video in a window of mpv's, and answers once it plays: "not_installed"
without mpv, "failed" when it wouldn't play.  mpv reads the key from a pipe, and with --no-config neither a log-file
of the user's mpv.conf nor a script of theirs sees it; what it says goes to memory alone.
photo-save: {"path"}, the photo's original downloaded into the folder under its own name (a number added
before its extension if that name is taken); Immich needs asset.download for it.
documents: {"inboxTags", "waiting": [document], "waitingCount", "latest": [document], "count"}, what Documents shows
from Paperless-ngx: the documents that wait in its inbox (those with any of its inbox tags, whose ids "inboxTags" are,
none when it has none) and the latest added, each list newest added first and its count all there are;
a document is {"id", "title", "correspondent" (its name, or ""), "type" (its document type's name, or ""), "created"
(YYYY-MM-DD), "added" (ISO), "cover" (its thumbnail), "url" (its page in Paperless's web client)}.
document-list: {"documents": [document], "count", "more", "types", "correspondents"}, a page of DOCUMENT_PAGE of all
the documents, newest added first, of that type and from that correspondent when given; "count" is all that match,
"more" whether a page comes after this one.  "types" (the most used first) and "correspondents" (by name) are those
with any document, each {"id", "name", "count"}, for the tab's filters.
document-page: {"document"}, one document as document-list's with its "pages" (0 when Paperless didn't count them),
"tags" (names) and "tagIds" beside them, "typeId" and "correspondentId" (null with none), "canChange" (whether this
account may edit it), "inbox" (whether it has an inbox tag), "fileName" (its original file's name), "text" (all of its
text, up to TEXT_CHARACTERS) and "textCut" (whether there is more).  Its pages are paperless_reader.py's.
document-open: {"path"}, the document's PDF (Paperless's archived copy, or its original where it made none) downloaded
into the cache and opened in the desktop's default viewer, or in a PDF reader when that default is a browser (viewer).
document-save: {"path"}, its original file downloaded into the folder under its own name, a number added before its extension if that name is taken.
document-choices: {"type", "correspondent", "tags"}, every one there is to pick from for an edit, each {"id", "name"}.
document-search: {"query", "documents": [document], "count"}, Paperless's full-text search for the words, best match
first, each document with its "highlights": the bits of its text that matched, as plain text.
The commands below write, each only when a button or menu entry asks for it, and answer {"state", "error"}, as
save-playlist does with what it saved:
book: marks a series read or unread, adds it to or takes it off Read later, drops it from Continue reading
(Kavita's on deck) or adds it to the collection of that id.
video: marks a film or episode watched or not, or forgets how far in it is (drops it from Continue watching).
request: approves or declines a Seerr request.
ask: asks Seerr for a film, or a series with all its seasons, by its TMDB id (seerr-search's tmdbId).
favourite: marks a photo as a favourite in Immich, or not: the one write to Immich, which needs asset.update.
document-reviewed: takes every inbox tag off a document in Paperless, and leaves its other tags.
document-add: sends a file to Paperless and follows its reading to the end.  Before its answer it prints a line for
each step, {"step": "uploading"} and then {"step": "reading"} (Paperless consuming it), and answers with "step"
"added" and the new document's "id", or "refused" and Paperless's own "reason" in words.
document-edit: writes to a document the changes alone, any of {"title", "type", "correspondent", "addTags", "removeTags"},
in one write, so it takes all of them or none.  A type or correspondent is an id, null for none, or {"name"} for a new
one, which is made first, or found when there is one of that name by now; addTags is a list of those, and removeTags of
ids alone, none of them one put on.  The tags are put on and taken off what the document has right before the write, as
Paperless's own call for that (bulk_edit's modify_tags) answers before it is done.  A write whose answer is lost is looked for in the document, and never sent again.  It answers {"document"}, as document-page's once written (without it when
only the reading back failed), or the state "refused" with Paperless's own words in "error", or that this account may not
make a new name, and the "field" it is of, "forbidden" (this account may not change it), "gone" (it was deleted) or "unknown" (it may be written or not: the
document couldn't be read after its answer was lost, or Paperless's answer still has a tag that was taken off).

Covers are cached in $XDG_CACHE_HOME/quickshell/media/library/<source>/, named by the server's own
cover tag (Kavita's cover file name), so a changed cover is a new file and an unchanged one is
never fetched twice (Jellyfin's are named by its image tag, Immich's by the asset's id and thumbhash, an album's by its cover's id and newest asset change,
Paperless's by the document's id and when it last changed).
Kavita 0.9.2 names no cover file any more, only whether there is one (hasCoverImage).  A series' cover is then named
by when its last chapter came and whether its cover is locked, which is what the series tells of a new cover: one
Kavita makes again with neither moving (all covers regenerated, another image format, a second cover set by hand
over a locked one) stays the old one here until
its file goes, as asking for each of a library's covers on every read is the alternative.  A collection tells nothing,
and there are few, so its cover is named by the Last-Modified it came with and each run asks whether it changed
since (a 304 when it didn't).
read, shelves, video-list and album don't wait for covers: their answer goes out as soon as Kavita has listed, each item with the cover
the cache already has or "" (a collection's with the one kept, not yet asked about), and the covers still to come
follow from the same run as lines of {"covers": {"<series, collection, photo or Jellyfin id>": file}}, a batch every COVER_BATCH
seconds, in the answer's order.  A library's first read is every cover it has, minutes of them, and the shell showed
no book until the last was down.  The answer kept for the next start is the whole one, written once they are all in.
Each use of a cover marks it used (its
modification time), and once the covers that may go pass COVER_CAP the least recently used go: never one this run
handed out or one a kept answer names (the shell is showing those), and those don't count toward the cap, as when they
alone passed it, every run deleted every other cover, the previews earlier runs had just handed to the viewer too.  The last good answer to read, shelves, watch, photos and documents, and to video-list with no filter, is kept beside them as <command>.json,
which the shell shows at once as it starts, until a fresh answer comes.  The keys are read from the keyring
here (secret-tool, service illogical-impulse-bar, account kavita, jellyfin, sonarr, radarr, seerr, immich or paperless,
and navidrome as "user:password")
and live in this process alone: covers are fetched with a header, never with a key in a URL, so no
key reaches QML, a command line, a file or a log.
"""
import hashlib
import heapq
import html
import json
import os
import secrets
import re
import shutil
import socket
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import formatdate, parsedate_to_datetime
from itertools import islice
from pathlib import Path

import homeserver
from homeserver import TIMEOUT, Failure, request, secret

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'music'))
from dj import AUDIO, recorded, seconds  # noqa: E402

CONTINUE = 12  # Series in "Continue reading"
PAGE = 500  # Series per request to Kavita's all-v2
WORKERS = 8  # Covers fetched at once
CACHE = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'quickshell/media/library'
COVER_CAP = 300 * 1024 * 1024  # Bytes of covers kept; past it the least recently used go
ABANDONED = 3600  # Seconds after which a file still half written is one whose run was killed: each is written in one go
COVER_BATCH = 0.5  # Seconds of covers landing that go to the shell as one line
KEPT_ANSWERS = ('read', 'shelves', 'watch', 'video-list', 'photos', 'documents', 'requests', 'read-requests', 'music-requests')  # Commands (the last three, media_requests.py's, book_requests.py's and music_requests.py's) whose last good answer is kept for the shell's next start
used = set()  # The covers this run handed out, which pruning leaves
awaited = {}  # The covers an answer went out without, by id: [fetch, the answer's items that wait for it] (covered, land)
# Kavita's MangaFormat for the series whose reader is not the image one (src/app/_models/manga-format.ts).
READER = {3: 'book', 4: 'pdf'}
RECENT = 24  # Photos in Photos' Recent: whole rows of 3, 4 or 6
ALBUM_PAGE = 120  # Photos in each page of an album: whole rows too
PLAY_WAIT = 20  # Seconds a video has to start: a server's disk may be asleep
DOCUMENTS = 12  # Documents in each of Documents' lists: the inbox's and the latest added
DOCUMENT_FIELDS = 'id,title,correspondent,document_type,created,added,modified'  # Not its text, which can be long
# Paperless's API version 9, the oldest it still serves, in which "created" is a date (what is read here is the same in
# 10); a server that serves no 9 answers 406, and is asked again with none, for its own default
PAPERLESS_VERSION = 'application/json; version=9'
EVERY_TAG = 100000  # Paperless's largest page: its tags can't be filtered by inbox, so all are listed at once
ROW = 12  # Items in each of Watch's rows
REQUESTS = 10  # Seerr's latest requests
SEARCHED = 8  # Results from each source in a search
AUTHOR_LEAST = 3  # Letters an author is looked for by: fewer are in too many names
AUTHORS = 20  # Writers whose series a search asks for, a request each
WRITER_ROLE = 3  # Kavita's PersonRole.Writer
BY_WRITER = {'comparison': 0, 'field': 17}  # Kavita's FilterComparison.Equal and FilterField.Writers
BY_GENRE = {'comparison': 0, 'field': 18}  # FilterField.Genres
AUTHORS_WORKERS = 2  # Series asked about at once: a first time is thousands of them, to a server at home
AUTHORS_AT_ONCE = 32  # Series whose authors are told and kept together: about a second's
AUTHORS_AGE = 30 * 86400  # Seconds after which a series' authors are asked again, as somebody may have corrected them
SEERR_FOUND = 10  # Seerr's matches in a search
TMDB_POSTER = 'https://image.tmdb.org/t/p/w300_and_h450_face'  # The size Seerr's own pages show, which it has at hand
SEERR_LANGUAGES = ('es-ES', 'en')  # Seerr's search, a language after another: its titles come back in the first that finds any
TRAILING_YEAR = re.compile(r'^(.*\S)\s+((?:19|20)\d\d)$')
VIDEO_PAGE = 24  # Films and series in each further page of Watch's search
VIDEOS_KEPT = 60  # Of Watch's library, for the shell's next start: as many as it asks for at once
VIDEO_KINDS = {'all': ('Series', 'Movie'), 'film': ('Movie',), 'series': ('Series',)}
# The fields each order of Watch's library sorts by, "-" for the largest first: the later ones tell two alike apart, so that no
# page repeats or misses one
VIDEO_ORDERS = dict([('title', ['SortName', 'ProductionYear']), ('year', ['-ProductionYear', 'SortName']), ('unwatched', ['IsPlayed', 'SortName', 'ProductionYear'])])
NEWEST = {'Series': '-DateLastContentAdded', 'Movie': '-DateCreated'}  # Jellyfin has no one field for both, so "newest" merges two lists
# Seerr's media status (its MediaStatus): pending and processing are requested, 4 and 5 in the library.
SEERR_STATUS = {2: 'requested', 3: 'requested', 4: 'partial', 5: 'available'}
# Seerr's request status (MediaRequestStatus): what a request whose media isn't in the library yet says.
REQUEST_STATUS = {1: 'pending', 3: 'declined', 4: 'failed'}
STATUS_TEXT = {'available': 'Available', 'partial': 'Partly in', 'requested': 'Requested', 'pending': 'Pending',
               'declined': 'Declined', 'failed': 'Failed'}


def redacted(text, *secrets):
    for value in secrets:
        if value:
            text = text.replace(value, '<redacted>')
    return text


def fetch(url, headers):
    """The raw body of a GET, for images."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=TIMEOUT) as response:
            return response.read()
    except (urllib.error.URLError, OSError, ValueError):
        return None


def filed(name):
    return re.sub(r'[^\w.-]', '_', name)


def cached(source, name, url, headers, get=fetch):
    """The cover at url as a file in the cache under name, fetched once (by get); "" when it can't be had."""
    path = CACHE / source / filed(name)
    try:
        os.utime(path)
    except FileNotFoundError:
        data = get(url, headers)
        if not data:
            return ''
        store(path, data)
    used.add(path)
    return str(path)


def covered(item, id, now, fetch):
    """The answer's item with the cover it has now; fetch brings the one it should have once the answer is out (land)."""
    item['cover'] = now
    if fetch:
        awaited.setdefault(id, [fetch, []])[1].append(item)
    return item


def land():
    """Fetches the covers the answer went out without, in its order, and tells the shell of each that came or changed."""
    landed, told = {}, time.monotonic()

    def tell():
        if landed:
            print(json.dumps({'covers': landed}), flush=True)
            landed.clear()

    with ThreadPoolExecutor(WORKERS) as pool:
        for id, cover in zip(awaited, pool.map(lambda waiting: waiting[0](), list(awaited.values()))):
            items = awaited[id][1]
            if cover != items[0]['cover']:
                landed[id] = cover
                for item in items:
                    item['cover'] = cover
            if time.monotonic() - told >= COVER_BATCH:
                tell()
                told = time.monotonic()
    tell()


def store(path, data):
    """Writes the file whole or not at all, through one of this write's own, as another run may be writing the same."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f'{path.name}.{secrets.token_hex(6)}.part')
    try:
        partial.write_bytes(data)
        partial.replace(path)
    except OSError:  # The disk is full
        partial.unlink(missing_ok=True)
        raise


def private(folder):
    """Makes the folder, or one made before, the user's alone."""
    folder.mkdir(parents=True, exist_ok=True)
    folder.chmod(0o700)


def revalidable(source, name):
    """The file revalidated last kept for name, or None."""
    stamps = [int(stamp) for stamp in (path.name[len(name) + 2:] for path in (CACHE / source).glob(f'{name}-m*')) if stamp.isdigit()]
    return CACHE / source / f'{name}-m{max(stamps)}' if stamps else None


def revalidated(source, name, url, headers):
    """The cover at url, of which the server names no version: kept as <name>-m<its Last-Modified>, and fetched again
    only if it changed since (a 304 otherwise).  The one kept is the answer too while the server can't be asked."""
    folder = CACHE / source
    held = revalidable(source, name)
    since = {'If-Modified-Since': formatdate(int(held.name[len(name) + 2:]), usegmt=True)} if held else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={**headers, **since}), timeout=TIMEOUT) as response:
            data, modified = response.read(), response.headers.get('Last-Modified')
    except (urllib.error.URLError, OSError, ValueError):  # A 304 among them
        data = None
    if data:
        try:
            stamp = int(parsedate_to_datetime(modified).timestamp())
        except (TypeError, ValueError):
            stamp = 0  # No date to ask by: fetched on each run
        fresh = folder / f'{name}-m{stamp}'
        store(fresh, data)
        if held and held != fresh:
            held.unlink(missing_ok=True)  # One is kept, so an earlier date than the last (a cover restored) isn't passed over
        held = fresh
    try:
        os.utime(held)
    except (FileNotFoundError, TypeError):  # None kept, or pruned by another run meanwhile
        return ''
    used.add(held)
    return str(held)


def shown():
    """The covers the kept answers name: what the shell shows from the other commands' last runs."""
    def covers(value):
        if isinstance(value, dict):
            yield from (Path(cover) for key, cover in value.items() if key == 'cover' and cover)
            value = list(value.values())
        if isinstance(value, list):
            for item in value:
                yield from covers(item)
    names = set()
    for command in KEPT_ANSWERS:
        try:
            names.update(covers(json.loads((CACHE / f'{command}.json').read_text())))
        except (OSError, ValueError):
            continue
    return names


def prune():
    """Deletes the least recently used covers until those that may go fit COVER_CAP, leaving the ones in use."""
    covers = []
    for entry in CACHE.glob('*/*'):
        try:
            stat = entry.stat()
        except FileNotFoundError:
            continue
        if entry.suffix != '.part':
            covers.append((stat, entry))
        elif time.time() - stat.st_mtime > ABANDONED:
            entry.unlink(missing_ok=True)
    total = sum(stat.st_size for stat, _ in covers)
    if total <= COVER_CAP:
        return
    kept = used | shown()
    covers = [(stat, entry) for stat, entry in covers if entry not in kept]
    total = sum(stat.st_size for stat, _ in covers)
    for stat, entry in sorted(covers, key=lambda cover: cover[0].st_mtime):
        if total <= COVER_CAP:
            return
        entry.unlink(missing_ok=True)
        total -= stat.st_size


def keep(command, answer):
    """The answer as the shell's starting point next time, written whole or not at all."""
    store(CACHE / f'{command}.json', json.dumps(dict(answer, at=int(time.time() * 1000))).encode())  # When, for the shell to say how old it is


def spared(ask, none):
    """What ask answers, or `none` if it fails: for an extra whose answer goes out without it."""
    try:
        return ask()
    except Failure:
        return none


def progress(read, total):
    return round(min(1, read / total), 4) if total else 0


class Kavita:
    def __init__(self, base):
        self.base = base.rstrip('/')
        key = secret('kavita')
        try:
            login = request(f'{self.base}/api/Plugin/authenticate?apiKey={urllib.parse.quote(key)}'
                            f'&pluginName=illogical-impulse', {'Content-Type': 'application/json'}, b'')
        except Failure as failure:
            raise Failure(failure.state, redacted(failure.error, key))
        self.headers = {'Authorization': f'Bearer {login["token"]}', 'Content-Type': 'application/json'}

    def get(self, path, body=None):
        # A long series' volumes are 150 KB, and 14 so: a trip there and back rather than several
        return request(self.base + path, {**self.headers, 'Accept-Encoding': 'gzip'}, None if body is None else json.dumps(body).encode())

    def together(self, *asks):
        """The answers of requests that don't wait for each other, each a path or what asks for it, in their order."""
        with ThreadPoolExecutor(len(asks)) as pool:
            return list(pool.map(lambda ask: ask() if callable(ask) else self.get(ask), asks))

    def kind(self, series):
        return 'book' if series.get('format') in READER else 'manga'

    def reader(self, series, chapter):
        route = READER.get(series.get('format'), 'manga')
        return f'{self.base}/library/{series["libraryId"]}/series/{series["id"]}/{route}/{chapter}'

    def cover(self, kind, parameter, source, item):
        """The answer's item with source's cover (a series' or a collection's) if the cache has it, and its fetch for later."""
        id, tag = source['id'], source.get('coverImage') or ''
        url = f'{self.base}/api/Image/{kind}-cover?{parameter}={id}'
        if not tag and not source.get('hasCoverImage'):
            return covered(item, id, '', None)
        if not tag and kind == 'series':  # Kavita 0.9.2 on
            tag = f'{source.get("lastChapterAddedUtc", "")}-{int(bool(source.get("coverImageLocked")))}'
        if not tag:  # Its collections': the one kept shows until Kavita has said whether it changed
            kept = revalidable('kavita', f'{kind}-{id}')
            if kept:
                used.add(kept)
            return covered(item, id, str(kept or ''), lambda: revalidated('kavita', f'{kind}-{id}', url, self.headers))
        name = f'{kind}-{id}-{tag}'

        def get():
            return cached('kavita', name, url, self.headers)
        return covered(item, id, get(), None) if (CACHE / 'kavita' / filed(name)).exists() else covered(item, id, '', get)

    def all_series(self, *statements):
        found, page = [], 1
        body = {'statements': statements, 'combination': 1, 'limitTo': 0, 'sortOptions': {'sortField': 1, 'isAscending': True}}
        while True:
            batch = self.get(f'/api/Series/all-v2?PageNumber={page}&PageSize={PAGE}', body)
            found += batch
            if len(batch) < PAGE:
                return found
            page += 1


def read(base):
    kavita = Kavita(base)
    libraries, deck, series, genres = kavita.together(
        '/api/Library/libraries', lambda: kavita.get(f'/api/Series/on-deck?libraryId=0&PageNumber=1&PageSize={CONTINUE}', {}), kavita.all_series,
        lambda: spared(lambda: kavita.get('/api/Metadata/genres'), None))
    libraries.sort(key=lambda library: library['id'])
    names = {library['id']: library['name'] for library in libraries}

    def continued(item):
        chapter = kavita.get(f'/api/Reader/continue-point?seriesId={item["id"]}')
        name = item.get('name', '')
        return {'seriesId': item['id'], 'libraryId': item['libraryId'], 'kind': kavita.kind(item), 'title': name, 'subtitle': chapter_name(name, chapter),
                'progress': progress(item.get('pagesRead', 0), item.get('pages', 0)),
                'url': kavita.reader(item, chapter['id'])}

    def entry(item):
        return {'seriesId': item['id'], 'libraryId': item['libraryId'], 'kind': kavita.kind(item), 'title': item.get('name', ''),
                'sort': sortable(item.get('sortName') or item.get('name') or ''), 'subtitle': names.get(item['libraryId'], ''),
                'progress': progress(item.get('pagesRead', 0), item.get('pages', 0)),
                'url': f'{kavita.base}/library/{item["libraryId"]}/series/{item["id"]}'}

    with ThreadPoolExecutor(WORKERS) as pool:
        resumed = list(pool.map(continued, deck))
    # Covers are given in the order shown, which is the order those to come are fetched in
    resumed = [kavita.cover('series', 'seriesId', item, row) for item, row in zip(deck, resumed)]
    listed = sorted(((entry(item), item) for item in series), key=lambda pair: (pair[0]['title'].casefold(), pair[0]['seriesId']))
    listed.sort(key=lambda pair: pair[1].get('created') or '', reverse=True)  # Stable: by name within one date
    listed = [kavita.cover('series', 'seriesId', item, row) for row, item in listed]
    told = {} if genres is None else {'genres': sorted(({'id': genre['id'], 'title': genre['title']} for genre in genres), key=lambda genre: sortable(genre['title']))}
    return {'continue': resumed, 'series': listed, 'libraries': [{'id': library['id'], 'name': library['name']} for library in libraries], **told}


def genre_series(base, genre):
    if not (genre.isascii() and genre.isdigit()):
        sys.exit(__doc__)
    return {'seriesIds': [series['id'] for series in Kavita(base).all_series({**BY_GENRE, 'value': genre})]}


def kept_authors(path, base):
    """What authors kept of this Kavita's series, by id, and when (ms): none when the file is broken, or another Kavita's, whose ids are the same."""
    try:
        kept, at = json.loads(path.read_text()), int(path.stat().st_mtime * 1000)
        if kept['base'] != base:
            return {}, 0
        return {id: {'names': [str(name) for name in one['names']], 'changed': one['changed'], 'at': int(one['at'])} for id, one in kept['series'].items()}, at
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}, 0


def authors(base):
    path = CACHE / 'authors.json'
    held, at = kept_authors(path, base.rstrip('/'))

    def tell(series, **kept):
        told = {id: {'names': ', '.join(one['names']), 'sort': sortable(one['names'][0]) if one['names'] else ''} for id, one in series.items()}
        print(json.dumps({'kept': told, **kept} if kept else {'authors': told}), flush=True)

    def due(item):
        one = held.get(str(item['id']))
        return one is None or one['changed'] != item.get('lastChapterAddedUtc') or time.time() - one['at'] > AUTHORS_AGE

    def asked(item):
        meta = kavita.get(f'/api/Series/metadata?seriesId={item["id"]}') or {}
        return {'names': [writer['name'] for writer in meta.get('writers') or [] if writer.get('name')], 'changed': item.get('lastChapterAddedUtc'), 'at': int(time.time())}

    if held:
        tell(held, at=at)
    kavita = Kavita(base)
    series = kavita.all_series()
    held = {id: one for id, one in held.items() if id in {str(item['id']) for item in series}}
    waiting = [item for item in series if due(item)]
    missed = 0
    with ThreadPoolExecutor(AUTHORS_WORKERS) as pool:
        for start in range(0, len(waiting), AUTHORS_AT_ONCE):
            batch = waiting[start:start + AUTHORS_AT_ONCE]
            answers = list(pool.map(lambda item: spared(lambda: asked(item), None), batch))
            came = {str(item['id']): one for item, one in zip(batch, answers) if one}
            missed += len(batch) - len(came)
            held.update(came)
            tell(came)
            store(path, json.dumps({'base': kavita.base, 'series': held}).encode())
            if len(came) < len(batch):  # Those series' trouble, or Kavita went: then this fails too, and ends the run
                kavita.get('/api/Library/libraries')
    if missed:
        raise Failure('incomplete' if held else 'unreachable', "some series' authors didn't come")
    return {}


class Jellyfin:
    def __init__(self, base):
        self.base = base.rstrip('/')
        self.key = secret('jellyfin')
        self.headers = {'Authorization': f'MediaBrowser Client="illogical-impulse", Device="{socket.gethostname()}", '
                                         f'DeviceId="illogical-impulse-library", Version="1", Token="{self.key}"'}
        users = self.get('/Users')
        self.user = next((user for user in users if user.get('Policy', {}).get('IsAdministrator')), users[0] if users else {}).get('Id', '')

    def get(self, path):
        return request(self.base + path, self.headers)

    def send(self, method, path, body=None):
        headers = {**self.headers, 'Content-Type': 'application/json'}
        return request(self.base + path, headers, None if body is None else json.dumps(body).encode(), method=method)


    def poster(self, item):
        """An episode's or season's series poster when it has none of its own, a film's or series' own."""
        own = (item.get('ImageTags') or {}).get('Primary')
        id, tag = (item['Id'], own) if own and item.get('Type') != 'Episode' else (item.get('SeriesId'), item.get('SeriesPrimaryImageTag'))
        if not id or not tag:
            return ''
        return cached('jellyfin', f'{id}-{tag}.jpg', self.picture(id, tag), self.headers)

    def covered(self, item):
        """A film's or series' entry with its poster if the cache has it, and its fetch for later."""
        id, tag = item['Id'], (item.get('ImageTags') or {}).get('Primary')
        there = not tag or (CACHE / 'jellyfin' / filed(f'{id}-{tag}.jpg')).exists()
        return covered(self.entry(item), id, self.poster(item) if there else '', None if there else lambda: self.poster(item))

    def picture(self, id, tag):
        return f'{self.base}/Items/{id}/Images/Primary?fillHeight=450&quality=90&tag={tag}'

    def poster_url(self, item):
        """Where a film's or series' poster is, "" with none."""
        tag = (item.get('ImageTags') or {}).get('Primary')
        return self.picture(item['Id'], tag) if tag else ''

    def entry(self, item):
        kind, season, number = item.get('Type', ''), item.get('ParentIndexNumber'), item.get('IndexNumber')
        episode = f'S{season}E{number}' if kind == 'Episode' and season is not None and number is not None else ''
        if kind == 'Episode':
            title, subtitle = item.get('SeriesName') or item.get('Name', ''), ' · '.join(filter(None, [episode, item.get('Name', '')]))
        elif kind == 'Season':
            title, subtitle = item.get('SeriesName') or item.get('Name', ''), item.get('Name', '')
        else:
            title, subtitle = item.get('Name', ''), str(item.get('ProductionYear') or '')
        user_data = item.get('UserData') or {}
        return {'itemId': item['Id'], 'title': title, 'subtitle': subtitle, 'episode': episode, 'left': left(item),
                'progress': round((user_data.get('PlayedPercentage') or 0) / 100, 4), 'played': bool(user_data.get('Played')), 'kind': kind,
                'url': f'{self.base}/web/#/details?id={item["Id"]}&serverId={item.get("ServerId", "")}'}

    def drawn(self, item):
        """An entry with its poster, fetched first."""
        return {**self.entry(item), 'cover': self.poster(item)}


def week():
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    monday = today - timedelta(days=today.weekday())
    return monday, monday + timedelta(days=7)


def named_ids(item):
    """What the catalogues call a series of Sonarr's or a film of Radarr's: [(catalogue, id)]."""
    return [(catalogue, str(item[f'{catalogue}Id'])) for catalogue in ('tvdb', 'tmdb', 'imdb') if item.get(f'{catalogue}Id')]


def found_in(jellyfin, calendar):
    """The calendar, each of its items with its "itemId" in Jellyfin, "" where it has none or can't say."""
    kinds = {'sonarr': 'Series', 'radarr': 'Movie'}
    wanted = ','.join(sorted({kinds[item['source']] for item in calendar['items']}))
    listed = spared(lambda: jellyfin.get(f'/Items?userId={jellyfin.user}&IncludeItemTypes={wanted}&Recursive=true&Fields=ProviderIds'
                                         '&EnableImages=false&EnableUserData=false')['Items'], []) if wanted else []
    ids = {(item['Type'], catalogue.lower(), str(id)): item['Id'] for item in listed for catalogue, id in (item.get('ProviderIds') or {}).items()}
    for item in calendar['items']:
        item['itemId'] = next((ids[key] for name in item.pop('ids') if (key := (kinds[item['source']], *name)) in ids), '')
    return calendar


def calendar(sonarr, radarr):
    monday, next_monday = week()
    span = f'start={monday:%Y-%m-%d}&end={next_monday:%Y-%m-%d}'
    items, problems = [], []
    for source, base in (('sonarr', sonarr), ('radarr', radarr)):
        try:
            if not base:
                raise Failure('not_configured', f'no {source} URL')
            found = request(f'{base.rstrip("/")}/api/v3/calendar?{span}' + ('&includeSeries=true' if source == 'sonarr' else ''),
                            {'X-Api-Key': secret(source)})
        except Failure as failure:
            problems.append(failure)
            continue
        for item in found:
            if source == 'sonarr':
                episode = f'S{item.get("seasonNumber", 0):02}E{item.get("episodeNumber", 0):02}'
                items.append({'title': (item.get('series') or {}).get('title', ''), 'source': source, 'date': item.get('airDateUtc', ''), 'ids': named_ids(item.get('series') or {}),
                              'subtitle': ' · '.join(filter(None, [episode, item.get('title', '')]))})
                continue
            # A film's release this week: in cinemas, digital or on disc, whichever falls in it.
            for field, label in (('inCinemas', 'In cinemas'), ('digitalRelease', 'Digital'), ('physicalRelease', 'On disc')):
                date = item.get(field) or ''
                if f'{monday:%Y-%m-%d}' <= date[:10] < f'{next_monday:%Y-%m-%d}':
                    items.append({'title': item.get('title', ''), 'subtitle': label, 'date': date, 'source': source, 'ids': named_ids(item)})
                    break
    items.sort(key=lambda item: item['date'])
    if problems and len(problems) == 2 and not items:
        worst = next((problem for problem in problems if problem.state != 'not_configured'), problems[0])
        return {'state': worst.state, 'error': worst.error, 'items': []}
    return {'state': 'ok', 'error': '; '.join(problem.error for problem in problems), 'items': items}


def requests(base):
    if not base:
        return {'state': 'not_configured', 'error': 'no Seerr URL', 'items': []}
    try:
        headers = {'X-Api-Key': secret('seerr')}
        found = request(f'{base.rstrip("/")}/api/v1/request?take={REQUESTS}&skip=0&sort=added', headers).get('results', [])

        def entry(item):
            media = item.get('media') or {}
            kind = media.get('mediaType') or item.get('type') or 'movie'
            try:
                details = request(f'{base.rstrip("/")}/api/v1/{kind}/{media.get("tmdbId")}', headers)
            except Failure:
                details = {}
            date = details.get('releaseDate') or details.get('firstAirDate') or ''
            asked = REQUEST_STATUS.get(item.get('status'), 'requested')
            # One that waits for a yes does so whatever its series has already: another season's episodes, say
            status = asked if asked == 'pending' else SEERR_STATUS.get(media.get('status')) or asked
            return {'id': item.get('id'), 'title': details.get('title') or details.get('name') or '', 'subtitle': STATUS_TEXT[status], 'status': status,
                    'year': date[:4], 'kind': kind}

        with ThreadPoolExecutor(WORKERS) as pool:
            return {'state': 'ok', 'error': '', 'items': list(pool.map(entry, found))}
    except Failure as failure:
        return {'state': failure.state, 'error': failure.error, 'items': []}


def watch(base, sonarr, radarr, seerr):
    jellyfin = Jellyfin(base)
    user = jellyfin.user
    with ThreadPoolExecutor(4) as pool:
        sides = pool.submit(lambda: found_in(jellyfin, calendar(sonarr, radarr))), pool.submit(requests, seerr)
        resume = jellyfin.get(f'/UserItems/Resume?userId={user}&MediaTypes=Video&Limit={ROW}')['Items']
        next_up = jellyfin.get(f'/Shows/NextUp?userId={user}&Limit={ROW}&EnableResumable=false')['Items']
        rows = [list(pool.map(jellyfin.drawn, items)) for items in (resume, next_up)]
        return {'resume': rows[0], 'nextUp': rows[1], 'calendar': sides[0].result(), 'requests': sides[1].result()}


def video_list(base, order, kind, genre, next, count):
    if order not in ('newest', *VIDEO_ORDERS) or kind not in VIDEO_KINDS or not re.fullmatch(r'(\d+(-\d+)?)?', next) or not count.isdigit():
        sys.exit(__doc__)
    jellyfin, count = Jellyfin(base), int(count)
    kinds = VIDEO_KINDS[kind]
    lists = [((one,), [NEWEST[one], 'SortName']) for one in kinds] if order == 'newest' else [(kinds, VIDEO_ORDERS[order])]
    starts = [int(start) for start in next.split('-')] if next else [0] * len(lists)
    if len(starts) != len(lists):
        sys.exit(__doc__)

    def page(listed, start):
        types, fields = listed
        sort = ','.join(field.removeprefix('-') for field in fields)
        ways = ','.join('Descending' if field.startswith('-') else 'Ascending' for field in fields)
        found = jellyfin.get(f'/Items?userId={jellyfin.user}&IncludeItemTypes={",".join(types)}&Recursive=true&SortBy={sort}&SortOrder={ways}'
                             f'&StartIndex={start}&Limit={count}&Fields=ProductionYear,DateCreated,DateLastMediaAdded' + (f'&Genres={urllib.parse.quote(genre)}' if genre else ''))
        return found['Items'], found.get('TotalRecordCount', start + len(found['Items']))

    def named():
        found = jellyfin.get(f'/Genres?userId={jellyfin.user}&IncludeItemTypes={",".join(kinds)}&Recursive=true&SortBy=SortName')
        return {'genres': [one['Name'] for one in found['Items']]}

    with ThreadPoolExecutor(3) as pool:
        genres = pool.submit(lambda: {} if next else spared(named, {}))
        pages = list(pool.map(page, lists, starts))
    # Merged from each list's head, so what's taken is always the start of each list's page, and each next start exact
    came = list(islice(heapq.merge(*[[(item, at) for item in items] for at, (items, _) in enumerate(pages)], reverse=True,
                                   key=lambda one: one[0].get('DateLastMediaAdded') or one[0].get('DateCreated') or ''), count)) if len(pages) > 1 \
        else [(item, 0) for item in pages[0][0]]
    after = [start + sum(at == n for _, at in came) for n, start in enumerate(starts)]
    more = came and any(start < total for start, (_, total) in zip(after, pages))
    return {'order': order, 'items': [jellyfin.covered(item) for item, _ in came], 'next': '-'.join(map(str, after)) if more else '',
            'total': sum(total for _, total in pages), **genres.result()}


def tracklist(audio):
    """A set's tracks in the order they went on air, from its .decks.json, else its .cue."""
    decks = audio.with_suffix('.decks.json')
    if decks.exists():
        try:
            found = json.loads(decks.read_text())
            tracks = [{'time': round((track.get('on_air') or [[0]])[0][0], 1), 'artist': track.get('artist', ''),
                       'title': track.get('title', ''), 'bpm': track.get('bpm'), 'key': track.get('key') or '',
                       'file': track.get('file', '')} for track in found.get('tracks', [])]
            return sorted(tracks, key=lambda track: track['time']), found.get('length')
        except (ValueError, TypeError, IndexError, AttributeError):
            pass
    cue = audio.with_suffix('.cue')
    if not cue.exists():
        return [], None
    tracks, current, seen = [], None, set()
    for line in cue.read_text(errors='replace').splitlines():
        line = line.strip()
        if line.startswith('TRACK '):
            current = {'time': 0, 'artist': '', 'title': '', 'bpm': None, 'key': '', 'file': ''}
        elif current is None:
            continue
        elif line.startswith(('TITLE ', 'PERFORMER ', 'FILE ')):
            field, _, value = line.partition(' ')
            value = value.rsplit(' WAVE', 1)[0] if field == 'FILE' else value
            current[{'TITLE': 'title', 'PERFORMER': 'artist', 'FILE': 'file'}[field]] = value.strip().strip('"')
        elif line.startswith('INDEX 01 '):
            minutes, secs, frames = (int(part) for part in line.split()[2].split(':'))
            current['time'] = minutes * 60 + secs + frames / 75
            # rekordbox writes a track again each time it comes back in a mix: the first time is its place.
            if (current['artist'], current['title']) not in seen:
                seen.add((current['artist'], current['title']))
                tracks.append(current)
    return tracks, None


def sets(folder):
    root = Path(os.path.expanduser(folder)) if folder else None
    if not root or not root.is_dir():
        raise Failure('not_configured', f'no sets folder at {folder}' if folder else 'no sets folder')
    found = []
    for audio in sorted((entry for entry in root.iterdir() if entry.suffix.lower() in AUDIO),
                        key=lambda entry: (recorded(entry), entry.stat().st_mtime), reverse=True):
        tracks, length = tracklist(audio)
        found.append({'name': audio.stem, 'path': str(audio), 'recorded': recorded(audio),
                      'seconds': round(length) if length else seconds(audio), 'tracks': tracks})
    return {'sets': found}


class Navidrome:
    """Navidrome's Subsonic API, with a salted token per request (the password stays here)."""

    def __init__(self, base):
        self.base = base.rstrip('/')
        user, _, self.password = secret('navidrome').partition(':')
        if not self.password:
            raise Failure('not_configured', 'the navidrome login in the keyring is not user:password')
        self.user = user

    def call(self, method, **params):
        salt = secrets.token_hex(6)
        token = hashlib.md5((self.password + salt).encode()).hexdigest()
        query = urllib.parse.urlencode({'u': self.user, 't': token, 's': salt, 'v': '1.16.1', 'c': 'illogical-impulse', 'f': 'json',
                                        **params}, doseq=True)
        answer = request(f'{self.base}/rest/{method}?{query}').get('subsonic-response', {})
        if answer.get('status') != 'ok':
            error = answer.get('error') or {}
            raise Failure('rejected' if error.get('code') in (40, 41, 50) else 'unreachable',
                          f'Navidrome: {error.get("message") or "no answer"}')
        return answer


def save_playlist(base, name):
    tracks = json.loads(sys.stdin.read() or '[]')
    navidrome = Navidrome(base)

    def song(track):
        found = navidrome.call('search3', query=track['title'], songCount=50, albumCount=0, artistCount=0)
        return next((item['id'] for item in found.get('searchResult3', {}).get('song', [])
                     if item.get('title', '').casefold() == track['title'].casefold()
                     and item.get('artist', '').casefold() == track['artist'].casefold()), None)

    with ThreadPoolExecutor(WORKERS) as pool:
        ids = list(pool.map(song, tracks))
    songs = [id for id in ids if id]
    missing = [track for track, id in zip(tracks, ids) if not id]
    if not songs:
        raise Failure('unreachable', 'Navidrome has none of these tracks')
    playlists = navidrome.call('getPlaylists').get('playlists', {}).get('playlist', [])
    mine = next((playlist for playlist in playlists if playlist.get('name') == name and playlist.get('owner') == navidrome.user
                 and not playlist.get('readonly')), None)
    if mine:
        held = {entry['id'] for entry in navidrome.call('getPlaylist', id=mine['id']).get('playlist', {}).get('entry', [])}
        songs = [id for id in songs if id not in held]
        if songs:
            navidrome.call('updatePlaylist', playlistId=mine['id'], songIdToAdd=songs)
        playlist = {'id': mine['id'], 'name': name}
    else:
        created = navidrome.call('createPlaylist', name=name, songId=songs).get('playlist', {})
        playlist = {'id': created.get('id', ''), 'name': name}
    return {'playlist': playlist, 'added': len(songs), 'missing': missing}

def spoken(name):
    """A name as somebody types it: no accents, capitals or marks."""
    bare = ''.join(c for c in unicodedata.normalize('NFKD', name) if not unicodedata.combining(c)).casefold()
    return ' '.join(re.findall(r'[^\W_]+', bare))


def sortable(name):
    """What a name sorts by: as somebody says it, its numbers by their size."""
    return re.sub(r'\d+', lambda number: number[0].zfill(6), spoken(name))


def found_series(kavita, words):
    """Kavita's series whose names have the words."""
    found = kavita.get(f'/api/Search/search?queryString={urllib.parse.quote(words)}&includeChapterAndFiles=false')
    return [{'title': item.get('name', ''), 'subtitle': item.get('libraryName', ''), 'seriesId': item['seriesId'],
             'libraryId': item['libraryId'], 'kind': kavita.kind(item),
             'url': f'{kavita.base}/library/{item["libraryId"]}/series/{item["seriesId"]}'}
            for item in found.get('series', [])[:SEARCHED]]


def series_by(kavita, words):
    """Kavita's series whose writer's name has the words: a request for every writer, then one for each that does. Kavita's
    own search of people tells an accent from none, so the names are compared here."""
    typed = spoken(words)
    if len(typed) < AUTHOR_LEAST:
        return []
    writers = [(spoken(writer.get('name') or ''), writer) for writer in kavita.get(f'/api/Metadata/people-by-role?role={WRITER_ROLE}')]
    writers = [(f' {typed}' not in f' {name}', name, writer) for name, writer in writers if typed in name]
    writers = [writer for _, _, writer in sorted(writers, key=lambda one: one[:2])[:AUTHORS]]  # Those with a name that starts so first

    def written(writer):
        body = {'statements': [{**BY_WRITER, 'value': str(writer['id'])}], 'combination': 1, 'limitTo': 0, 'sortOptions': {'sortField': 1, 'isAscending': True}}
        return kavita.get(f'/api/Series/all-v2?PageNumber=1&PageSize={PAGE}', body)
    with ThreadPoolExecutor(WORKERS) as pool:
        lists = list(pool.map(written, writers))
    found = {}
    for writer, listed in zip(writers, lists):
        for item in listed:
            entry = found.setdefault(item['id'], {'title': item.get('name', ''), 'seriesId': item['id'], 'libraryId': item['libraryId'], 'kind': kavita.kind(item),
                                                  'url': f'{kavita.base}/library/{item["libraryId"]}/series/{item["id"]}', 'authors': [], 'byAuthor': True,
                                                  'library': item.get('libraryName') or ''})
            entry['authors'].append(writer['name'])
    for entry in found.values():
        entry['subtitle'] = ' · '.join(part for part in (', '.join(entry['authors']), entry.pop('library')) if part)
    return list(found.values())


def writers_of(kavita, item):
    if item['kind'] != 'book':  # A manga is told by its name alone
        return []
    return [writer.get('name') or '' for writer in (kavita.get(f'/api/Series/metadata?seriesId={item["seriesId"]}') or {}).get('writers') or []]


def titles_and_authors(kavita, words):
    titled, written = kavita.together(lambda: found_series(kavita, words), lambda: spared(lambda: series_by(kavita, words), []))
    with ThreadPoolExecutor(WORKERS) as pool:
        for item, authors in zip(titled, pool.map(lambda item: spared(lambda: writers_of(kavita, item), []), titled)):
            item['authors'] = authors
    named = {item['seriesId'] for item in titled}
    return titled + [item for item in written if item['seriesId'] not in named]


def search(kavita_url, jellyfin_url, words, full=None):
    def kavita():
        return (titles_and_authors if full else found_series)(Kavita(kavita_url), words)

    totals = {'videos': 0}

    def jellyfin():
        items, totals['videos'] = found_videos(Jellyfin(jellyfin_url), words, 0, SEARCHED, bool(full))
        return items

    sources = [source for url, source in ((kavita_url, kavita), (jellyfin_url, jellyfin)) if url]
    if not sources:
        return {'words': words, 'items': [], 'state': 'not_configured', 'error': 'no Kavita or Jellyfin URL'}
    items, failures = [], []
    with ThreadPoolExecutor(2) as pool:
        for answer in [pool.submit(source) for source in sources]:
            try:
                items += answer.result()
            except Failure as failure:
                failures.append(failure)
    error = '; '.join(failure.error for failure in failures)
    if failures and len(failures) == len(sources):
        return {'words': words, 'items': [], 'state': failures[0].state, 'error': error}
    return {'words': words, 'items': items, 'videoTotal': totals['videos'], 'error': error}


def found_videos(jellyfin, words, start, limit, covers):
    """Jellyfin's films and series whose names have the words, from the start'th, and how many it has in all."""
    found = jellyfin.get(f'/Items?userId={jellyfin.user}&searchTerm={urllib.parse.quote(words)}&IncludeItemTypes=Movie,Series'
                         f'&Recursive=true&StartIndex={start}&Limit={limit}&Fields=ProductionYear,ProviderIds')
    items = [{'title': item.get('Name', ''), 'subtitle': str(item.get('ProductionYear') or ''), 'itemId': item['Id'],
              'kind': 'film' if item.get('Type') == 'Movie' else 'series', 'played': bool((item.get('UserData') or {}).get('Played')),
              'tmdbId': str((item.get('ProviderIds') or {}).get('Tmdb') or ''),
              **({'cover': jellyfin.poster_url(item)} if covers else {}),
              'url': f'{jellyfin.base}/web/#/details?id={item["Id"]}&serverId={item.get("ServerId", "")}'} for item in found['Items']]
    return items, found.get('TotalRecordCount', start + len(items))


def videos(base, words, start):
    items, total = found_videos(Jellyfin(base), words, int(start), VIDEO_PAGE, True)
    return {'words': words, 'items': items, 'total': total}


def shelves(base):
    kavita = Kavita(base)
    owned = sorted(kavita.get('/api/Collection?ownedOnly=true'), key=lambda collection: collection.get('title', '').casefold())
    body = {'statements': [], 'combination': 1, 'limitTo': 0, 'sortOptions': {'sortField': 1, 'isAscending': True}}

    def collection(item):
        listed = kavita.get(f'/api/Series/series-by-collection?collectionId={item["id"]}&PageNumber=1&PageSize={PAGE}')
        return {'id': item['id'], 'title': item.get('title', ''), 'seriesIds': [series['id'] for series in listed]}

    with ThreadPoolExecutor(WORKERS) as pool:
        found = list(pool.map(collection, owned))
    found = [kavita.cover('collection', 'collectionTagId', item, row) for item, row in zip(owned, found)]
    later = kavita.get(f'/api/want-to-read/v2?PageNumber=1&PageSize={PAGE}', body)
    return {'collections': found, 'later': [series['id'] for series in later]}


def counted(number):
    return '1 item' if number == 1 else f'{number} items'


class Immich:
    def __init__(self, base):
        if not base:
            raise Failure('not_configured', 'no Immich URL')
        self.base = base.rstrip('/')
        self.headers = {'x-api-key': secret('immich')}
        self.refused = False  # Immich refused a thumbnail (401 or 403): the key lacks asset.view
        self.covered = False  # A thumbnail was had, cached or fetched

    def get(self, path, body=None):
        headers = self.headers if body is None else {**self.headers, 'Content-Type': 'application/json'}
        return request(f'{self.base}/api{path}', headers, None if body is None else json.dumps(body).encode())

    def thumbnail(self, id, version):
        """The asset's small thumbnail, named by its id and version (what changes when the picture does)."""
        cover = cached('immich', f'{id}-{version or ""}', f'{self.base}/api/assets/{id}/thumbnail?size=thumbnail',
                       self.headers, self.fetch)
        self.covered = self.covered or bool(cover)
        return cover

    def fetch(self, url, headers):
        try:
            return homeserver.fetch(url, headers)[0]
        except Failure as failure:
            self.refused = self.refused or failure.state == 'rejected'
            return None

    def seen(self, asset):
        """A photo as the viewer steps through it, its picture asked for as it shows (photo-preview)."""
        return {'id': asset['id'], 'video': asset.get('type') == 'VIDEO', 'favorite': bool(asset.get('isFavorite')),
                'taken': asset.get('fileCreatedAt', ''), 'url': f'{self.base}/photos/{asset["id"]}'}


def photos(base):
    immich = Immich(base)
    today = datetime.now().date()  # This PC's day, as Immich's own On this day counts it
    memories = immich.get(f'/memories?for={today:%Y-%m-%d}&type=on_this_day')
    search = {'size': RECENT, 'orderBy': {'field': 'fileCreatedAt', 'direction': 'desc'},
              'filter': {'visibility': {'eq': 'timeline'}, 'trashedAt': {'eq': None}}}
    found = immich.get('/search/metadata', search)['assets']['items']
    # As Immich's own "Most recent photo" order (its newest photo's day); one with no photos has none, and goes last
    albums = sorted(immich.get('/albums'), key=lambda album: album.get('endDate') or '', reverse=True)

    def shown(asset):  # On the timeline: not archived, hidden, locked or in the trash
        return asset.get('visibility', 'timeline') == 'timeline' and not asset.get('isTrashed')

    def memory(item):
        assets = [asset for asset in item.get('assets', []) if shown(asset)]
        if not assets:
            return None
        year = (item.get('data') or {}).get('year') or int(item['memoryAt'][:4])
        ago = today.year - year
        return {'id': item['id'], 'year': year, 'title': '1 year ago' if ago == 1 else f'{ago} years ago' if ago > 1 else str(year),
                'subtitle': counted(len(assets)), 'count': len(assets), 'cover': immich.thumbnail(assets[0]['id'], assets[0].get('thumbhash')),
                'url': f'{immich.base}/memories/{item["id"]}', 'assets': [immich.seen(asset) for asset in assets]}

    def photo(asset):
        return {**immich.seen(asset), 'cover': immich.thumbnail(asset['id'], asset.get('thumbhash'))}

    def album(item):
        # The album names only its cover's id; its newest asset change (lastModifiedAssetTimestamp, the latest
        # updatedAt of its assets) moves when the cover is edited, so it stands in for the cover's thumbhash
        cover = item.get('albumThumbnailAssetId')
        cover = immich.thumbnail(cover, item.get('lastModifiedAssetTimestamp')) if cover else ''
        return {'id': item['id'], 'title': item.get('albumName', ''), 'subtitle': counted(item.get('assetCount', 0)), 'count': item.get('assetCount', 0),
                'order': item.get('order') or 'desc', 'cover': cover, 'url': f'{immich.base}/albums/{item["id"]}'}

    with ThreadPoolExecutor(WORKERS) as pool:
        remembered = [item for item in pool.map(memory, memories) if item]
        recent = list(pool.map(photo, [asset for asset in found if shown(asset)]))
        listed = list(pool.map(album, albums))
    if immich.refused and not immich.covered:
        raise Failure('rejected', 'Immich refused the thumbnails: its key needs asset.view')
    return {'memories': sorted(remembered, key=lambda item: -item['year']), 'recent': recent, 'albums': listed}


ASSET_ID = re.compile(r'^[A-Za-z0-9_-]{1,64}$')  # Immich's asset ids are UUIDs; nothing else goes into a path


def asset_id(id):
    if not ASSET_ID.fullmatch(id):
        sys.exit(__doc__)
    return id


def album(base, id, order, cursor):
    if order not in ('asc', 'desc'):
        sys.exit(__doc__)
    immich = Immich(base)
    search = {'size': ALBUM_PAGE, 'orderBy': {'field': 'fileCreatedAt', 'direction': order},
              'filter': {'albumIds': {'any': [asset_id(id)]}, 'visibility': {'in': ['timeline', 'archive']}, 'trashedAt': {'eq': None}}}
    found = immich.get('/search/metadata', {**search, 'cursor': cursor} if cursor else search)['assets']

    def photo(asset):
        def cover():
            return immich.thumbnail(asset['id'], asset.get('thumbhash'))
        held = (CACHE / 'immich' / filed(f'{asset["id"]}-{asset.get("thumbhash") or ""}')).exists()
        return covered(immich.seen(asset), asset['id'], cover() if held else '', None if held else cover)

    return {'photos': [photo(asset) for asset in found['items']], 'next': found.get('nextCursor') or ''}


def photo_preview(base, id):
    immich = Immich(base)
    path = cached('immich', f'{asset_id(id)}-preview', f'{immich.base}/api/assets/{id}/thumbnail?size=preview', immich.headers, immich.fetch)
    if not path:
        raise Failure('rejected' if immich.refused else 'unreachable', 'Immich gave no preview of that photo')
    return {'path': path}


def photo_play(base, id):
    immich = Immich(base)
    url = f'{immich.base}/api/assets/{asset_id(id)}/video/playback'
    if not shutil.which('mpv'):
        raise Failure('not_installed', 'mpv is not installed')
    said = os.memfd_create('mpv')
    # As the films' player: Vulkan, mpv's own choice, takes some 4 s more to open its first window on an NVIDIA card
    player = subprocess.Popen(['mpv', '--no-config', '--include=/dev/stdin', '--input-terminal=no', '--ytdl=no', '--gpu-api=opengl',
                               '--hwdec=auto-safe', '--keep-open=yes', '--title=Immich', '--msg-level=all=error,term-msg=info',
                               '--term-status-msg=', '--term-playing-msg=PLAYING', url],
                              stdin=subprocess.PIPE, stdout=said, stderr=said, start_new_session=True)
    header = f'x-api-key: {immich.headers["x-api-key"]}'.encode()
    try:
        with player.stdin as options:
            options.write(b'http-header-fields-append=%%%d%%%s\n' % (len(header), header))  # Its length first, so nothing in it is quoted
    except BrokenPipeError:  # It left before it read it
        pass
    until = time.monotonic() + PLAY_WAIT
    while b'PLAYING' not in os.pread(said, 65536, 0):
        if player.poll() is not None or time.monotonic() > until:
            player.kill()
            player.wait()
            raise Failure('failed', "mpv couldn't play it")
        time.sleep(0.05)
    return {}


def photo_save(base, id, folder):
    immich = Immich(base)
    name = Path(immich.get(f'/assets/{asset_id(id)}').get('originalFileName') or '').name
    if name in ('', '.', '..'):
        name = f'{id}.jpg'
    data = homeserver.fetch(f'{immich.base}/api/assets/{id}/original', immich.headers)[0]
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path, number = folder / name, 1
    while path.exists():
        path, number = folder / f'{Path(name).stem} ({number}){Path(name).suffix}', number + 1
    partial = path.with_name(path.name + '.part')
    partial.write_bytes(data)
    partial.replace(path)
    return {'path': str(path)}


def favourite(base, id, on):
    if on not in ('on', 'off'):
        sys.exit(__doc__)
    immich = Immich(base)
    request(f'{immich.base}/api/assets', {**immich.headers, 'Content-Type': 'application/json'},
            json.dumps({'ids': [asset_id(id)], 'isFavorite': on == 'on'}).encode(), method='PUT')
    return {}


class Paperless:
    def __init__(self, base, run=subprocess.run):
        if not base:
            raise Failure('not_configured', 'no Paperless URL')
        self.base = base.rstrip('/')
        self.headers = {'Authorization': f'Token {secret("paperless", run)}', 'Accept': PAPERLESS_VERSION}

    def get(self, path, **query):
        url = f'{self.base}/api{path}?{urllib.parse.urlencode(query)}'
        try:
            return request(url, self.headers)
        except Failure as failure:
            if failure.code != 406 or self.headers['Accept'] != PAPERLESS_VERSION:
                raise
        self.headers = {**self.headers, 'Accept': 'application/json'}
        return request(url, self.headers)

    def thumbnail(self, document):
        """The document's thumbnail (its first page), named by its id and when it last changed."""
        return cached('paperless', f'{document["id"]}-{document.get("modified") or ""}',
                      f'{self.base}/api/documents/{document["id"]}/thumb/', self.headers, self.fetch)

    @staticmethod
    def fetch(url, headers):
        try:
            data, kind = homeserver.fetch(url, headers)
        except Failure:
            return None
        return data if kind.startswith('image/') else None  # Not a sign-in page in front of it, kept as a cover


def documents(base):
    paperless = Paperless(base)
    # Every inbox tag, as Paperless gives a new document each its owner can see, and its inbox is those with any of them
    inbox = sorted(tag['id'] for tag in paperless.get('/tags/', page_size=EVERY_TAG)['results'] if tag.get('is_inbox_tag'))
    listed = {'ordering': '-added', 'page_size': DOCUMENTS, 'fields': DOCUMENT_FIELDS}
    waiting = paperless.get('/documents/', is_in_inbox='true', **listed) if inbox else {'results': [], 'count': 0}
    latest = paperless.get('/documents/', **listed)
    found = {document['id']: document for document in waiting['results'] + latest['results']}

    def names(path, field):  # The names of the ones these documents name, by id; one this token may not see has none
        ids = sorted({document[field] for document in found.values() if document.get(field) is not None})
        if not ids:
            return {}
        return {item['id']: item['name'] for item in paperless.get(path, id__in=','.join(map(str, ids)), page_size=len(ids))['results']}

    correspondents, types = names('/correspondents/', 'correspondent'), names('/document_types/', 'document_type')
    with ThreadPoolExecutor(WORKERS) as pool:  # Each thumbnail once, though a document can be in both lists
        covers = dict(zip(found, pool.map(paperless.thumbnail, found.values())))

    def document(item):
        return {'id': item['id'], 'title': item.get('title') or '', 'correspondent': correspondents.get(item.get('correspondent'), ''),
                'type': types.get(item.get('document_type'), ''), 'created': (item.get('created') or '')[:10],
                'added': item.get('added') or '', 'cover': covers[item['id']], 'url': f'{paperless.base}/documents/{item["id"]}/details'}

    return {'inboxTags': inbox, 'waiting': [document(item) for item in waiting['results']], 'waitingCount': waiting['count'],
            'latest': [document(item) for item in latest['results']], 'count': latest['count']}


DOCUMENT_PAGE = 25  # Documents in each page of All documents
TEXT_CHARACTERS = 300_000  # Of a document's text, for its page: some hundred pages of it


def named(paperless, path):
    """Everything at path this token may see ({"id", "name", "count"}), by id."""
    return {item['id']: {'id': item['id'], 'name': item.get('name') or '', 'count': item.get('document_count') or 0}
            for item in paperless.get(path, page_size=EVERY_TAG)['results']}


def document_list(base, page, kind, correspondent):
    if not page.isdigit() or int(page) < 1 or not all(part.isdigit() for part in (kind, correspondent) if part):
        sys.exit(__doc__)
    paperless = Paperless(base)
    filters = {key: value for key, value in (('document_type__id', kind), ('correspondent__id', correspondent)) if value}
    found = paperless.get('/documents/', ordering='-added', page=page, page_size=DOCUMENT_PAGE, fields=DOCUMENT_FIELDS, **filters)
    types, correspondents = named(paperless, '/document_types/'), named(paperless, '/correspondents/')
    with ThreadPoolExecutor(WORKERS) as pool:
        covers = list(pool.map(paperless.thumbnail, found['results']))

    def entry(item, cover):
        return {'id': item['id'], 'title': item.get('title') or '', 'correspondent': correspondents.get(item.get('correspondent'), {}).get('name', ''),
                'type': types.get(item.get('document_type'), {}).get('name', ''), 'created': (item.get('created') or '')[:10],
                'added': item.get('added') or '', 'cover': cover, 'url': f'{paperless.base}/documents/{item["id"]}/details'}

    return {'documents': [entry(item, cover) for item, cover in zip(found['results'], covers)], 'count': found['count'],
            'more': bool(found.get('next')),
            'types': sorted((value for value in types.values() if value['count']), key=lambda value: (-value['count'], value['name'].casefold())),
            'correspondents': sorted((value for value in correspondents.values() if value['count']), key=lambda value: value['name'].casefold())}


def document_id(id):
    if not id.isdigit():
        sys.exit(__doc__)
    return id


def document_page(base, id):
    id = document_id(id)
    paperless = Paperless(base)
    return {'document': whole_document(paperless, paperless.get(f'/documents/{id}/'))}


def whole_document(paperless, item):
    """A document's page, from all of it as Paperless gives it."""
    def names(path, ids):
        ids = [id for id in ids if id is not None]
        return {found['id']: found for found in paperless.get(path, id__in=','.join(map(str, ids)), page_size=len(ids))['results']} if ids else {}

    with ThreadPoolExecutor(WORKERS) as pool:
        tags, correspondent, kind = pool.map(names, ('/tags/', '/correspondents/', '/document_types/'),
                                             (item.get('tags') or [], [item.get('correspondent')], [item.get('document_type')]))
    text = (item.get('content') or '').strip()
    shown = [tag for tag in item.get('tags') or [] if tag in tags]  # Not one this token may not see
    return {
        'id': item['id'], 'title': item.get('title') or '', 'correspondent': correspondent.get(item.get('correspondent'), {}).get('name', ''),
        'type': kind.get(item.get('document_type'), {}).get('name', ''), 'created': (item.get('created') or '')[:10],
        'added': item.get('added') or '', 'pages': item.get('page_count') or 0, 'cover': paperless.thumbnail(item),
        'text': text[:TEXT_CHARACTERS], 'textCut': len(text) > TEXT_CHARACTERS, 'tags': [tags[tag]['name'] for tag in shown], 'tagIds': shown,
        'typeId': item.get('document_type'), 'correspondentId': item.get('correspondent'), 'canChange': item.get('user_can_change') is not False,
        'inbox': any(tag.get('is_inbox_tag') for tag in tags.values()), 'fileName': item.get('original_file_name') or '',
        'url': f'{paperless.base}/documents/{item["id"]}/details'}


def document_file(paperless, id, original):
    """The document's PDF (Paperless's archived copy, or the original where it made none), or with original its own
    file as it came, and its name."""
    item = paperless.get(f'/documents/{id}/', fields='id,original_file_name,archived_file_name')
    name = Path((not original and item.get('archived_file_name')) or item.get('original_file_name') or '').name
    if name in ('', '.', '..'):
        name = f'{id}.pdf'
    query = '?original=true' if original else ''
    return homeserver.fetch(f'{paperless.base}/api/documents/{id}/download/{query}', paperless.headers)[0], name


PDF_READERS = ('papers', 'okular', 'evince', 'zathura', 'qpdfview')


def viewer(path):
    """The command that opens a document: xdg-open, but for a PDF whose default is a browser (what a desktop with none
    picked falls to), the first PDF reader installed."""
    if path.suffix.lower() == '.pdf':
        import subprocess
        try:
            entry = subprocess.run(['xdg-mime', 'query', 'default', 'application/pdf'], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            entry = ''
        folders = [os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share',
                   *(os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':')]
        file = next((file for folder in folders if entry and (file := Path(folder) / 'applications' / entry).is_file()), None)
        if not entry or file and re.search(r'^Categories=(.*;)?WebBrowser(;|$)', file.read_text(errors='replace'), re.M):
            reader = next(filter(shutil.which, PDF_READERS), None)
            if reader:
                return [reader, str(path)]
    return ['xdg-open', str(path)]


def document_open(base, id):
    data, name = document_file(Paperless(base), document_id(id), False)
    path = CACHE / 'paperless-files' / filed(f'{id}-{name}')
    private(path.parent)
    store(path, data)
    used.add(path)
    import subprocess  # Only here: the one command that starts a program
    subprocess.Popen(viewer(path), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return {'path': str(path)}


def document_save(base, id, folder):
    data, name = document_file(Paperless(base), document_id(id), True)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path, number = folder / name, 1
    while path.exists():
        path, number = folder / f'{Path(name).stem} ({number}){Path(name).suffix}', number + 1
    store(path, data)
    return {'path': str(path)}


FOUND = 25  # Documents in a search's answer: Paperless's own page
UPLOAD_TIMEOUT = 120  # Seconds a file may take to reach Paperless
TASK_POLL = 0.5  # Seconds between asks of how a sent file's reading goes
TASK_WAIT = 600  # Seconds Paperless may take to read a file (the OCR of a long scan) before it's given up on


def shown_documents(paperless, items):
    """Paperless's documents as documents' answer has them, with their names and thumbnails."""
    def names(path, field):  # The names of the ones these documents name, by id; one this token may not see has none
        ids = sorted({item[field] for item in items if item.get(field) is not None})
        if not ids:
            return {}
        return {named['id']: named['name'] for named in paperless.get(path, id__in=','.join(map(str, ids)), page_size=len(ids))['results']}

    correspondents, types = names('/correspondents/', 'correspondent'), names('/document_types/', 'document_type')
    with ThreadPoolExecutor(WORKERS) as pool:
        covers = list(pool.map(paperless.thumbnail, items))
    return [{'id': item['id'], 'title': item.get('title') or '', 'correspondent': correspondents.get(item.get('correspondent'), ''),
             'type': types.get(item.get('document_type'), ''), 'created': (item.get('created') or '')[:10],
             'added': item.get('added') or '', 'cover': cover, 'url': f'{paperless.base}/documents/{item["id"]}/details'}
            for item, cover in zip(items, covers)]


def document_search(base, query):
    paperless = Paperless(base)
    # Its text cut short (truncate_content): the highlights are what's shown of it
    found = paperless.get('/documents/', query=query, page_size=FOUND, truncate_content='true')
    documents = shown_documents(paperless, found['results'])
    for document, item in zip(documents, found['results']):
        # Paperless marks the matched words with <span class="match">, inside them: dropped, not made spaces
        highlights = re.sub(r'<[^>]*>', '', (item.get('__search_hit__') or {}).get('highlights') or '')
        document['highlights'] = re.sub(r'\s+', ' ', html.unescape(highlights)).strip()
    return {'query': query, 'documents': documents, 'count': found['count']}


def sent(paperless, path, data, kind, method='POST', opener=None, timeout=TIMEOUT):
    """A write to Paperless; a server that serves no version 9 is asked again with none, as Paperless.get does."""
    url = f'{paperless.base}/api{path}'
    try:
        return request(url, {**paperless.headers, 'Content-Type': kind}, data, opener, method, timeout)
    except Failure as failure:
        if failure.code != 406 or paperless.headers['Accept'] != PAPERLESS_VERSION:
            raise
    paperless.headers = {**paperless.headers, 'Accept': 'application/json'}
    return request(url, {**paperless.headers, 'Content-Type': kind}, data, opener, method, timeout)


def document_reviewed(base, id):
    if not (id.isascii() and id.isdigit()):
        sys.exit(__doc__)
    paperless = Paperless(base)
    inbox = {tag['id'] for tag in paperless.get('/tags/', page_size=EVERY_TAG)['results'] if tag.get('is_inbox_tag')}
    tags = paperless.get(f'/documents/{id}/', fields='tags')['tags']
    sent(paperless, f'/documents/{id}/', json.dumps({'tags': [tag for tag in tags if tag not in inbox]}).encode(), 'application/json', 'PATCH')
    return {}


class Refused(Exception):
    """Paperless refused what was sent (400): its reason, and the first field it is about, or ""."""

    def __init__(self, reason, field=''):
        super().__init__(reason)
        self.field = field


class Refusals(urllib.request.HTTPErrorProcessor):
    """Raises Refused with the reason Paperless gives for a 400; every other answer goes on as homeserver.fetch takes it."""

    def http_response(self, request, response):
        if response.code != 400:
            return super().http_response(request, response)
        try:
            detail = json.loads(response.read())
        except ValueError:
            detail = None

        def said(value):  # Django REST's errors: a string, or lists and objects of them
            if isinstance(value, str):
                return [value]
            return [text for inner in (value.values() if isinstance(value, dict) else value if isinstance(value, list) else [])
                    for text in said(inner)]

        raise Refused(' '.join(said(detail)) or 'Paperless refused it', next(iter(detail), '') if isinstance(detail, dict) else '')

    https_response = http_response


EDIT_TIMEOUT = 20  # Seconds a write may take: Paperless moves the document's file and indexes its text again
LOST_WAIT = 2  # Seconds before a document without the edit whose answer was lost is read once more
MATCH_AUTO = 6  # How a new name is matched to later documents: learnt, as one made in Paperless's web client is
EDITED = {'type': ('document_type', '/document_types/'), 'correspondent': ('correspondent', '/correspondents/')}


def document_choices(base):
    paperless = Paperless(base)
    paths = {**{name: path for name, (_, path) in EDITED.items()}, 'tags': '/tags/'}
    with ThreadPoolExecutor(WORKERS) as pool:
        found = pool.map(lambda path: paperless.get(path, page_size=EVERY_TAG)['results'], paths.values())
    return {name: [{'id': item['id'], 'name': item.get('name') or ''} for item in items] for name, items in zip(paths, found)}


def edit_changes(text):
    """document-edit's changes, from stdin as any user of the computer can read an argument, or the usage: what goes to Paperless is only what this knows."""
    def known_id(value):
        return type(value) is int and value > 0

    def one(value):  # An id, or a new one's name
        return known_id(value) or isinstance(value, dict) and list(value) == ['name'] and isinstance(value['name'], str)

    def many(value):
        return isinstance(value, list) and all(map(one, value))

    known = {'title': lambda value: isinstance(value, str), 'type': lambda value: value is None or one(value),
             'correspondent': lambda value: value is None or one(value), 'addTags': many,
             'removeTags': lambda value: isinstance(value, list) and all(map(known_id, value))}
    try:
        changes = json.loads(text)
    except ValueError:
        changes = None
    if not isinstance(changes, dict) or not changes or not all(name in known and known[name](value) for name, value in changes.items()):
        sys.exit(__doc__)
    return changes


def found_written(paperless, id, body, added, removed):
    """The document, when it has an edit whose answer was lost, or None when it hasn't."""
    now = None
    for wait in (0, LOST_WAIT):  # Paperless may still have been at it
        time.sleep(wait)
        try:
            now = paperless.get(f'/documents/{id}/')
        except Failure:
            now = None
            continue
        tags = set(now['tags'])
        if all(now[field] == value for field, value in body.items() if field != 'tags') and tags.issuperset(added) and tags.isdisjoint(removed):
            return now
    if now is None:
        raise Failure('unknown', "it isn't known if Paperless wrote it")
    return None


def document_edit(base, id):
    id, changes = document_id(id), edit_changes(sys.stdin.read())
    paperless = Paperless(base)
    opener = urllib.request.build_opener(Refusals, homeserver.OwnOrigin)

    def write(path, body, method):
        return sent(paperless, path, json.dumps(body).encode(), 'application/json', method, opener, EDIT_TIMEOUT)

    def named(field, path, value):  # An id, None, or the id of a new one, made unless one of that name is there by now
        if not isinstance(value, dict):
            return value
        name = value['name']
        try:
            found = [item for item in paperless.get(path, name__iexact=name)['results'] if item['name'].casefold() == name.casefold()]
            found.sort(key=lambda item: item['name'] != name)  # The very one first, when others differ from it only in case
            return (found[0] if found else write(path, {'name': name, 'matching_algorithm': MATCH_AUTO}, 'POST'))['id']
        except Failure as failure:
            if failure.code == 403:
                raise Refused("Your Paperless account can't create new names.", field)
            raise

    try:
        if paperless.get(f'/documents/{id}/', fields='user_can_change').get('user_can_change') is False:  # Before a new name is made for it
            raise Failure('forbidden', 'this account may not change it')
        body = {field: named(field, path, changes[name]) for name, (field, path) in EDITED.items() if name in changes}
        if 'title' in changes:
            body['title'] = changes['title']
        added, removed = [named('tags', '/tags/', tag) for tag in changes.get('addTags', [])], changes.get('removeTags', [])
        if not set(added).isdisjoint(removed):  # As a new one's name can be that of one taken off
            raise Refused("The same tag can't be put on and taken off at once.", 'tags')
        if added or removed:  # Last, right before the write: one changed in Paperless meanwhile stays as it is there
            tags = paperless.get(f'/documents/{id}/', fields='tags')['tags']
            body['tags'] = list(dict.fromkeys([tag for tag in tags if tag not in removed] + added))
        try:
            written = write(f'/documents/{id}/', body, 'PATCH')
        except Failure as failure:
            if failure.code is not None and failure.code < 500:
                raise
            written = found_written(paperless, id, body, added, removed)
            if written is None:
                raise
        if removed and not set(removed).isdisjoint(written.get('tags', removed)):  # It took the write, and doesn't say they're off
            raise Failure('unknown', "it isn't known if Paperless wrote it")
    except Refused as refused:
        return {'state': 'refused', 'error': str(refused), 'field': refused.field}
    except Failure as failure:
        if failure.code == 403:
            raise Failure('forbidden', 'this account may not change it')
        if failure.code == 404:
            raise Failure('gone', 'it is no longer in Paperless')
        raise
    try:
        return {'document': whole_document(paperless, written)}
    except Failure:  # It is written all the same
        return {}


def task_document(task):
    """The id of the document a finished task made: related_document (version 9, a number or its text),
    related_document_ids (10), or the one its result names."""
    found = task.get('related_document') or (task.get('related_document_ids') or [None])[0]
    if found is None:
        named = re.search(r'New document id (\d+)', task.get('result') or '')
        found = named and named.group(1)
    return int(found) if found is not None and str(found).isdigit() else None


def document_add(base, file):
    paperless = Paperless(base)
    path = Path(file)
    try:
        data = path.read_bytes()
    except OSError:
        raise Failure('unreachable', f"{path.name} can't be read")
    print(json.dumps({'step': 'uploading'}), flush=True)
    boundary = secrets.token_hex(16)
    # Django's header parser takes a backslash before the closing quote for an escaped quote, so none is sent
    quoted = re.sub(r'[\r\n\\]', '_', path.name).replace('"', '\\"')
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{quoted}"\r\n'
            f'Content-Type: application/octet-stream\r\n\r\n').encode(errors='replace') + data + f'\r\n--{boundary}--\r\n'.encode()
    try:
        task = sent(paperless, '/documents/post_document/', body, f'multipart/form-data; boundary={boundary}',
                    opener=urllib.request.build_opener(Refusals, homeserver.OwnOrigin), timeout=UPLOAD_TIMEOUT)
    except Refused as refused:
        return {'step': 'refused', 'reason': str(refused)}
    print(json.dumps({'step': 'reading'}), flush=True)
    deadline = time.monotonic() + TASK_WAIT
    while time.monotonic() < deadline:
        # A list of the tasks with that id; none yet while Paperless has still to note it. An ask that gets no answer
        # is asked again: Paperless reads the file all the same
        try:
            tasks = paperless.get('/tasks/', task_id=task)
        except Failure as failure:
            if failure.state != 'unreachable':
                raise
            time.sleep(TASK_POLL)
            continue
        tasks = tasks.get('results', []) if isinstance(tasks, dict) else tasks or []
        status = (tasks[0].get('status') or '').upper() if tasks else 'PENDING'  # Version 10 has it in lower case
        if status in ('SUCCESS', 'FAILURE', 'REVOKED'):
            id = task_document(tasks[0]) if status == 'SUCCESS' else None
            if id is not None:
                return {'step': 'added', 'id': id}
            result = tasks[0].get('result_data') or {}  # Version 10's, where 9 has its result in words
            return {'step': 'refused', 'reason': tasks[0].get('result') or result.get('error_message') or result.get('reason')
                    or 'Paperless did not take it'}
        time.sleep(TASK_POLL)
    raise Failure('unreachable', 'Paperless is still reading it')


BOOK = {
    'read': ('/api/Reader/mark-read', lambda series, _: {'seriesId': series}),
    'unread': ('/api/Reader/mark-unread', lambda series, _: {'seriesId': series}),
    'later': ('/api/want-to-read/add-series', lambda series, _: {'seriesIds': [series]}),
    'not-later': ('/api/want-to-read/remove-series', lambda series, _: {'seriesIds': [series]}),
    'off-deck': ('/api/Series/remove-from-on-deck?seriesId={series}', lambda series, _: {}),
    'collect': ('/api/Collection/update-for-series', lambda series, collection: {'collectionTagId': collection, 'seriesIds': [series]}),
}


def book(base, action, series, collection=None):
    if action not in BOOK or not (series.isascii() and series.isdigit()) or (action == 'collect') != ((collection or '').isascii() and (collection or '').isdigit()):
        sys.exit(__doc__)
    kavita = Kavita(base)
    path, body = BOOK[action]
    if action == 'collect':
        title = next((item.get('title', '') for item in kavita.get('/api/Collection?ownedOnly=true') if item['id'] == int(collection)), None)
        if title is None:
            sys.exit(__doc__)
        kavita.get(path, {**body(int(series), int(collection)), 'collectionTagTitle': title})
    else:
        kavita.get(path.format(series=series), body(int(series), None))
    return {}


def video(base, action, item):
    jellyfin = Jellyfin(base)
    if action == 'watched':
        jellyfin.send('POST', f'/UserPlayedItems/{item}?userId={jellyfin.user}')
    elif action == 'unwatched':
        jellyfin.send('DELETE', f'/UserPlayedItems/{item}?userId={jellyfin.user}')
    elif action == 'forget':
        jellyfin.send('POST', f'/UserItems/{item}/UserData?userId={jellyfin.user}', {'PlaybackPositionTicks': 0})
    else:
        sys.exit(__doc__)
    return {}


def minutes(ticks):
    return round((ticks or 0) / 600_000_000)


def left(entry):
    at, length = (entry.get('UserData') or {}).get('PlaybackPositionTicks') or 0, entry.get('RunTimeTicks') or 0
    return max(1, minutes(length - at)) if 0 < at < length else 0


def item(base, id, season=None):
    jellyfin = Jellyfin(base)
    user = jellyfin.user
    fields = 'Fields=Overview,Genres,ProductionYear,RunTimeTicks'
    found = jellyfin.get(f'/Items/{id}?userId={user}&{fields}')
    kind = found.get('Type', '')
    series_id = found['Id'] if kind == 'Series' else found.get('SeriesId') if kind in ('Episode', 'Season') else None

    def watching(entry):
        data = entry.get('UserData') or {}
        return {'minutes': minutes(entry.get('RunTimeTicks')), 'left': left(entry),
                'progress': round((data.get('PlayedPercentage') or 0) / 100, 4), 'played': bool(data.get('Played')),
                'url': f'{jellyfin.base}/web/#/details?id={entry["Id"]}&serverId={entry.get("ServerId", "")}'}

    if series_id is None:  # A film (or anything else Jellyfin plays on its own)
        return {'item': {'itemId': found['Id'], 'kind': 'film', 'title': found.get('Name', ''), 'next': '',
                         'year': str(found.get('ProductionYear') or ''), 'genres': found.get('Genres') or [],
                         'overview': found.get('Overview') or '', 'cover': jellyfin.poster(found), **watching(found)},
                'seasons': [], 'season': '', 'episodes': []}
    series = found if kind == 'Series' else jellyfin.get(f'/Items/{series_id}?userId={user}&{fields}')
    if kind == 'Episode':
        next_episode = found
    else:
        up = jellyfin.get(f'/Shows/NextUp?userId={user}&seriesId={series_id}&Limit=1&{fields}').get('Items') or []
        next_episode = up[0] if up else None
    listed = jellyfin.get(f'/Shows/{series_id}/Seasons?userId={user}').get('Items') or []
    seasons = [{'id': entry['Id'], 'name': entry.get('Name', '')} for entry in listed]
    # Where one never started opens: its first season, not its specials (season 0, listed first)
    first = next((entry['Id'] for entry in listed if (entry.get('IndexNumber') or 0) >= 1), seasons[0]['id'] if seasons else '')
    shown = season or (next_episode or {}).get('SeasonId') or first
    episodes = jellyfin.get(f'/Shows/{series_id}/Episodes?userId={user}&seasonId={shown}&{fields}').get('Items') or [] if shown else []
    if next_episode is None and episodes:
        next_episode = episodes[0]
    head = next_episode or series
    label = ''
    if next_episode is not None:
        number, at = next_episode.get('IndexNumber'), next_episode.get('ParentIndexNumber')
        label = ' · '.join(filter(None, [f'S{at}E{number}' if at is not None and number is not None else '', next_episode.get('Name', '')]))
    return {'item': {'itemId': head['Id'], 'kind': 'series', 'title': series.get('Name', ''), 'next': label,
                     'year': str(series.get('ProductionYear') or ''), 'genres': series.get('Genres') or [],
                     'overview': series.get('Overview') or '', 'cover': jellyfin.poster(series), **watching(head)},
            'seasons': seasons, 'season': shown,
            'episodes': [{'itemId': entry['Id'], 'number': entry.get('IndexNumber'), 'name': entry.get('Name', ''), **watching(entry)}
                         for entry in episodes]}


LOOSE = -100000  # Kavita's volume number for the chapters in no volume (0 before 0.8), and a chapter's number in a book of one
SPECIAL = 100000  # Its volume number for the specials


def plain_text(summary):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', summary or ''))).strip()


def numbered(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return 0.0


def shown_number(number):
    return str(int(number)) if number == int(number) else str(number)


def chapter_name(series_name, chapter):
    """A chapter's own name, without the series' in front: "Vol. 01" rather than "Bleach Vol. 01"."""
    title = chapter.get('titleName') or ''
    return title[len(series_name):].strip(' -—·:') if series_name and title.startswith(series_name) else title


def series_page(base, id):
    if not (id.isascii() and id.isdigit()):
        sys.exit(__doc__)
    kavita = Kavita(base)
    series, meta, volumes, point = kavita.together(f'/api/Series/{id}', f'/api/Series/metadata?seriesId={id}', f'/api/Series/volumes?seriesId={id}',
                                                   f'/api/Reader/continue-point?seriesId={id}')
    meta, volumes, point = meta or {}, volumes or [], point or {}
    name = series.get('name', '')

    def chapter_number(chapter):
        return numbered(chapter.get('minNumber', chapter.get('number')))

    def reading(chapters, pages, read):
        ordered = sorted(chapters, key=chapter_number)
        opens = next((chapter for chapter in ordered if chapter.get('pagesRead', 0) < chapter.get('pages', 0)), ordered[0] if ordered else None)
        return {'pages': pages, 'pagesRead': read, 'progress': progress(read, pages), 'read': pages > 0 and read >= pages,
                'url': kavita.reader(series, opens['id']) if opens else ''}

    parts, loose = [], []
    # Before Kavita 0.8 the chapters in no volume were volume 0; since, a volume 0 is a real one (a prequel)
    old = not any(numbered(volume.get('minNumber', volume.get('number'))) <= LOOSE for volume in volumes)
    for volume in sorted(volumes, key=lambda volume: numbered(volume.get('minNumber', volume.get('number')))):
        number = numbered(volume.get('minNumber', volume.get('number')))
        chapters = [chapter for chapter in volume.get('chapters') or [] if not chapter.get('isSpecial')]
        if number >= SPECIAL or not chapters:
            continue
        if number <= LOOSE or (number == 0 and old):
            loose += chapters
            continue
        parts.append({'id': f'volume-{volume["id"]}', 'kind': 'volume', 'number': shown_number(number), 'title': '', 'chapters': len(chapters),
                      **reading(chapters, volume.get('pages', 0), volume.get('pagesRead', 0))})
    for chapter in sorted(loose, key=chapter_number):
        number = chapter_number(chapter)
        # One of no number (a book's file) is called by its own title, else the series'
        parts.append({'id': f'chapter-{chapter["id"]}', 'kind': 'chapter', 'number': shown_number(number) if number > LOOSE else '',
                      'title': chapter_name(name, chapter) or ('' if number > LOOSE else chapter.get('titleName') or name), 'chapters': 0,
                      **reading([chapter], chapter.get('pages', 0), chapter.get('pagesRead', 0))})
    pages, read = series.get('pages', 0), series.get('pagesRead', 0)
    year = meta.get('releaseYear') or 0
    return {'item': {'seriesId': series['id'], 'libraryId': series['libraryId'], 'kind': kavita.kind(series),
                     'title': name, 'next': chapter_name(name, point) if point and len(parts) > 1 else '',
                     'year': str(year) if year > 0 else '', 'writers': [person.get('name', '') for person in meta.get('writers') or []],
                     'genres': [genre.get('title', '') for genre in meta.get('genres') or []], 'summary': plain_text(meta.get('summary')),
                     'pages': pages, 'pagesRead': read, 'progress': progress(read, pages), 'read': pages > 0 and read >= pages,
                     'url': kavita.reader(series, point['id']) if point.get('id') else f'{kavita.base}/library/{series["libraryId"]}/series/{series["id"]}'},
            'parts': parts}


def answer_request(base, action, id):
    if action not in ('approve', 'decline') or not (id.isascii() and id.isdigit()):
        sys.exit(__doc__)
    if not base:
        raise Failure('not_configured', 'no Seerr URL')
    request(f'{base.rstrip("/")}/api/v1/request/{id}/{action}', {'X-Api-Key': secret('seerr')}, b'')
    return {}


def plain(text):
    return ''.join(character for character in text.casefold() if character.isalnum())


def seerr_poster(base, path):
    """Where Seerr's pages have a poster, which its own image route serves with no key; "" with none."""
    if not path:
        return ''
    return f'{base.rstrip("/")}/_next/image?url={urllib.parse.quote(TMDB_POSTER + path, safe="")}&w=256&q=75'


def seerr_search(base, words):
    try:
        if not base:
            raise Failure('not_configured', 'no Seerr URL')
        headers = {'X-Api-Key': secret('seerr')}

        def search(query):
            for language in SEERR_LANGUAGES:
                found = request(f'{base.rstrip("/")}/api/v1/search?query={urllib.parse.quote(query, safe="")}&page=1&language={language}',
                                headers).get('results', [])
                items = [{'tmdbId': item['id'], 'kind': item['mediaType'], 'title': item.get('title') or item.get('name') or '',
                          'year': (item.get('releaseDate') or item.get('firstAirDate') or '')[:4],
                          'status': SEERR_STATUS.get((item.get('mediaInfo') or {}).get('status'), ''),
                          'itemId': (item.get('mediaInfo') or {}).get('jellyfinMediaId') or '',
                          'cover': seerr_poster(base, item.get('posterPath'))}
                         for item in found if item.get('mediaType') in ('movie', 'tv')]
                if items:
                    return items
            return []

        title, items = words, search(words)
        dated = TRAILING_YEAR.match(words)
        if dated and not items:  # The year isn't part of a title ("blade runner 2049" is): it picks the title's matches of that year
            title, year = dated.groups()
            items = search(title)
            items = [item for item in items if item['year'] == year] or items
    except Failure as failure:  # With its words, so the shell drops it once they changed
        return {'words': words, 'items': [], 'state': failure.state, 'error': failure.error}
    items.sort(key=lambda item: plain(item['title']) != plain(title))  # Stable: in Seerr's order otherwise
    return {'words': words, 'items': items[:SEERR_FOUND]}


def ask(base, kind, id):
    if kind not in ('movie', 'tv') or not (id.isascii() and id.isdigit()):
        sys.exit(__doc__)
    if not base:
        raise Failure('not_configured', 'no Seerr URL')
    body = {'mediaType': kind, 'mediaId': int(id), **({'seasons': 'all'} if kind == 'tv' else {})}
    request(f'{base.rstrip("/")}/api/v1/request', {'X-Api-Key': secret('seerr'), 'Content-Type': 'application/json'},
            json.dumps(body).encode())
    return {}


def main(args):
    commands = {'read': (read, (2,)), 'watch': (watch, (5,)), 'search': (search, (4, 5)), 'videos': (videos, (4,)), 'video-list': (video_list, (7,)), 'genre-series': (genre_series, (3,)), 'authors': (authors, (2,)), 'sets': (sets, (2,)),
                'save-playlist': (save_playlist, (3,)), 'shelves': (shelves, (2,)), 'book': (book, (4, 5)), 'video': (video, (4,)), 'item': (item, (3, 4)), 'series': (series_page, (3,)),
                'request': (answer_request, (4,)), 'seerr-search': (seerr_search, (3,)), 'ask': (ask, (4,)), 'photos': (photos, (2,)),
                'album': (album, (5,)), 'photo-preview': (photo_preview, (3,)), 'photo-play': (photo_play, (3,)),
                'photo-save': (photo_save, (4,)), 'favourite': (favourite, (4,)),
                'documents': (documents, (2,)), 'document-list': (document_list, (5,)), 'document-page': (document_page, (3,)),
                'document-open': (document_open, (3,)), 'document-save': (document_save, (4,)),
                'document-search': (document_search, (3,)), 'document-reviewed': (document_reviewed, (3,)), 'document-add': (document_add, (3,)),
                'document-choices': (document_choices, (2,)), 'document-edit': (document_edit, (3,))}
    if not args or args[0] not in commands or len(args) not in commands[args[0]][1] \
            or (args[0] == 'search' and args[4:] not in ([], ['full'])) or (args[0] == 'videos' and not args[3].isdigit()):
        sys.exit(__doc__)
    try:
        answer = {'error': '', 'state': 'ok', **commands[args[0]][0](*args[1:])}
    except Failure as failure:
        answer = {'state': failure.state, 'error': failure.error}
    print(json.dumps(answer), flush=True)
    if answer['state'] == 'ok':
        land()
    sys.stdout.close()
    if answer['state'] == 'ok' and args[0] in KEPT_ANSWERS:
        if args[0] != 'video-list':
            keep(args[0], answer)
        elif args[3:6] == ['all', '', '']:  # A filter goes with the sidebar, so the next start has none
            keep(args[0], dict(answer, items=answer['items'][:VIDEOS_KEPT], next=''))
    if used:
        prune()


if __name__ == '__main__':
    main(sys.argv[1:])
