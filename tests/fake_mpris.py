#!/usr/bin/env python3
import os
import sys
import dbus, dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

DBusGMainLoop(set_as_default=True)
art = sys.argv[1]
status = sys.argv[2] if len(sys.argv) > 2 else 'Playing'  # 'Paused' to start paused, until something plays it
next_art = sys.argv[3] if len(sys.argv) > 3 else ''  # The next track's cover (a path or a URL), if it has one of its own
track = {
    'mpris:trackid': dbus.ObjectPath('/fake/1'), 'mpris:length': dbus.Int64(245_000_000),
    'xesam:album': 'Hurry Up, We Are Dreaming',
}
if art:
    track.update({'mpris:artUrl': 'file://' + art, 'xesam:title': 'Midnight City', 'xesam:artist': ['M83']})
else:
    track.update({
        'xesam:title': 'The Night Train Across the Milky Way — 銀河鉄道の夜 (Restored Anniversary Live Recording) ✨',
        'xesam:artist': ['Aleksandra Wiśniewska-Kowalczyk and the São Paulo Philharmonic Chamber Ensemble'],
    })
if os.environ.get('FAKE_MPRIS_TITLE'):
    track.update({'xesam:title': os.environ['FAKE_MPRIS_TITLE'], 'xesam:artist': ['Paper Lanterns']})
# How long it takes to do what Play, Pause and Stop ask, in ms (below 0: it never does)
answer_after = int(os.environ.get('FAKE_MPRIS_ANSWER_AFTER', 0))
# Between two songs it stops, with no song at all, for so long, in ms (0: straight on to the next)
song_gap = int(os.environ.get('FAKE_MPRIS_SONG_GAP', 0))
if os.environ.get('FAKE_MPRIS_URL'):  # Where it plays from: the shell's own player's stream, when a test says so
    track['xesam:url'] = os.environ['FAKE_MPRIS_URL']
bus = dbus.SessionBus()
# Its bus name, 'fake' unless a test starts several (a browser beside the music)
name = dbus.service.BusName('org.mpris.MediaPlayer2.' + os.environ.get('FAKE_MPRIS_NAME', 'fake'), bus)
P = 'org.mpris.MediaPlayer2.Player'


class Player(dbus.service.Object):
    props = {
        P: {
            'PlaybackStatus': status, 'Rate': 1.0, 'Volume': 1.0, 'Position': dbus.Int64(83_000_000),
            'MinimumRate': 1.0, 'MaximumRate': 1.0, 'CanGoNext': True, 'CanGoPrevious': True,
            'CanPlay': True, 'CanPause': True, 'CanSeek': True, 'CanControl': True,
            'Metadata': dbus.Dictionary(track, signature='sv'),
        },
        'org.mpris.MediaPlayer2': {'CanQuit': True, 'CanRaise': False, 'HasTrackList': False, 'Identity': 'Fake',
                                   'SupportedUriSchemes': dbus.Array([], signature='s'),
                                   'SupportedMimeTypes': dbus.Array([], signature='s')},
    }

    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='s', out_signature='a{sv}')
    def GetAll(self, iface):
        return self.props.get(iface, {})

    # After a track change the position is answered late, as a slow player does: a shell asking for it meanwhile
    # still has the last track's.
    answer_late = False

    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='ss', out_signature='v',
                         async_callbacks=('reply', 'error'))
    def Get(self, iface, prop, reply, error):
        value = self.props[iface][prop]
        if prop == 'Position' and self.answer_late:
            self.answer_late = False
            GLib.timeout_add(400, lambda: reply(value) and False)
        else:
            reply(value)

    @dbus.service.signal('org.freedesktop.DBus.Properties', signature='sa{sv}as')
    def PropertiesChanged(self, iface, changed, invalidated): pass

    def set_status(self, value):
        self.props[P]['PlaybackStatus'] = value
        self.PropertiesChanged(P, {'PlaybackStatus': value}, dbus.Array([], signature='s'))

    def answer(self, value):
        if answer_after > 0:
            GLib.timeout_add(answer_after, lambda: self.set_status(value) and False)
        elif answer_after == 0:
            self.set_status(value)

    @dbus.service.method(P)
    def PlayPause(self):
        self.answer('Paused' if self.props[P]['PlaybackStatus'] == 'Playing' else 'Playing')

    @dbus.service.method(P)
    def Play(self):
        self.answer('Playing')

    @dbus.service.method(P)
    def Pause(self):
        self.answer('Paused')

    @dbus.service.method('org.mpris.MediaPlayer2')
    def Quit(self):
        loop.quit()

    @dbus.service.method(P)
    def Stop(self):
        self.answer('Stopped')

    @dbus.service.method(P)
    def Next(self):
        if song_gap > 0:
            self.set_status('Stopped')
            self.PropertiesChanged(P, {'Metadata': dbus.Dictionary({}, signature='sv')}, dbus.Array([], signature='s'))
            GLib.timeout_add(song_gap, lambda: self.next_song() or self.set_status('Playing') and False)
        else:
            self.next_song()

    def next_song(self):
        metadata = dbus.Dictionary(dict(self.props[P]['Metadata'], **{
            'mpris:trackid': dbus.ObjectPath('/fake/2'), 'xesam:title': 'Wait',
            **({'mpris:artUrl': next_art if next_art.startswith('http') else 'file://' + next_art} if next_art else {})}), signature='sv')
        self.props[P]['Metadata'] = metadata
        self.props[P]['Position'] = dbus.Int64(0)
        self.answer_late = True
        # As mpv does, the new title comes first, and its length a moment later (here after the position).
        untimed = dbus.Dictionary({key: value for key, value in metadata.items() if key != 'mpris:length'}, signature='sv')
        self.PropertiesChanged(P, {'Metadata': untimed}, dbus.Array([], signature='s'))
        GLib.timeout_add(600, lambda: self.PropertiesChanged(P, {'Metadata': metadata}, dbus.Array([], signature='s')) and False)

    @dbus.service.method(P)
    def Previous(self): pass


Player(bus, '/org/mpris/MediaPlayer2')
loop = GLib.MainLoop()
loop.run()
