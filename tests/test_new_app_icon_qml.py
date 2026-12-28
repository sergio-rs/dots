#!/usr/bin/env python3
"""An app installed while the shell runs gets its icon wherever one is already shown for it, such as a pinned dock button,
in isolated, offscreen Quickshell: the icon theme, which remembers an icon it didn't find, is told to look again, and what
AppSearch gives is read again. Nothing is told as the shell starts, nor when an app's entry only changes.
Run with: python3 tests/run.py new_app_icon
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shell_harness import ShellHarnessTest

KDE = any(Path(path, 'plugins/platformthemes/KDEPlasmaPlatformTheme6.so').is_file() for path in ('/usr/lib/qt6', '/usr/lib64/qt6'))
ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16"/></svg>\n'
ENTRY = '[Desktop Entry]\nType=Application\nName={name}\nExec=true\nIcon={icon}\n'

HARNESS = '''//@ pragma UseQApplication
import qs.modules.common
import qs.services
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: root
    readonly property var pinned: AppSearch.forWindow("zzlater")
    // By its icon's name alone: `pinned` is also looked up again whenever the entries are read, as they can be meanwhile
    readonly property string named: AppSearch.iconPath("zzlater")
    property string iconBefore: "none"
    readonly property int read: AppSearch.iconsRead
    function install(id, icon) { Quickshell.execDetached(["sh", "-c", 'cd "$HOME/.local/share"; [ -z "$2" ] || cp "$HOME/icon.svg" "icons/hicolor/scalable/apps/$2.svg"; cp "$HOME/$1.desktop" applications/', "sh", id, icon]); }
    property int step: 0
    property int waited: 0
    readonly property var steps: [
        // An app whose entry changes: no new one
        [() => AppSearch.list.some(entry => entry.id === "zzfirst"), () => root.install("zzfirst", "")],
        [() => AppSearch.list.some(entry => entry.name === "Zzfirst again"), () => { root.waited = 0; }],
        [() => root.waited > 45, () => { // Longer than an installed app's icons are waited for
            console.log("TEST before: " + root.read);
            root.install("zzlater", "zzlater");
        }],
        [() => root.pinned.entry !== null, () => { root.iconBefore = root.pinned.icon; }],
        [() => root.read > 0, () => {
            console.log("TEST icons: " + JSON.stringify([root.iconBefore, root.pinned.icon]));
            console.log("TEST named: " + JSON.stringify(root.named));
            console.log("TEST load ok: true");
            Qt.quit();
        }]
    ]
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            root.waited++;
            const [ready, act] = root.steps[root.step];
            if (!ready())
                return;
            root.step++;
            act();
        }
    }
}
'''


class NewAppIconTest(ShellHarnessTest):
    SHELL = HARNESS
    COMMAND_PREFIX = ('dbus-run-session', '--')

    def run_once(self):
        data, bin_dir = self.home / '.local/share', self.home / 'bin'
        for folder in (data / 'applications', data / 'icons/hicolor/scalable/apps', bin_dir):
            folder.mkdir(parents=True)
        (data / 'icons/hicolor/index.theme').write_text(
            '[Icon Theme]\nName=Hicolor\nDirectories=scalable/apps\n[scalable/apps]\nSize=16\nMinSize=8\nMaxSize=512\nType=Scalable\n')
        (self.home / 'icon.svg').write_text(ICON)
        (data / 'applications/zzfirst.desktop').write_text(ENTRY.format(name='Zzfirst', icon='zzfirst'))
        (self.home / 'zzfirst.desktop').write_text(ENTRY.format(name='Zzfirst again', icon='zzfirst'))
        (self.home / 'zzlater.desktop').write_text(ENTRY.format(name='Zzlater', icon='zzlater'))
        told = tempfile.TemporaryDirectory(prefix='new-app-icon-')  # Not in the HOME: a file there has the entries read again
        self.addCleanup(told.cleanup)
        (bin_dir / 'dbus-send').write_text(f'#!/bin/sh\necho "$@" >> {told.name}/told\nexec /usr/bin/dbus-send "$@"\n')
        (bin_dir / 'dbus-send').chmod(0o755)
        with patch.dict(os.environ, PATH=f'{bin_dir}:{os.environ["PATH"]}', QT_QPA_PLATFORMTHEME='kde', DBUS_SESSION_BUS_ADDRESS=''):
            values = self.run_harness()
        self.before = values['before']
        self.icons, self.named = json.loads(values['icons']), json.loads(values['named'])
        self.told = Path(told.name, 'told').read_text().splitlines()

    def test_the_icon_theme_is_told_once_for_the_new_app_alone(self):
        self.assertEqual(self.before, '0')
        self.assertEqual(self.told, ['--session --type=signal /KIconLoader org.kde.KIconLoader.iconChanged int32:0'])

    @unittest.skipUnless(KDE, "needs KDE's icon theme engine (plasma-integration), as the shell runs with")
    def test_the_icon_appears(self):
        self.assertEqual(self.icons, ['', 'image://icon/zzlater'])
        self.assertEqual(self.named, 'image://icon/zzlater')


if __name__ == '__main__':
    unittest.main()
