#!/usr/bin/env python3
"""Icons are read on the shell's own thread, in isolated, offscreen Quickshell. KDE's icon library, which looks names up
for Qt here, isn't made for two threads at once: an icon read on the image loader's thread while the shell looked up
another crashed it (24 December 2026). So no component that draws an icon may start that thread, and one that loads a
picture does, which shows the check sees it.

Run with: python3 tests/run.py icon_thread
"""
import unittest

from shell_harness import ShellHarnessTest

ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16"/></svg>\n'
READER = 'QQuickPixmapRea'  # Qt's image loader, as Linux cuts a thread's name

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.overview
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harnessRoot
    readonly property string icon: Quickshell.iconPath("ICON_FILE")
    property string step: "icons"

    FloatingWindow {
        visible: true
        implicitWidth: 600
        implicitHeight: 400
        Column {
            IconOrSymbol { icon: "ICON_FILE" }
            NotificationAppIcon { appIcon: "ICON_FILE" }
            NotificationAppIcon { id: notification; image: harnessRoot.icon; appIcon: "ICON_FILE" } // An image that is a theme's icon
            FallbackIconImage { id: tray; implicitSize: 20; preferred: harnessRoot.icon }
            MenuEntry { label: "Open"; image: harnessRoot.icon }
            OverviewWindow {
                id: overview
                windowData: ({ at: [0, 0], size: [400, 300], monitor: 0, "class": "zzstandin-window", xwayland: false })
                monitorData: ({ x: 0, y: 0, reserved: [0, 0, 0, 0], transform: 0, scale: 1 })
                widgetMonitor: ({ id: 0, width: 500, height: 400, transform: 0 })
                scale: 1
                toplevel: null
            }
            Image { id: picture; asynchronous: true }
        }
    }
    Process {
        id: threads
        command: ["sh", "-c", "cat /proc/$PPID/task/*/comm"]
        stdout: StdioCollector {
            onStreamFinished: {
                console.log(`TEST ${harnessRoot.step}: ${text.trim().split("\\n").join(",")}`);
                if (harnessRoot.step === "picture") {
                    console.log("TEST load ok: true");
                    Qt.quit();
                    return;
                }
                harnessRoot.step = "picture";
                picture.source = "file://ICON_FILE";
                again.start();
            }
        }
    }
    Timer {
        interval: 1500
        running: true
        onTriggered: {
            console.log("TEST window has its icon:", overview.iconPath === harnessRoot.icon);
            console.log("TEST tray drawn:", String(tray.source) === harnessRoot.icon);
            threads.running = true;
        }
    }
    Timer {
        id: again
        interval: 500
        onTriggered: threads.running = true
    }
}
'''


class IconThreadTest(ShellHarnessTest):
    def test_icons_are_read_on_the_shells_own_thread(self):
        self.make_home()
        icon = self.home / 'icon.svg'
        icon.write_text(ICON)
        apps = self.home / '.local/share/applications'
        apps.mkdir(parents=True)
        (apps / 'zzstandin-window.desktop').write_text(f'[Desktop Entry]\nType=Application\nName=Zzstandin Window\nExec=true\nIcon={icon}\n')
        self.SHELL = HARNESS.replace('ICON_FILE', str(icon))
        (self.config / 'shell.qml').write_text(self.SHELL)
        shown = self.run_harness()
        self.assertEqual((shown['tray drawn'], shown['window has its icon']), ('true', 'true'))
        self.assertNotIn(READER, shown['icons'])
        self.assertIn(READER, shown['picture'])


if __name__ == '__main__':
    unittest.main()
