#!/usr/bin/env python3
"""Stands in for the shell's mpv (services/Music.qml's player): it listens on --input-ipc-server and speaks mpv
0.42's JSON IPC as measured. Each file it starts sends start-file with its playlist entry id, then the playlist
that marks the entry current (each entry {filename, id, current, playing}), then time-pos 0.0; one that ends sends
end-file and time-pos null. A seek sends a seek event, then time-pos at once where it went. Nothing plays and no
time passes by itself: the test-only command ["advance", seconds] makes that much pass at once, as time-pos ticks
of at most 1 s, none while paused. It understands loadfile (replace, append, append-play, insert-next),
playlist-play-index, playlist-next, playlist-prev, playlist-remove <index> (the entry playing removed, the next
starts, or it goes with none), seek <s> absolute, cycle pause, set_property pause, observe_property and quit, and
goes when its playlist ends (--idle=once) or the shell that started it does. A file named "404" is one that can't be
opened: its entry is current for half a second with no time-pos, then end-file says why and the next one starts.
"""
import json
import os
import select
import socket
import sys
import time

path = next(arg.partition('=')[2] for arg in sys.argv if arg.startswith('--input-ipc-server='))
parent = os.getppid()
if os.path.exists(path):
    os.unlink(path)
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(path)
server.listen()
clients = {}  # socket → what it sent of a line so far
observed = {}  # property name → the id it was observed with
playlist = []  # [{'filename', 'id'}]
current = -1
last_id = 0
position = None
paused = False


def send(message):
    data = (json.dumps(message) + '\n').encode()
    for client in list(clients):
        try:
            client.sendall(data)
        except OSError:
            del clients[client]


def value(name):
    if name == 'playlist':
        return [dict(entry, **({'current': True, 'playing': True} if index == current else {})) for index, entry in enumerate(playlist)]
    return {'time-pos': position, 'pause': paused}.get(name)


def changed(name):
    if name in observed:
        send({'event': 'property-change', 'id': observed[name], 'name': name, 'data': value(name)})


def end():
    global position
    if current >= 0:
        send({'event': 'end-file', 'reason': 'stop', 'playlist_entry_id': playlist[current]['id']})
        position = None
        changed('time-pos')


def start(index):
    global current, position
    end()
    current = index
    send({'event': 'start-file', 'playlist_entry_id': playlist[index]['id']})
    changed('playlist')
    if playlist[index]['filename'].endswith('/404'):
        time.sleep(0.5)
        send({'event': 'end-file', 'reason': 'error', 'playlist_entry_id': playlist[index]['id'], 'file_error': 'loading failed'})
        if index + 1 >= len(playlist):
            sys.exit(0)
        return start(index + 1)
    position = 0.0
    changed('time-pos')


def add(filename, at):
    global last_id
    last_id += 1
    playlist.insert(at, {'filename': filename, 'id': last_id})


def run(args):
    global current, paused, position
    name = args[0]
    if name == 'loadfile':
        mode = args[2] if len(args) > 2 else 'replace'
        if mode == 'replace':
            end()
            playlist.clear()
            current = -1
            add(args[1], 0)
            start(0)
        elif mode == 'insert-next':
            add(args[1], current + 1)
            changed('playlist')
        else:  # append, append-play
            add(args[1], len(playlist))
            if mode == 'append-play' and current < 0:
                start(len(playlist) - 1)
            else:
                changed('playlist')
    elif name == 'playlist-play-index':
        start(int(args[1]))
    elif name in ('playlist-next', 'playlist-prev'):
        index = current + (1 if name == 'playlist-next' else -1)
        if 0 <= index < len(playlist):
            start(index)
        elif name == 'playlist-next':
            end()
            sys.exit(0)
    elif name == 'playlist-remove' and 0 <= int(args[1]) < len(playlist):
        index = int(args[1])
        if index == current:
            end()
            del playlist[index]
            current = -1
            if index >= len(playlist):
                sys.exit(0)
            start(index)
        else:
            del playlist[index]
            if index < current:
                current -= 1
            changed('playlist')
    elif name == 'seek' and position is not None:
        send({'event': 'seek'})
        position = float(args[1])
        changed('time-pos')
        send({'event': 'playback-restart'})
    elif name in ('cycle', 'set_property') and args[1] == 'pause':
        paused = not paused if name == 'cycle' else bool(args[2])
        changed('pause')
    elif name == 'observe_property':
        observed[args[2]] = args[1]
        changed(args[2])
    elif name == 'advance':  # The test's own: seconds pass, as mpv's ticks would say them
        left = float(args[1])
        while left > 0 and position is not None and not paused:
            step = min(1.0, left)
            position += step
            left -= step
            changed('time-pos')
    elif name == 'quit':
        sys.exit(0)


try:
    while os.getppid() == parent:  # The shell gone, it goes too
        ready, _, _ = select.select([server, *clients], [], [], 0.5)
        for ready_socket in ready:
            if ready_socket is server:
                clients[server.accept()[0]] = b''
                continue
            data = ready_socket.recv(65536)
            if not data:
                del clients[ready_socket]
                continue
            *lines, clients[ready_socket] = (clients[ready_socket] + data).split(b'\n')
            for line in lines:
                try:
                    command = json.loads(line)['command']
                except (ValueError, KeyError, TypeError):
                    continue
                send({'request_id': 0, 'error': 'success', 'data': None})
                run(command)
finally:
    if os.path.exists(path):
        os.unlink(path)
