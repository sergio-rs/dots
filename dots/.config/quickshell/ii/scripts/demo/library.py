#!/usr/bin/env python3
"""Builds an own library for the demo (bin/dots demo --library FOLDER), kept outside the repo: the titles picked in
FOLDER/picks.json, with their covers, as the shell already has them.

    python3 scripts/demo/library.py build FOLDER

picks.json:
    {"libraries": ["Manga", "Novels"],                        Read's libraries, by name (optional)
     "books": [{"title", "author", "library" (an index in libraries, 0 by default), "as" (another title to show),
                "progress" (0 to 1: those begun are Continue reading), "at" ("Vol. 98")}],
     "films": [{"title", "year", "kind" ("Series" or "Movie"), "row" ("resume", "nextUp", or none), "episode",
                "progress", "genres" ([name])}],
     "music": {"playlists": [name, or [name, the days since it changed]], "albums": [[name, artist]],
               "songs": 12 (a playlist's first songs kept), "liked": [[name, artist]],
               "playing": {"playlist": name, "title": a song's title},
               "queue": [[title, artist]] (what plays, then what comes next)},
     "sets": [a recording's .cue file],                       Music's DJ sets, each track where it first plays
     "tasks": [{"title", "at" ("HH:MM", or none)}], "events": [{"title", "at"}], "meals": [{"at", "grams"}], "alert": a homeserver notice,
     "pulls": {"own": [{"number", "title", "repo", "checks", "hours"}], "review": [the same, with "author"]},
     "notifications": [[app, icon, picture, title, body, minutes ago]],
     "home": {entity id: {"state", "unit", "name"}},          Home's readings, each plausible, none real
     "photos": [file name]}                                   Photos' pictures, in FOLDER/photos/, in the order shown:
                                                              Latest's twelve, then On this day's three, then the albums

Books' and films' covers are the ones the shell cached from Kavita and Jellyfin (its kept answers, read.json,
watch.json and video-list.json under ~/.cache/quickshell/media/library): nothing is asked of either server. The music is asked of
Navidrome through the shell's own helper (scripts/music/navidrome.py, which reads its login from the keyring and
writes nothing), read-only: the library, the picked playlists, and the covers of their albums. Only titles, names,
years, authors, lengths, tempos and covers are kept: no account, no address, and no progress but the one picked. The photos are yours to put in
FOLDER/photos/, their metadata stripped, as nothing here reads or changes them.

It writes FOLDER/library.json and FOLDER/covers/, replacing what a build before wrote there.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

SHELL = Path(__file__).resolve().parents[2]
CACHE = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'quickshell/media/library'
SETTINGS = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'illogical-impulse/fork.json'
UNKNOWN = ('[Unknown Album]', '[Unknown Artist]', 'Unknown Artist', '')


def slug(title):
    """A file name from the title; a long one (an album credited to twenty artists) cut, with a hash to keep it apart"""
    name = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-') or 'untitled'
    return name if len(name) <= 80 else name[:72] + '-' + hashlib.sha1(title.encode()).hexdigest()[:7]


def kept(name):
    """A kept answer of the shell's (library.py's), {} when it has none."""
    try:
        return json.loads((CACHE / f'{name}.json').read_text())
    except (OSError, ValueError):
        return {}


def copy_cover(source, covers, title):
    """A cached cover, copied under the title's slug; its file name, or "" when the shell has none."""
    path = Path(source.removeprefix('file://')) if source else None
    if not path or not path.is_file():
        return ''
    name = slug(title) + (path.suffix or '.jpg')
    shutil.copy(path, covers / name)
    return name


class Navidrome:
    """The shell's helper, asked one request at a time; its proxy serves the covers."""

    def __init__(self, url):
        self.process = subprocess.Popen([sys.executable, str(SHELL / 'scripts/music/navidrome.py'), url],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        hello = json.loads(self.process.stdout.readline() or '{}')
        if hello.get('state') != 'ok':
            self.close()
            raise SystemExit(f'Navidrome: {hello.get("state", "no answer")} {hello.get("error", "")}'.strip())
        self.proxy = hello['proxy']
        self.next = 1

    def ask(self, command, **args):
        self.process.stdin.write(json.dumps({'id': self.next, 'command': command, **args}) + '\n')
        self.process.stdin.flush()
        self.next += 1
        answer = json.loads(self.process.stdout.readline() or '{}')
        if answer.get('state') != 'ok':
            raise SystemExit(f'Navidrome {command}: {answer.get("state", "no answer")} {answer.get("error", "")}'.strip())
        return answer

    def cover(self, cover_id, covers, title):
        if not cover_id:
            return ''
        name = slug(title) + '.jpg'
        base = self.proxy if '://' in str(self.proxy) else f'http://127.0.0.1:{self.proxy}'
        try:
            with urllib.request.urlopen(f'{base}/cover/{cover_id}?size=360', timeout=30) as response:
                (covers / name).write_bytes(response.read())
        except OSError:  # One the server has no picture for: the album shows without, as a book with none does
            return ''
        return name

    def close(self):
        self.process.stdin.close()
        self.process.terminate()
        self.process.wait(timeout=10)


def music(picks, covers):
    url = json.loads(SETTINGS.read_text()).get('library', {}).get('navidromeUrl', '')
    if not url:
        raise SystemExit(f'no library.navidromeUrl in {SETTINGS}')
    navidrome = Navidrome(url)
    try:
        everything = navidrome.ask('library')
        listed = {playlist['name']: playlist for playlist in navidrome.ask('playlists')['playlists']}
        albums, where = [], {}  # The albums shown, and where each album id is among them

        def album_of(album_id):
            if album_id not in where:
                found = next((a for a in everything['albums'] if a['id'] == album_id), None)
                if found is None:
                    raise SystemExit(f'a playlist song is on album {album_id}, which the library has not')
                songs = [s for s in everything['songs'] if s['albumId'] == album_id]
                where[album_id] = len(albums)
                albums.append({'name': found['name'], 'artist': found['artist'], 'cover_id': found['cover'],
                               'year': found.get('year'), 'genre': found.get('genre', '').split(' (')[0], 'ids': [s['id'] for s in songs],
                               'songs': [s['title'].strip() for s in songs], 'seconds': [s['duration'] for s in songs],
                               'bpm': [s['bpm'] or 0 for s in songs]})
            return where[album_id]

        def album_named(name, artist):
            found = next((a for a in everything['albums'] if a['name'] == name and a['artist'] == artist), None)
            if found is None:
                raise SystemExit(f'no album {name} by {artist} in Navidrome')
            return album_of(found['id'])

        for name, artist in picks.get('albums', []):
            album_named(name, artist)
        liked = [album_named(name, artist) for name, artist in picks.get('liked', [])]
        playlists, playing = [], None
        for picked in picks.get('playlists', []):
            name, ago = (picked, None) if isinstance(picked, str) else picked
            if name not in listed:
                raise SystemExit(f'no playlist {name} in Navidrome')
            songs = [s for s in navidrome.ask('playlist', playlistId=listed[name]['id'])['playlist']['songs']
                     if s['album'] not in UNKNOWN and s['artist'] not in UNKNOWN][:picks.get('songs', 12)]
            entry = {'name': name, 'songs': [], **({} if ago is None else {'ago': ago})}
            for song in songs:
                a = album_of(song['albumId'])
                entry['songs'].append([a, albums[a]['ids'].index(song['id'])])
                wanted = picks.get('playing', {})
                if playing is None and wanted.get('playlist') == name and wanted.get('title') in (None, song['title']):
                    playing = entry['songs'][-1]
            playlists.append(entry)
        queue = []
        for title, artist in picks.get('queue', []):
            song = next((s for s in everything['songs'] if s['title'] == title and s['artist'] == artist), None)
            if song is None:
                raise SystemExit(f'no song {title} by {artist} in Navidrome')
            a = album_of(song['albumId'])
            queue.append([a, albums[a]['ids'].index(song['id'])])
        playing = queue[0] if queue else playing
        for album in albums:
            album['cover'] = navidrome.cover(album.pop('cover_id'), covers, f'{album["artist"]} {album["name"]}')
            del album['ids']
    finally:
        navidrome.close()
    if playing is None:
        raise SystemExit(f'no song to play: {picks.get("playing")} is in none of the playlists picked, '
                         f'among their first {picks.get("songs", 12)} songs ("songs" keeps more)')
    return {'albums': albums, 'playlists': playlists, 'playing': playing, **({'liked': liked} if liked else {}),
            **({'queue': queue} if queue else {})}


def recorded_set(path, tempos):
    """A recording's tracklist from rekordbox's cue sheet: each track where it first plays (the sheet has a line each
    time the mix goes back to it), its tempo where the library has the song. rekordbox writes hours, minutes and seconds."""
    path = Path(path).expanduser()
    text = path.read_text(errors='replace')
    date = re.search(r'REM DATE (\d{4})-(\d\d)-(\d\d)', text)
    found, at = {}, []
    for title, artist, hours, minutes, seconds in re.findall(
            r'TITLE "(.*)"\n\s*PERFORMER "(.*)"\n\s*FILE .*\n\s*INDEX 01 (\d+):(\d+):(\d+)', text):
        time = int(hours) * 3600 + int(minutes) * 60 + int(seconds)
        at.append(time)
        found.setdefault((title, artist), {'time': time, 'artist': artist, 'title': title.replace(' (Original Mix)', ''),
                                           'bpm': tempos.get(title.replace(' (Original Mix)', '').lower(), 0), 'key': '', 'file': ''})
    if not date or not found:
        raise SystemExit(f'no tracklist in {path.name}')
    length = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                             str(path.with_suffix('.wav'))], capture_output=True, text=True).stdout.strip()
    recorded = datetime(*map(int, date.groups()), 21).timestamp()
    return {'name': path.stem, 'recorded': recorded, 'seconds': round(float(length)) if length else max(at) + 180,
            'tracks': list(found.values())}


def build(folder):
    picks = json.loads((folder / 'picks.json').read_text())
    # Built beside the last build and swapped in at the end: a build that stops leaves the last one whole
    covers = folder / 'covers.new'
    shutil.rmtree(covers, ignore_errors=True)
    covers.mkdir(parents=True)
    by_cover = {}
    series = {item['title']: item for item in kept('read').get('series', [])}
    watch = kept('watch')
    films = {}
    for item in [*watch.get('resume', []), *watch.get('nextUp', []), *kept('video-list').get('items', [])]:
        films.setdefault(item['title'], item)
    books = []
    for pick in picks.get('books', []):
        if pick['title'] not in series:
            raise SystemExit(f'no {pick["title"]} among the series the shell has from Kavita')
        shown_as = pick.get('as', pick['title'])
        by_cover[shown_as] = copy_cover(series[pick['title']]['cover'], covers, shown_as)
        books.append({'title': shown_as, 'author': pick.get('author', ''), 'library': pick.get('library', 0),
                      **{key: pick[key] for key in ('progress', 'at') if key in pick}})
    picked_films = []
    for pick in picks.get('films', []):
        if pick['title'] not in films:
            raise SystemExit(f'no {pick["title"]} among the titles the shell has from Jellyfin')
        by_cover[pick['title']] = copy_cover(films[pick['title']]['cover'], covers, pick['title'])
        picked_films.append({'title': pick['title'], 'year': pick.get('year', ''), 'kind': pick.get('kind', 'Series'),
                             **{key: pick[key] for key in ('row', 'episode', 'progress', 'genres') if key in pick}})
    photos = picks.get('photos', [])
    gone = [name for name in photos if not (folder / 'photos' / name).is_file()]
    if gone:
        raise SystemExit(f'no {", ".join(gone)} in {folder / "photos"}')
    library = {'libraries': picks.get('libraries', []), 'books': books, 'films': picked_films,
               'home': picks.get('home', {}), 'photos': photos,
               **{key: picks[key] for key in ('tasks', 'events', 'meals', 'alert', 'pulls', 'notifications') if key in picks}}
    for meal in library.get('meals', []):
        if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', meal.get('at', '')):  # a wrong time would leave the sidebar's later tabs empty
            raise SystemExit(f'a meal needs its time as "at": "HH:MM", not {meal}')
    if picks.get('music'):
        library['music'] = music(picks['music'], covers)
        for album in library['music']['albums']:
            by_cover[album['name']] = album['cover']
    if picks.get('sets'):
        tempos = {title.replace(' (Original Mix)', '').lower(): bpm for album in library.get('music', {}).get('albums', [])
                  for title, bpm in zip(album['songs'], album['bpm'])}
        library['sets'] = [recorded_set(path, tempos) for path in picks['sets']]
    library['covers'] = {title: name for title, name in by_cover.items() if name}
    missing = [title for title, name in by_cover.items() if not name]
    (folder / 'library.json.new').write_text(json.dumps(library, ensure_ascii=False, indent=1))
    shutil.rmtree(folder / 'covers', ignore_errors=True)
    covers.rename(folder / 'covers')
    (folder / 'library.json.new').rename(folder / 'library.json')
    print(f'{len(books)} books, {len(picked_films)} films, '
          f'{len(library.get("music", {}).get("albums", []))} albums, {len(library["covers"])} covers in {folder}')
    if missing:
        print('no cover for: ' + ', '.join(missing))


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != 'build':
        raise SystemExit(__doc__)
    build(Path(sys.argv[2]).expanduser())
