#!/usr/bin/env python3
"""end-4's dialogs, toolbars, tabs and progress indicators, on the fork's tokens, in isolated, offscreen Quickshell
(tests/shell_harness.py): each loads in its states (a tab chosen and not, a rail expanded and collapsed, a bar wavy
and flat, a ring filled), a window dialog fades in at its size (at once when `instant`) and stays drawn through its fade out, and turns round
when asked back on its way out, and the right sidebar's Wi-Fi page shows M3's indeterminate bar under its top bar while it scans. How they look is by eye.
Run with: python3 tests/run.py dialogs_toolbars_tabs
"""
import json
import unittest

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight.wifiNetworks
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})

    function find(item, test) {
        for (const child of item.children) {
            if (test(child))
                return child;
            const found = harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    function wifiParts() {
        const bar = harness.find(wifi, c => c.indeterminate === true);
        return { bar: bar !== null && bar.visible };
    }

    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 900
        Item {
            id: dialogs
            width: 400
            height: 650
            WindowDialog {
                id: dialog
                anchors.fill: parent
                WindowDialogTitle { text: "Title" }
                WindowDialogSeparator {}
                WindowDialogParagraph { Layout.fillWidth: true; text: "Body" }
                WindowDialogSectionHeader { text: "Section" }
                WindowDialogSlider { Layout.fillWidth: true; text: "Slider"; value: 0.5 }
                WindowDialogButtonRow { PopupButton { variant: "filled"; label: "Done" } }
            }
            WifiPage {
                id: wifi
                anchors.fill: parent
            }
        }
        ColumnLayout {
            y: 650
            width: 500
            SecondaryTabBar {
                id: tabs
                currentIndex: 1
                SecondaryTabButton { buttonText: "One"; buttonIcon: "list" }
                SecondaryTabButton { buttonText: "Two"; buttonIcon: "done"; buttonCount: 3 }
            }
            Toolbar {
                ToolbarTabBar {
                    tabButtonList: [{ name: "Read", icon: "book" }, { name: "Watch", icon: "movie" }]
                    currentIndex: 1
                }
            }
            RowLayout {
                NavigationRail {
                    id: rail
                    NavigationRailExpandButton {}
                    NavigationRailTabArray {
                        currentIndex: 0
                        expanded: rail.expanded
                        NavigationRailButton { buttonIcon: "home"; buttonText: "Home"; expanded: rail.expanded; toggled: true }
                        NavigationRailButton { buttonIcon: "settings"; buttonText: "Settings"; expanded: rail.expanded; toggled: false; showToggledHighlight: false }
                    }
                }
                NoticeBox { text: "Notice"; RippleButton { buttonText: "Act" } }
                StyledProgressBar { value: 0.4 }
                StyledProgressBar { value: 0.6; wavy: true }
                CircularProgress { value: 0.3 }
                CircularProgress { value: 0.7; fill: true }
                MaterialLoadingIndicator { implicitSize: 40 }
            }
        }
    }

    StepTimer {
        id: steps
        property int step: 0
        interval: 400
        running: Config.ready && ForkConfig.ready
        onFired: {
            switch (step++) {
            case 0: {
                Network.wifiScanning = true;
                dialog.show = true;
                const card = harness.find(dialog, c => c.drawn !== undefined);
                harness.seen.opening = { opacity: card.opacity, scale: card.scale };
                break;
            }
            case 1: {
                const card = harness.find(dialog, c => c.drawn !== undefined);
                harness.seen.shown = { visible: dialog.visible, opacity: card.opacity, scale: card.scale };
                harness.seen.scanning = harness.wifiParts();
                Network.wifiScanning = false;
                rail.expanded = false;
                tabs.currentIndex = 0;
                dialog.show = false;
                harness.seen.leaving = { visible: dialog.visible };
                break;
            }
            case 2:
                harness.seen.gone = { visible: dialog.visible };
                harness.seen.scanned = harness.wifiParts();
                dialog.show = true;
                break;
            case 3:
                dialog.show = false;
                break;
            case 4: {
                // From a key, while it is away: there and gone in the same tick
                const card = harness.find(dialog, c => c.drawn !== undefined);
                harness.seen.awayBefore = { visible: dialog.visible };
                dialog.instant = true;
                dialog.show = true;
                harness.seen.atOnce = { visible: dialog.visible, opacity: card.opacity, scrim: dialog.color.a > 0.3 };
                dialog.show = false;
                harness.seen.goneAtOnce = { visible: dialog.visible };
                dialog.instant = false;
                break;
            }
            case 5: {
                dialog.show = true;
                break;
            }
            case 6: {
                const card = harness.find(dialog, c => c.drawn !== undefined);
                turn.card = card;
                dialog.show = false;
                Qt.callLater(() => { dialog.show = true; turn.start(); });
                break;
            }
            default:
                break;
            }
        }
    }
    // Asked back as its fade out starts: it turns round from where it is (near 1) rather than starting again from
    // nothing, and is never hidden on the way. 60 ms in, a restart from 0 would still be far below 1.
    Connections {
        target: dialog
        function onVisibleChanged() { if (!dialog.visible && turn.card) harness.seen.hiddenOnTheWay = true; }
    }
    Timer {
        id: turn
        property var card
        interval: 60
        onTriggered: {
            harness.seen.turned = { after: card.opacity, hidden: harness.seen.hiddenOnTheWay === true };
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

NETWORK_STUB = '''pragma Singleton
import QtQuick
import Quickshell
import qs.services.network
Singleton {
    property bool wifiScanning: false
    property bool ethernet: false
    property var wifiConnectTarget: null
    readonly property WifiAccessPoint home: WifiAccessPoint {
        lastIpcObject: ({ ssid: "Home", bssid: "00:11:22:33:44:55", strength: 70, frequency: 5180, active: true, security: "WPA2" })
    }
    readonly property list<var> friendlyWifiNetworks: [home]
    readonly property bool wifiEnabled: true
    readonly property WifiAccessPoint active: home
    function enableWifi(enabled) {}
    function connectToWifiNetwork(network) {}
    function changePassword(network, password) {}
    function openPublicWifiPortal() {}
}
'''


class DialogsToolbarsTabsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.install_network()
        self.seen = json.loads(self.run_harness()['seen'])

    def install_network(self):
        services = self.config / 'services'
        (services / 'network').mkdir(exist_ok=True)
        (services / 'network/WifiAccessPoint.qml').write_text((SOURCE / 'services/network/WifiAccessPoint.qml').read_text())
        (services / 'Network.qml').write_text(NETWORK_STUB)

    # The Pixel's dialog fades in where it is, at its size: no growth from smaller
    def test_a_dialog_fades_in_at_its_size(self):
        self.assertEqual(self.seen['opening'], {'opacity': 0, 'scale': 1})
        self.assertEqual(self.seen['shown'], {'visible': True, 'opacity': 1, 'scale': 1})  # Never grown into

    # What a key opens is there at once, and Escape takes it away at once
    def test_a_dialog_opened_from_a_key_shows_and_goes_at_once(self):
        self.assertEqual(self.seen['awayBefore'], {'visible': False})
        self.assertEqual(self.seen['atOnce'], {'visible': True, 'opacity': 1, 'scrim': True})
        self.assertEqual(self.seen['goneAtOnce'], {'visible': False})

    # The sidebar unloads a dialog once it stops being visible: hidden at once, it would show no fade out; never
    # hidden, it would stay loaded over the sidebar.
    def test_a_dismissed_dialog_stays_drawn_through_its_fade_then_hides(self):
        self.assertEqual(self.seen['leaving'], {'visible': True})
        self.assertEqual(self.seen['gone'], {'visible': False})

    def test_a_dialog_asked_back_on_its_way_out_turns_round(self):
        turned = self.seen['turned']
        self.assertFalse(turned['hidden'], turned)
        self.assertGreater(turned['after'], 0.9, turned)

    def test_the_wifi_page_shows_the_indeterminate_bar_while_it_scans(self):
        self.assertEqual(self.seen['scanning'], {'bar': True})
        self.assertEqual(self.seen['scanned'], {'bar': False})


if __name__ == '__main__':
    unittest.main()
