#!/usr/bin/env python3
"""Plays a film, a series or an episode of Jellyfin in a window of its own, with jellyfin-mpv-shim (mpv).

    jellyfin_player.py <Jellyfin URL> <item id> [--unless-playing]

Prints one JSON object once Jellyfin says it's playing, {"state": "ok"}, or why it isn't, with an "error" that is safe
to show: homeserver.py's states, "not_installed" (no player on this machine), "no_login" (Jellyfin's Quick Connect is
off, so the player can't log in), "gone" (Jellyfin has no such item), "overtaken" (something else was asked for since,
which is nothing to tell the user) or "failed" (the player stopped or never played it), and then it exits with 1. It
starts where it was left, and a series at its next episode. With --unless-playing it leaves the player alone if that
plays the item, or an episode of the series, already. What the player was last told to play is kept beside its login in
"playing", {"item", "title", "series", "year", "plays"}, an episode as its series and "plays" once it does: a layout of
windows (hyprlayout.py) tells by it what the player's window has.

The player is a Jellyfin client like the web one: Jellyfin tells it what to play, and it alone reports the progress and
the watched marks. It starts with the first thing played and leaves IDLE seconds after the last one ends (starting takes
about two seconds, and waiting it holds some 80 MB). It's for playing only: its folder is no place for its downloads.

It logs in through Quick Connect, approved here with the shell's own key, so nobody types a password. Its folder, with
the login it gets, lives in $XDG_RUNTIME_DIR: in memory, for this user alone, never on the disk. Only its settings (the
ones changed in its own menu) are kept, in ~/.local/state/quickshell/user/jellyfin-player.json.
"""
import contextlib
import fcntl
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.parse
import uuid
from pathlib import Path

import library
from homeserver import Failure, request

PLAYER = 'jellyfin-mpv-shim'
IDLE = 60
WAIT = 20  # Seconds the player has to start, and then to play: a server's disk may be asleep


def device():
    """The same player each time, so Jellyfin lists one and drops its last login with each new one."""
    try:
        machine = Path('/etc/machine-id').read_text().strip()
    except OSError:  # A container has none
        machine = socket.gethostname()
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, machine + PLAYER))


def login(server):
    """What the player's cred.json holds, from a Quick Connect code asked for as the player and approved by the shell."""
    headers = {'Content-Type': 'application/json', 'Authorization': 'MediaBrowser Client="Jellyfin MPV Shim", '
               f'Device="{socket.gethostname()}", DeviceId="{device()}", Version="1"'}
    if not server.get('/QuickConnect/Enabled'):
        raise Failure('no_login', 'Quick Connect is off in Jellyfin')
    asked = request(server.base + '/QuickConnect/Initiate', headers, b'')
    server.send('POST', f'/QuickConnect/Authorize?code={asked["Code"]}&userId={server.user}')
    found = request(server.base + '/Users/AuthenticateWithQuickConnect', headers,
                    json.dumps({'Secret': asked['Secret']}).encode())
    return [{'uuid': str(uuid.uuid4()), 'address': server.base, 'ManualAddress': server.base, 'LastConnectionMode': 2,
             'Id': found['ServerId'], 'Name': 'Jellyfin', 'username': found['User']['Name'], 'UserId': found['User']['Id'],
             'AccessToken': found['AccessToken'], 'DateLastAccessed': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}]


def start(server, folder):
    """The player's process, or None when it already runs: it holds the folder's lock, with its pid, for as long as it does."""
    lock = os.open(folder / 'running', os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(lock)
        return None
    kept = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local/state') / 'quickshell/user/jellyfin-player.json'
    kept.parent.mkdir(parents=True, exist_ok=True)
    try:
        settings = json.loads(kept.read_text())
    except (OSError, ValueError):
        settings = {}
    settings |= {
        'client_uuid': device(), 'player_name': socket.gethostname(), 'check_updates': False,
        'enable_gui': True, 'start_minimized': True, 'allow_background': True,  # Its controls, and no window until it plays
        'remote_kbps': 2147483,  # Never transcoded for a slow network: 10 Mbps by default, below many films
        'idle_cmd': f'cp {shlex.quote(str(folder / "conf.json"))} {shlex.quote(str(kept))}; kill $PPID', 'idle_cmd_delay': IDLE}
    for old in folder.glob('users.json*'):
        old.unlink()  # Its last login: with it there, the player wouldn't read the new one
    (folder / 'cred.json').write_text(json.dumps(login(server)))
    (folder / 'conf.json').write_text(json.dumps(settings))
    # Vulkan, mpv's own choice, takes some 4 s more to open its first window on an NVIDIA card
    (folder / 'mpv.conf').write_text('gpu-api=opengl\nhwdec=auto-safe\n')
    with open(folder / 'output.txt', 'w') as output:
        player = subprocess.Popen([PLAYER, '--config', str(folder)], stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                                  start_new_session=True, pass_fds=(lock,))
    os.truncate(lock, 0)
    os.write(lock, str(player.pid).encode())
    os.close(lock)
    return player


def session(server):
    """The player's session, once Jellyfin can tell it what to play."""
    return next((found for found in server.get(f'/Sessions?deviceId={device()}') if found.get('SupportsRemoteControl')), None)


def note(folder, item, plays):
    (folder / 'playing').write_text(json.dumps({
        'item': item.get('SeriesId') or item['Id'], 'title': item.get('SeriesName') or item['Name'], 'series': item['Type'] != 'Movie',
        'year': item.get('ProductionYear') if item['Type'] == 'Movie' else None, 'plays': plays}))


def waited_for(folder, now):
    """Whether the player was told to play something other than what it has (`now`), which is then about to go. What it was told
    can have come with nobody left to note it."""
    try:
        told = json.loads((folder / 'playing').read_text())
        return not told['plays'] and told['item'] not in (now.get('Id'), now.get('SeriesId'))
    except (OSError, ValueError, KeyError):
        return False


@contextlib.contextmanager
def turn(folder, made):
    """The player, for one request at a time: the last one made (`made`: when), of those with something to play. An
    earlier one is overtaken, so it can't tell the player anything or stop it any more."""
    with open(folder / 'asked', 'a+') as asked:
        fcntl.flock(asked, fcntl.LOCK_EX)
        asked.seek(0)
        if int(asked.read() or 0) > made:
            raise Failure('overtaken', 'something else was asked for since')
        asked.truncate(0)
        asked.write(str(made))
        asked.flush()
        yield


def play(base, item_id, unless_playing=False):
    made = time.monotonic_ns()
    if not shutil.which(PLAYER):
        raise Failure('not_installed', f'{PLAYER} is not installed')
    server = library.Jellyfin(base)
    try:
        item = server.get(f'/Items/{urllib.parse.quote(item_id)}?userId={server.user}')
    except Failure as failure:
        raise Failure('gone', "it isn't in Jellyfin any more") if failure.code == 404 else failure
    asked = item['Id']
    if item['Type'] == 'Series':  # The episode its page in the shell calls next
        item = server.get(f'/Items/{library.item(base, item["Id"])["item"]["itemId"]}?userId={server.user}')
        if item['Type'] == 'Series':
            raise Failure('failed', 'it has no episodes')

    folder = Path(os.environ['XDG_RUNTIME_DIR']) / PLAYER
    folder.mkdir(mode=0o700, exist_ok=True)
    with turn(folder, made):
        now = (session(server) or {}).get('NowPlayingItem') or {} if unless_playing else {}
        if asked in (now.get('Id'), now.get('SeriesId')) and not waited_for(folder, now):
            return note(folder, item, True)

    left = (item.get('UserData') or {}).get('PlaybackPositionTicks') or 0
    player, sent, had, until = None, False, None, time.monotonic() + WAIT
    while True:
        with turn(folder, made):
            # Asked until it starts one, as one that was just leaving, maybe with the command sent to it, frees the lock
            fresh = None if player else start(server, folder)
            if fresh:
                player, sent, until = fresh, False, time.monotonic() + WAIT
            if player and player.poll() is not None:
                raise Failure('failed', "the player didn't start")
            found = session(server)
            plays = ((found or {}).get('NowPlayingItem') or {}).get('Id')
            if found and not sent:
                server.send('POST', f'/Sessions/{found["Id"]}/Playing?playCommand=PlayNow&itemIds={item["Id"]}&startPositionTicks={left}')
                note(folder, item, False)
                sent, had, until = True, plays, time.monotonic() + WAIT
            elif found and plays == item['Id']:
                return note(folder, item, True)
            if time.monotonic() > until:
                if not sent or plays in (None, had):  # Not if it was told by someone else, as from Jellyfin's own page
                    # Gone, so the next Play starts another: it leaves by itself only after it has played something
                    os.kill(int((folder / 'running').read_text()), signal.SIGTERM)
                raise Failure('failed', "the player didn't play it" if sent else "the player didn't start")
        time.sleep(0.05)


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4) or sys.argv[3:] not in ([], ['--unless-playing']):
        sys.exit(__doc__)
    try:
        play(sys.argv[1], sys.argv[2], len(sys.argv) == 4)
        print(json.dumps({'state': 'ok', 'error': ''}))
    except Failure as failure:
        print(json.dumps({'state': failure.state, 'error': failure.error}))
        sys.exit(1)
