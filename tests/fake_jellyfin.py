"""A stand-in Jellyfin for the tests that search it or play from it: a few invented films and a series, its Quick Connect,
and the one session its player has, as Jellyfin 10.11 answers them. `Jellyfin()` is a handler for bar_fakes.JsonServer. Two
stand-ins for its player, jellyfin-mpv-shim, go with it: PLAYER, which only says it is there, and WINDOWED, which shows what
it is told in a window as the real one does."""
import json
import urllib.parse

KEY, TOKEN = 'jellyfin-test-key', 'player-test-token'
FILM, EPISODE, SHOW, EMPTY = 'film', 'ep2', 'show', 'empty'
ITEMS = {FILM: {'Id': FILM, 'Type': 'Movie', 'Name': 'Night Train', 'ProductionYear': 1977, 'UserData': {'PlaybackPositionTicks': 420}},
         'film2': {'Id': 'film2', 'Type': 'Movie', 'Name': 'Slow Signal', 'ProductionYear': 2011},
         EPISODE: {'Id': EPISODE, 'Type': 'Episode', 'Name': 'Two', 'SeriesId': SHOW, 'SeriesName': 'Nightly Show', 'SeasonId': 's1', 'ParentIndexNumber': 1,
                   'IndexNumber': 2, 'UserData': {'PlaybackPositionTicks': 0}},
         SHOW: {'Id': SHOW, 'Type': 'Series', 'Name': 'Nightly Show', 'ProductionYear': 2020}, EMPTY: {'Id': EMPTY, 'Type': 'Series', 'Name': 'Empty'}}

PLAYER = '''#!{python}
import json, os, sys, time, urllib.request
folder = sys.argv[sys.argv.index('--config') + 1]
open('{home}/started', 'a').write(str(os.getpid()) + '\\n')
if '{breaks}' == 'stops':
    sys.exit(1)
if '{breaks}' == 'hangs':
    time.sleep(60)
if '{breaks}' == 'late':
    time.sleep(1.5)
login, settings = json.load(open(folder + '/cred.json'))[0], json.load(open(folder + '/conf.json'))
urllib.request.urlopen(urllib.request.Request(login['address'] + '/hello?token=' + login['AccessToken'] + '&device=' + settings['client_uuid'], method='POST'))
time.sleep(60)
'''
# One window for all it plays, slow to open and named as the real one's. Closed, it opens again for the next thing
WINDOWED = '''#!/usr/bin/env python3
import json, socket, subprocess, sys, time, urllib.request
folder = sys.argv[sys.argv.index('--config') + 1]
login, settings = json.load(open(folder + '/cred.json'))[0], json.load(open(folder + '/conf.json'))
def ask(path, method='GET'):
    return json.loads(urllib.request.urlopen(urllib.request.Request(login['address'] + path, method=method)).read())
ask('/hello?token=' + login['AccessToken'] + '&device=' + settings['client_uuid'], 'POST')
window, seen = None, 0
while True:
    time.sleep(0.1)
    plays, title = ask('/told')
    if plays == seen:
        continue
    seen = plays
    if window and window.poll() is None:
        with socket.socket(socket.AF_UNIX) as mpv:
            mpv.connect(folder + '/window.sock')
            mpv.sendall(json.dumps({'command': ['set_property', 'title', title]}).encode() + b'\\n')
            mpv.recv(100)
    else:
        time.sleep(1.5)
        window = subprocess.Popen(['mpv', '--no-config', '--vo=wlshm', '--idle=yes', '--force-window=yes', '--input-ipc-server=' + folder + '/window.sock',
                                   '--wayland-app-id=com.github.iwalton3.jellyfin-mpv-shim', '--title=' + title])
'''


def window_title(item):
    name = (f'{item["SeriesName"]} - s{item["ParentIndexNumber"]}e{item["IndexNumber"]:02} - {item["Name"]}' if item['Type'] == 'Episode'
            else f'{item["Name"]} ({item["ProductionYear"]})')
    return f'{name} - Jellyfin MPV Shim'


class Jellyfin:
    def __init__(self, items=ITEMS):
        self.items = items
        self.quick_connect, self.refuse, self.plays = True, False, True
        self.approved, self.session, self.commands = None, None, []
        self.on_play = None  # Once, in place of playing

    def __call__(self, method, path, headers, body):
        url = urllib.parse.urlsplit(path)
        query = dict(urllib.parse.parse_qsl(url.query))
        login = headers.get('Authorization', '')
        if url.path == '/QuickConnect/Initiate':
            return 200, {'Code': '123456', 'Secret': 'quick'}
        if url.path == '/Users/AuthenticateWithQuickConnect':
            if self.approved != ('123456', 'admin') or json.loads(body) != {'Secret': 'quick'}:
                return 401, None
            return 200, {'AccessToken': TOKEN, 'ServerId': 'server-1', 'User': {'Id': 'admin', 'Name': 'User'}}
        if url.path == '/hello':
            self.session = {'Id': 'session', 'DeviceId': query['device'], 'SupportsRemoteControl': query['token'] == TOKEN}
            return 200, None
        if url.path == '/told':  # WINDOWED's: how many times it was told to play, and the window's title for the last
            return 200, [len(self.commands), window_title(self.items[self.commands[-1][1]]) if self.commands else '']
        if self.refuse or f'Token="{KEY}"' not in login:
            return 401, None
        if url.path == '/Users':
            return 200, [{'Id': 'admin', 'Policy': {'IsAdministrator': True}}]
        if url.path == '/QuickConnect/Enabled':
            return 200, self.quick_connect
        if url.path == '/QuickConnect/Authorize':
            self.approved = (query['code'], query['userId'])
            return 200, True
        if url.path == '/Sessions':
            return 200, [self.session] if self.session and query['deviceId'] == self.session['DeviceId'] else []
        if url.path == '/Sessions/session/Playing':
            self.commands.append((query['playCommand'], query['itemIds'], query['startPositionTicks']))
            leaving, self.on_play = self.on_play, None
            if leaving:
                leaving()
            elif self.plays:
                self.session = {**self.session, 'NowPlayingItem': self.items[query['itemIds']]}
            return 204, None
        if url.path == '/Shows/NextUp':
            return 200, {'Items': [self.items[EPISODE]] if query['seriesId'] == SHOW else []}
        if url.path.startswith('/Shows/'):
            return 200, {'Items': []}
        if url.path == '/Items':
            found = [item for item in self.items.values() if item['Type'] in query['IncludeItemTypes'] and query['searchTerm'].lower() in item['Name'].lower()]
            return 200, {'Items': found[:int(query['Limit'])], 'TotalRecordCount': len(found)}
        return (200, self.items[url.path.split('/')[2]]) if url.path.split('/')[2] in self.items else (404, None)
