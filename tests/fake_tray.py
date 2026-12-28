#!/usr/bin/env python3
"""Tray items (StatusNotifierItem) with their menus (com.canonical.dbusmenu) on the session bus, for a shell that hosts
the tray. Run as: fake_tray.py ITEMS.json LOG. Each item: {"id", "title", "icon" (a theme name or a file, "" for
none), "pixmap" (true: a picture of its own, drawn from bytes), "tooltip", "menu": [{"label", "icon", "data" (true: a
picture of its own), "separator", "menu" (a submenu's own entries)}], "slow" (how long its menu takes to answer, in
seconds)}. LOG gets a line per call an item or its menu received: "activate ID",
"clicked ID LABEL"."""
import json
import struct
import sys
import zlib

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

ITEM = 'org.kde.StatusNotifierItem'
MENU = 'com.canonical.dbusmenu'
WATCHER = 'org.kde.StatusNotifierWatcher'
SIDE = 16
TEAL = (0x1d, 0x9e, 0x8f)


def png():
    """A teal square, as an app's own menu picture"""
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\x00' + bytes(TEAL) * SIDE for _ in range(SIDE))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', SIDE, SIDE, 8, 2, 0, 0, 0)) \
        + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')


class Menu(dbus.service.Object):
    def __init__(self, bus, path, item, log):
        super().__init__(bus, path)
        self.item, self.log = item, log

    # A submenu's entries are numbered from a hundred times its own number
    def entries(self, parent):
        spec = self.item if parent == 0 else self.spec(parent)
        return [self.entry(parent * 100 + at + 1, entry) for at, entry in enumerate(spec.get('menu', []))]

    def spec(self, at):
        parent = self.item if at < 100 else self.spec(at // 100)
        return parent['menu'][at % 100 - 1]

    def entry(self, at, spec):
        props = {'type': 'separator'} if spec.get('separator') else {'label': spec['label']}
        if spec.get('icon'):
            props['icon-name'] = spec['icon']
        if spec.get('data'):
            props['icon-data'] = dbus.ByteArray(png())
        if spec.get('menu'):
            props['children-display'] = 'submenu'
        return dbus.Struct((dbus.Int32(at), dbus.Dictionary(props, signature='sv'), dbus.Array(self.entries(at), signature='v')),
                           signature='ia{sv}av')

    @dbus.service.method(MENU, in_signature='iias', out_signature='u(ia{sv}av)', async_callbacks=('answer', 'fail'))
    def GetLayout(self, parent, depth, names, answer, fail):
        root = dbus.Struct((dbus.Int32(parent), dbus.Dictionary({'children-display': 'submenu'}, signature='sv'),
                            dbus.Array(self.entries(parent), signature='v')), signature='ia{sv}av')
        GLib.timeout_add(int(self.item.get('slow', 0) * 1000), lambda: answer(dbus.UInt32(1), root))  # Once: it gives None

    @dbus.service.method(MENU, in_signature='i', out_signature='b')
    def AboutToShow(self, at):
        return False

    @dbus.service.method(MENU, in_signature='isvu', out_signature='')
    def Event(self, at, event, data, timestamp):
        if event == 'clicked':
            self.log(f"clicked {self.item['id']} {self.spec(at)['label']}")

    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='ss', out_signature='v')
    def Get(self, iface, name):
        return self.GetAll(iface)[name]

    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='s', out_signature='a{sv}')
    def GetAll(self, iface):
        return {'Version': dbus.UInt32(3), 'Status': 'normal', 'TextDirection': 'ltr',
                'IconThemePath': dbus.Array([], signature='s')}


class Item(dbus.service.Object):
    def __init__(self, bus, path, item, log):
        super().__init__(bus, path)
        self.item, self.log = item, log
        self.menu = Menu(bus, path + '/menu', item, log) if item.get('menu') else None
        pixmaps = [(SIDE, SIDE, dbus.ByteArray(bytes((0xff, *TEAL)) * SIDE * SIDE))] if item.get('pixmap') else []
        none = dbus.Array([], signature='(iiay)')
        self.props = {
            'Category': 'ApplicationStatus', 'Id': item['id'], 'Title': item.get('title', ''), 'Status': 'Active',
            'WindowId': dbus.UInt32(0), 'IconName': item.get('icon', ''), 'IconThemePath': '',
            'IconPixmap': dbus.Array(pixmaps, signature='(iiay)'), 'OverlayIconName': '', 'OverlayIconPixmap': none,
            'AttentionIconName': '', 'AttentionIconPixmap': none, 'AttentionMovieName': '',
            'ToolTip': dbus.Struct(('', none, item.get('tooltip', ''), ''), signature='sa(iiay)ss'),
            'ItemIsMenu': False, 'Menu': dbus.ObjectPath(path + '/menu' if self.menu else '/NO_DBUSMENU'),
        }

    @dbus.service.method(ITEM, in_signature='ii', out_signature='')
    def Activate(self, x, y):
        self.log(f"activate {self.item['id']}")

    @dbus.service.method(ITEM, in_signature='ii', out_signature='')
    def SecondaryActivate(self, x, y):
        self.log(f"secondary {self.item['id']}")

    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='ss', out_signature='v')
    def Get(self, iface, name):
        return self.props[name]

    @dbus.service.method('org.freedesktop.DBus.Properties', in_signature='s', out_signature='a{sv}')
    def GetAll(self, iface):
        return self.props if iface == ITEM else {}


def main():
    items, log_path = json.loads(open(sys.argv[1]).read()), sys.argv[2]

    def log(line):
        with open(log_path, 'a') as file:
            file.write(line + '\n')

    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    paths = [f'/Item{at}' for at in range(len(items))]
    served = [Item(bus, path, item, log) for path, item in zip(paths, items)]  # Kept: an object unreferenced is gone

    def register(owner):
        if not owner:
            return
        watcher = dbus.Interface(bus.get_object(WATCHER, '/StatusNotifierWatcher'), WATCHER)
        for path in paths:
            watcher.RegisterStatusNotifierItem(path)
        log('registered')

    # The shell hosts the watcher, and starts after this: each time one comes, the items register with it
    bus.watch_name_owner(WATCHER, register)
    GLib.MainLoop().run()
    del served


if __name__ == '__main__':
    main()
