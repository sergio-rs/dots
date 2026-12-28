#!/usr/bin/env python3
"""A Navidrome playlist downloaded as a folder of real files, for rekordbox or any other program.  The server is the
original; this copies one way, server to folder, a playlist at a time and only when asked.

    djpull.py pull <Navidrome URL> <folder> <playlist id>
    djpull.py status <Navidrome URL> <folder>

The folder is the one the Music tab downloads to: the user's Downloads, or one picked there (a DJ drive's, say).  It
holds a folder per playlist.  pull makes <folder>/<playlist name>/ hold the original file of each of the playlist's
songs (Subsonic's download, never a transcode), named "Artist - Title.ext" with what exFAT and Windows refuse
replaced.  It downloads the files that aren't there and removes only files it put there itself whose songs have left
the playlist.  A file it didn't put there is never written over, renamed or removed, one with a song's name included;
nor is one of its own that has since been replaced (its size is no longer the one recorded).  What it put there is in
<folder>/.djpull.json, saved after each file:

    {playlist id: {"folder": its folder's name, "files": {file name: {"song": song id, "size": bytes}}}}

So each folder downloaded to knows only its own files.  When another folder is picked, the one before keeps its
files and its list, untouched, and the new one gets the playlist whole; picking the old one again goes on from its
list.  A playlist's folder moved away or deleted by hand is downloaded again when asked.

A playlist renamed on the server has its own files moved to the folder of its new name, not downloaded again.

pull prints one JSON object per line as it goes, and ends with "done":

    {"event": "start", "playlist", "folder", "total" (files to download), "remove" (files to remove)}
    {"event": "file", "index" (from 1), "total", "name"}        before each download
    {"event": "failed", "name", "error"}                        a file that couldn't be written, read or removed
    {"event": "done", "state", "error", "playlist", "folder", "added", "removed", "failed": [{"name", "error"}],
     "stopped"}

"folder" is the playlist's own, to open once done, or the one it would be in when it wasn't made (an empty playlist).

"state" is homeserver.py's ("ok", "not_configured", "rejected", "unreachable"), "no_folder" (the folder isn't there,
so nothing was done, and it isn't made: it may be a drive that is not connected) or "folder_error".  A file the
folder refuses (its I/O errors) is reported and the rest go on; a full or read-only disk or a list of its files that
can't be saved ("folder_error"), or three downloads in a row the server doesn't answer ("unreachable"), end the run.
SIGTERM or Ctrl+C ends it too ("stopped"): a download is written beside its place as "<name>.part" and renamed when
whole, and the part is removed on any way out; one a kill left is written over by the next run.

status answers, for each playlist downloaded to the folder whose own folder is still there, what a pull would do:

    {"state", "error", "there" (the folder is), "playlists": {playlist id: {"folder", "missing", "stale", "renamed"}}}
"""
import contextlib
import errno
import http.client
import json
import os
import re
import signal
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'homeserver'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from homeserver import Failure  # noqa: E402
from navidrome import Navidrome  # noqa: E402

STATE = '.djpull.json'
PART = '.part'
NAME_LIMIT = 240  # exFAT's is 255 UTF-16 units; the part's suffix and some slack come off it
DOWNLOAD_TIMEOUT = 30
CHUNK = 1 << 20
UNANSWERED = 3  # Downloads in a row the server doesn't answer before the run gives up
FATAL = {errno.ENOSPC: 'the disk is full', errno.EROFS: 'the folder is read-only (its drive remounted after an error?)',
         errno.EDQUOT: 'the disk is full'}


class Unanswered(Exception):
    """The server didn't send the file."""


def safe(name):
    """A name exFAT and Windows accept."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .') or '_'


def file_name(song):
    stem = safe(f"{song.get('artist') or 'Unknown'} - {song.get('title') or 'Untitled'}")
    suffix = safe(song.get('suffix') or '')
    name = f'{stem}.{suffix}' if suffix else stem
    while len(name.encode('utf-16-le')) // 2 > NAME_LIMIT:
        stem = stem[:-1].rstrip(' .')
        name = f'{stem}.{suffix}' if suffix else stem
    return name


def wanted(navidrome, playlist_id):
    """A playlist's name, its folder's name, and {file name: song id} in its order."""
    found = navidrome.call('getPlaylist', id=playlist_id).get('playlist', {})
    return found.get('name', ''), safe(found.get('name', '')), {file_name(song): song['id'] for song in found.get('entry', [])}


def there(path):
    """Whether a file is there; a drive that can't say raises, as "not there" would have it written over."""
    try:
        os.lstat(path)
        return True
    except (FileNotFoundError, NotADirectoryError):
        return False


def same(one, other):
    try:
        return os.path.samefile(one, other)
    except OSError:
        return False


@contextlib.contextmanager
def unstopped():
    """SIGTERM and Ctrl+C held back, so a file put in its place is always written down as its own."""
    held = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
    try:
        yield
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, held)


def read_state(root):
    path = root / STATE
    try:
        if not there(path):
            return {}
        state = json.loads(path.read_text())
        if not all(isinstance(held.get('folder'), str) and isinstance(held.get('files'), dict) for held in state.values()):
            raise ValueError('not a list of playlists')
    except (OSError, ValueError, AttributeError) as error:  # Starting over would forget which files are its own
        raise Failure('folder_error', f'{path} cannot be read ({error}); fix it or remove it, and the files there stay')
    return state


def save_state(root, state):
    written = root / (STATE + PART)
    try:
        written.write_text(json.dumps(state, indent=1, ensure_ascii=False))
        os.replace(written, root / STATE)
    except OSError as error:
        raise Failure('folder_error', f'{root / STATE} cannot be saved ({error.strerror or error})')
    finally:
        with contextlib.suppress(OSError):
            os.unlink(written)


def plan(root, folder, want, files):
    """What a pull would do in a playlist's folder, given the files of its own there: the names to download, those of
    its own to remove, those of its own a song now calls by other capitals on a drive that doesn't tell them apart
    ({old: new}, the same file), and the ones the drive can't answer for ([(name, error)])."""
    missing, unreadable = [], []
    for name in want:
        try:
            if not there(root / folder / name):
                missing.append(name)
        except OSError as error:
            unreadable.append((name, error))
    folded = {name.casefold(): name for name in want}
    stale, recased = [], {}
    for name in files:
        twin = folded.get(name.casefold())
        if name in want:
            continue
        if twin and twin not in files and same(root / folder / name, root / folder / twin):
            recased[name] = twin
        else:
            stale.append(name)
    return missing, stale, recased, unreadable


def fetch(navidrome, song_id, part):
    """The song's original file written whole to `part`; its size."""
    try:
        response = urllib.request.urlopen(navidrome.url('download', id=song_id), timeout=DOWNLOAD_TIMEOUT)
    except (urllib.error.URLError, http.client.HTTPException, OSError) as error:
        raise Unanswered(f'the server did not send it ({getattr(error, "reason", error)})')
    with response:
        if response.headers.get('Content-Type', '').startswith(('application/json', 'text/xml')):
            raise Unanswered('the server has no file for it')  # Subsonic answers an error as a document and 200
        size = 0
        with open(part, 'wb') as out:
            while True:
                try:
                    chunk = response.read(CHUNK)
                except (http.client.HTTPException, OSError) as error:
                    raise Unanswered(f'the server stopped sending it ({error})')
                if not chunk:
                    break
                out.write(chunk)
                size += len(chunk)
            out.flush()
            os.fsync(out.fileno())  # A drive's error shows here rather than after the rename
        if response.headers.get('Content-Length', '').isdigit() and size != int(response.headers['Content-Length']):
            raise Unanswered('the server stopped sending it')
    return size


def move(root, state, held, folder):
    """A playlist renamed on the server: its own files go to the folder of its new name, where that has none of the
    name already, and the old folder goes once it's empty."""
    old = held['folder']
    # The same folder when only its capitals changed, on a drive that ignores them
    if held['files'] and not same(root / old, root / folder):
        for name, file in list(held['files'].items()):
            source, target = root / old / name, root / folder / name
            if there(source) and os.lstat(source).st_size == file['size'] and not there(target):
                (root / folder).mkdir(exist_ok=True)
                os.replace(source, target)
            else:  # Gone, replaced, or a file of that name is there already: no longer one of its own
                del held['files'][name]
        with contextlib.suppress(OSError):
            (root / old).rmdir()  # Only once it's empty
    held['folder'] = folder
    save_state(root, state)


def pull(url, folder, playlist_id, emit):
    root = Path(os.path.expanduser(folder))
    if not folder or not root.is_dir():
        raise Failure('no_folder', f'{folder or "The folder"} is not there')
    navidrome = Navidrome(url)
    name, folder, want = wanted(navidrome, playlist_id)
    result = {'playlist': name, 'folder': str(root / folder), 'added': 0, 'removed': 0, 'failed': [], 'stopped': False, 'error': ''}
    state = read_state(root)
    held = state.setdefault(playlist_id, {'folder': folder, 'files': {}})
    files = held['files']

    def failed(file, error):
        problem = {'name': file, 'error': error.strerror or str(error) if isinstance(error, OSError) else str(error)}
        result['failed'].append(problem)
        emit({'event': 'failed', **problem})

    unanswered = 0
    try:
        if held['folder'] != folder:
            with unstopped():  # Whole, or its files would be where the list doesn't say
                move(root, state, held, folder)
        missing, stale, recased, unreadable = plan(root, folder, want, files)
        emit({'event': 'start', 'playlist': name, 'folder': result['folder'], 'total': len(missing), 'remove': len(stale)})
        for file, error in unreadable:
            failed(file, error)
        for old, new in recased.items():
            files[new] = dict(files.pop(old), song=want[new])
        if missing:
            (root / folder).mkdir(exist_ok=True)
        for index, file in enumerate(missing, 1):
            emit({'event': 'file', 'index': index, 'total': len(missing), 'name': file})
            target = root / folder / file
            part = target.with_name(file + PART)
            try:
                size = fetch(navidrome, want[file], part)
                with unstopped():
                    if there(target):  # It came while this was on its way: the user's, and it stays
                        continue
                    os.replace(part, target)
                    files[file] = {'song': want[file], 'size': size}
                    try:
                        save_state(root, state)
                    except Failure:  # Not written down, so not left there
                        with contextlib.suppress(OSError):
                            os.unlink(target)
                        raise
                result['added'] += 1
                unanswered = 0
            except Unanswered as error:
                failed(file, error)
                unanswered += 1
                if unanswered == UNANSWERED:
                    result['error'] = 'Navidrome stopped answering'
                    return dict(result, state='unreachable')
            except OSError as error:
                failed(file, error)
                if error.errno in FATAL:
                    result['error'] = FATAL[error.errno]
                    return dict(result, state='folder_error')
            finally:
                with contextlib.suppress(OSError):
                    os.unlink(part)
        for file in stale:
            try:
                with unstopped():
                    path = root / folder / file
                    if there(path) and os.lstat(path).st_size == files[file]['size']:  # Another size: replaced, so the user's now
                        path.unlink()
                        result['removed'] += 1
                    del files[file]
                    save_state(root, state)
            except OSError as error:
                failed(file, error)
        if stale:
            with contextlib.suppress(OSError):
                (root / folder).rmdir()  # Only once it's empty
        if not files and not there(root / folder):
            del state[playlist_id]
        save_state(root, state)
    except KeyboardInterrupt:
        result['stopped'] = True
    except Failure as failure:
        result['error'] = failure.error
        return dict(result, state=failure.state)
    except OSError as error:  # The folder itself can't be made or read
        result['error'] = f'{root / folder}: {error.strerror or error}'
        return dict(result, state='folder_error')
    return dict(result, state='ok')


def status(url, folder):
    root = Path(os.path.expanduser(folder))
    if not folder or not root.is_dir():
        return {'there': False, 'playlists': {}}
    navidrome = Navidrome(url)
    state = read_state(root)

    def look(item):
        try:
            held = state.get(item['id'])
            if not held or not there(root / held['folder']):  # Never downloaded here, or moved away since
                return None
            _, folder, want = wanted(navidrome, item['id'])
            renamed = held['folder'] != folder and not same(root / held['folder'], root / folder)
            missing, stale, _, _ = plan(root, held['folder'], want, held['files'])
            return item['id'], {'folder': held['folder'], 'missing': len(missing), 'stale': len(stale), 'renamed': renamed}
        except OSError:  # A folder the drive can't read says nothing
            return None

    with ThreadPoolExecutor(4) as pool:
        found = pool.map(look, navidrome.call('getPlaylists').get('playlists', {}).get('playlist', []))
        return {'there': True, 'playlists': dict(entry for entry in found if entry)}


def stop(*_):
    raise KeyboardInterrupt


def main(command, url, folder, playlist_id=None):
    def emit(event):
        try:
            print(json.dumps(event, ensure_ascii=False), flush=True)
        except BrokenPipeError:  # The shell has gone: stop as if asked to
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
            raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    empty = {'playlist': '', 'folder': '', 'added': 0, 'removed': 0, 'failed': [], 'stopped': False} if command == 'pull' \
        else {'there': True, 'playlists': {}}
    try:
        answer = {'error': '', **pull(url, folder, playlist_id, emit)} if command == 'pull' else {'state': 'ok', 'error': '', **status(url, folder)}
    except Failure as failure:
        answer = {**empty, 'state': failure.state, 'error': failure.error}
    except KeyboardInterrupt:
        answer = {**empty, 'state': 'ok', 'error': '', 'stopped': True}
    except Exception as error:  # noqa: BLE001 - the shell reads only these lines
        answer = {**empty, 'state': 'unreachable', 'error': f'{type(error).__name__}: {error}'}
    if answer.get('folder') and not os.path.isdir(answer['folder']):  # Nothing to put in it, so not made: where it would be
        answer['folder'] = str(Path(answer['folder']).parent)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)  # Its last line goes out whole
    try:
        emit({'event': 'done', **answer} if command == 'pull' else answer)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    if len(sys.argv) != (5 if sys.argv[1:2] == ['pull'] else 4) or sys.argv[1] not in ('pull', 'status'):
        sys.exit(__doc__)
    main(*sys.argv[1:])
