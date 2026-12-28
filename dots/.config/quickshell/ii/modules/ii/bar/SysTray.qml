import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Hyprland
import Quickshell.Services.SystemTray
import qs.services
import qs.modules.common
import qs.modules.common.widgets

Item {
    id: root
    implicitWidth: gridLayout.implicitWidth
    implicitHeight: gridLayout.implicitHeight
    property real unit: 1 // How much larger its icons are drawn, on the lock's toolbar
    property bool invertSide: false
    property bool trayOverflowOpen: false
    property bool showSeparator: true
    property bool showOverflowMenu: true
    property var activeMenu: null
    property var askedMenu: null // The last one asked for, which may still wait for its app's entries

    // Collapsed (a narrow screen, where the bar has no room for each app's icon): one pill with how
    // many apps there are, opening the list of them all, each by its icon and name.
    property bool collapsed: false
    property list<var> pinnedItems: TrayService.pinnedItems
    property list<var> unpinnedItems: TrayService.unpinnedItems
    readonly property bool hasItems: root.pinnedItems.length > 0 || root.unpinnedItems.length > 0
    readonly property list<var> listedItems: root.collapsed ? root.pinnedItems.concat(root.unpinnedItems) : root.unpinnedItems
    onListedItemsChanged: {
        if (listedItems.length == 0) root.closeOverflowMenu();
    }

    function grabFocus() {
        focusGrab.active = true;
    }

    function askForMenu(window) {
        if (root.askedMenu !== window)
            root.askedMenu?.callOff();
        root.askedMenu = window;
    }

    function setExtraWindowAndGrabFocus(window) {
        if (root.activeMenu && root.activeMenu !== window) {
            if (typeof root.activeMenu.close === "function")
                root.activeMenu.close();
            root.activeMenu = null;
        }
        root.activeMenu = window;
        root.grabFocus();
    }

    function releaseFocus() {
        focusGrab.active = false;
    }

    function closeOverflowMenu() {
        focusGrab.active = false;
    }

    onTrayOverflowOpenChanged: {
        if (root.trayOverflowOpen) {
            root.grabFocus();
        }
    }

    HyprlandFocusGrab {
        id: focusGrab
        active: false
        windows: [trayOverflowLayout.QsWindow?.window, root.activeMenu]
        onCleared: {
            // Still the active one until it has faded out. One of the list's goes at once, as the list its window hangs from does
            root.activeMenu?.close(root.trayOverflowOpen);
            root.trayOverflowOpen = false;
        }
    }

    PopupFrame { // Out of the grid, which would give it a cell
        id: overflowPopup
        hoverTarget: root.collapsed ? trayCountButton : trayOverflowButton
        active: root.trayOverflowOpen && root.listedItems.length > 0
        fadesOut: false
        onDismissed: {
            root.activeMenu?.close(true);
            root.activeMenu = null;
            root.trayOverflowOpen = false;
            root.closeOverflowMenu();
        }

        ColumnLayout { // Each app: its icon (a click activates it, a right click opens its menu) and name
            id: trayOverflowLayout
            anchors.centerIn: parent
            spacing: Appearance.sizes.sectionSpacing

            Repeater {
                model: ScriptModel { // An app that comes or goes leaves the others' rows as they are
                    values: root.listedItems
                }

                delegate: SysTrayItem {
                    required property SystemTrayItem modelData
                    item: modelData
                    showTitle: true
                    readonly property bool listed: root.trayOverflowOpen
                    onListedChanged: if (!listed) callOffMenu() // Or it would open with its list gone
                    activeMenu: root.activeMenu
                    onMenuAsked: (qsWindow) => root.askForMenu(qsWindow);
                    onMenuClosed: root.releaseFocus();
                    onMenuOpened: (qsWindow) => root.setExtraWindowAndGrabFocus(qsWindow);
                }
            }
        }
    }

    GridLayout {
        id: gridLayout
        anchors.fill: parent
        columnSpacing: Math.round(Appearance.sizes.barItemGap * root.unit) // As between any two icons in a group

        BarPill {
            id: trayCountButton
            what: Translation.tr("Tray")
            reading: trayCount.text
            hoverEnabled: !Config.options.bar.tooltips.clickToShow
            visible: root.collapsed && root.listedItems.length > 0
            implicitWidth: countRow.implicitWidth + Appearance.sizes.rowPadding * 2
            implicitHeight: Appearance.sizes.barHeight
            Layout.alignment: Qt.AlignVCenter
            onClicked: root.trayOverflowOpen = !root.trayOverflowOpen
            panelOpen: root.trayOverflowOpen // A click opens the list, which is never pinned

            RowLayout {
                id: countRow
                anchors.centerIn: parent
                spacing: Appearance.sizes.iconTextSpacingCompact
                RowIcon {
                    slotted: false
                    icon: "widgets"
                    textItem: trayCount
                    Layout.alignment: Qt.AlignVCenter
                }
                CounterText {
                    id: trayCount
                    Layout.alignment: Qt.AlignVCenter
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: Tokens.color.onSurfaceVariant
                    text: root.listedItems.length
                }
            }
        }

        PopupButton {
            id: trayOverflowButton
            Accessible.name: Translation.tr("Tray")
            readonly property bool containsMouse: hovered // Its popup reads its trigger's hover (PopupFrame.hoverTarget)
            visible: root.showOverflowMenu && !root.collapsed && root.unpinnedItems.length > 0
            Layout.alignment: Qt.AlignCenter
            // Its glyph, not the button's own room round it, keeps the gap
            readonly property real glyphInset: (metrics.height - metrics.iconButtonIconSize) / 2
            Layout.leftMargin: -glyphInset
            Layout.rightMargin: -glyphInset
            variant: "icon"
            toggled: root.trayOverflowOpen
            // The chevron for its direction, and not a turned glyph: a glyph turns about its line box and wobbles
            // (DESIGN.md)
            symbol: root.trayOverflowOpen !== root.invertSide ? "expand_less" : "expand_more"
            downAction: () => root.trayOverflowOpen = !root.trayOverflowOpen
        }

        Repeater {
            model: ScriptModel {
                values: root.collapsed ? [] : root.pinnedItems
            }

            delegate: SysTrayItem {
                required property SystemTrayItem modelData
                item: modelData
                unit: root.unit
                Layout.fillHeight: true
                activeMenu: root.activeMenu
                onMenuAsked: (qsWindow) => root.askForMenu(qsWindow);
                onMenuClosed: root.releaseFocus();
                onMenuOpened: (qsWindow) => {
                    root.setExtraWindowAndGrabFocus(qsWindow);
                }
            }
        }

        StyledText {
            Layout.alignment: Qt.AlignVCenter | Qt.AlignHCenter
            font.pixelSize: Appearance.font.pixelSize.larger
            color: Tokens.color.subtext
            text: "•"
            visible: root.showSeparator && SystemTray.items.values.length > 0
        }
    }
}
