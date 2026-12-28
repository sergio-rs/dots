import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Bluetooth
import Quickshell.Hyprland

import qs.modules.ii.sidebarRight.quickToggles

import qs.modules.ii.sidebarRight.bluetoothDevices
import qs.modules.ii.sidebarRight.nightLight
import qs.modules.ii.sidebarRight.volumeMixer
import qs.modules.ii.sidebarRight.wifiNetworks

Item {
    id: root
    property int sidebarWidth: Appearance.sizes.sidebarRightWidth
    property int sidebarPadding: Appearance.sizes.popupMargin
    property string settingsQmlPath: Quickshell.shellPath("settings.qml")

    // The quick setting whose page shows in place of the tiles ("" for the tiles), as a long press on a Pixel's tile
    // opens the setting's page: it comes in on the shared axis, as a card's "See all" page does (SharedAxisPages).
    property string detail: ""
    property string shownDetail: "" // The page's setting, kept while it slides away
    readonly property var detailPages: ({
        "wifi": wifiPage,
        "bluetooth": bluetoothPage,
        "audioOutput": audioOutputPage,
        "audioInput": audioInputPage,
        "nightLight": nightLightPage,
        "edit": editPage
    })
    // What had the focus as the page opened, which has it again as the page goes: what is out of sight takes no keys
    property Item openedFrom: null
    function byKeys() { // Qt's own Tab too, which only the ring tells
        return KeyNav.shown || !!root.Window.activeFocusItem?.focusRing?.shown;
    }
    function openDetail(key) {
        const opening = root.detail !== key, byKeys = root.byKeys();
        if (opening)
            root.leave();
        if (root.detail === "")
            root.openedFrom = root.Window.activeFocusItem;
        // Another setting's page asked for while the last is still on its way out lands at once, not swapped mid-fade
        const swapping = root.shownDetail !== key && detailPage.visible;
        root.shownDetail = key;
        root.detail = key;
        if (swapping)
            pages.show(1, true);
        if (opening && byKeys)
            KeyNav.focus(detailPage.item.backButton);
        else if (opening)
            detailPage.item.forceActiveFocus();
        root.scan();
    }
    // A page shows the radio as it is, as the Pixel's does: it never turns it on (its main switch does), and looks for
    // networks or devices only while it's on, from when it opens or once it's switched on from there
    function scan() {
        const adapter = Bluetooth.defaultAdapter;
        if (root.detail === "wifi" && Network.wifiEnabled)
            Network.rescanWifi();
        else if (root.detail === "bluetooth" && adapter?.enabled)
            adapter.discovering = true;
    }
    Connections {
        target: Network
        function onWifiEnabledChanged() {
            root.scan();
        }
    }
    Connections {
        target: Bluetooth.defaultAdapter
        function onEnabledChanged() {
            root.scan();
        }
    }
    function back(atOnce) {
        detailStep.leave(atOnce);
    }
    PageStep {
        id: detailStep
        page: root
        open: root.detail !== ""
        place: root.detail
        back: atOnce => root.showTiles(atOnce)
        reopen: key => root.openDetail(key)
    }
    PointerWatch {}
    readonly property PageTrail pageTrail: PageTrail {
        where: GlobalStates.sidebarRightOpen ? Persistent.states.sidebar.bottomGroup.tab : -1
    }
    PageButtons {
        trail: root.pageTrail
    }
    // From the keys (Escape) at once, as an action from the keyboard doesn't animate
    function showTiles(atOnce) {
        const open = root.detail !== "", byKeys = root.byKeys();
        root.leave();
        root.detail = "";
        if (atOnce)
            pages.show(0, true);
        if (open)
            KeyNav.focus(root.openedFrom?.visible ? root.openedFrom : root, !byKeys);
        root.openedFrom = null;
    }
    function leave() {
        const adapter = Bluetooth.defaultAdapter;
        if (root.detail === "bluetooth" && adapter)
            adapter.discovering = false;
    }

    // Each time it opens, it shows the tiles: a page stays as the sidebar slides away, and goes once that has ended.
    // Opened again before then, it's still on the page. What the page was looking for stops as the slide starts.
    Connections {
        target: GlobalStates
        function onSidebarRightOpenChanged() {
            if (GlobalStates.sidebarRightOpen)
                root.scan();
            else
                root.leave();
        }
    }
    Connections {
        target: GlobalStates.sidebarRightSlide
        function onShownChanged() {
            if (!GlobalStates.sidebarRightSlide.shown)
                root.showTiles(true);
        }
    }

    implicitHeight: sidebarRightBackground.implicitHeight
    implicitWidth: sidebarRightBackground.implicitWidth

    StyledRectangularShadow {
        target: sidebarRightBackground
    }
    Rectangle {
        id: sidebarRightBackground

        anchors.fill: parent
        implicitHeight: parent.height - Appearance.sizes.hyprlandGapsOut * 2
        implicitWidth: sidebarWidth - Appearance.sizes.hyprlandGapsOut * 2
        color: Tokens.seeThrough.surface
        radius: Tokens.shape.panel

        SharedAxisPages {
            id: pages
            anchors.fill: parent
            anchors.margins: sidebarPadding
            current: root.detail === "" ? 0 : 1

            Item {
                id: shade
                objectName: "tiles"
                height: pages.height
                // From the foot up, so a short screen never pushes one part off or over another: the session row, the
                // tools, the notifications' least room, and the sliders and tiles in what is left (docs/design/sidebars.md)
                readonly property real toolsFoot: systemButtons.y - root.sidebarPadding
                // As notifications come and go while the sidebar is up, everything over them and under them eases to the
                // room they leave, once those gone have faded
                component RoomChange: SequentialAnimation {
                    property bool cleared
                    PauseAnimation {
                        duration: cleared ? Tokens.motion.exit.duration : 0
                    }
                    NumberAnimation {
                        duration: Tokens.motion.resize.duration
                        easing.type: Tokens.motion.resize.type
                        easing.bezierCurve: Tokens.motion.resize.bezierCurve
                    }
                }
                readonly property real leastForNotifications: notifications.leastHeight(Notifications.list.length)
                property real notificationsRoom: shade.leastForNotifications
                Behavior on notificationsRoom {
                    id: notificationsChange
                    enabled: GlobalStates.sidebarRightSlide.progress === 1
                    RoomChange {
                        cleared: notificationsChange.targetValue < shade.notificationsRoom
                    }
                }
                readonly property real toolsRoomAlone: shade.toolsFoot - shade.notificationsRoom - root.sidebarPadding
                // How many waited as the sidebar opened. Whether the tools fit is decided by them, so they never fold or
                // open by themselves under the user's eyes
                readonly property var opening: ({ waiting: -1 })
                readonly property int waitingAtOpen: {
                    if (!GlobalStates.sidebarRightSlide.shown || shade.opening.waiting < 0)
                        shade.opening.waiting = Notifications.list.length;
                    return shade.opening.waiting;
                }
                // The sliders' and tiles' room over the tools folded, and over them open, which never have less than
                // their rail and pages need: the tiles scroll, or make way where not even half a tile would show
                readonly property real topOverFolded: root.sidebarPadding
                    + Math.min(topColumn.implicitHeight, shade.toolsRoomAlone - tools.foldedHeight - root.sidebarPadding)
                readonly property real besideOpen: shade.toolsFoot - shade.leastForNotifications - tools.restHeight - 2 * root.sidebarPadding
                property real topOverOpen: tools.fits && shade.besideOpen >= Math.min(topColumn.implicitHeight, Appearance.sizes.quickTileHeight / 2)
                    ? root.sidebarPadding + Math.min(topColumn.implicitHeight, shade.besideOpen) : 0
                Behavior on topOverOpen {
                    id: topChange
                    enabled: GlobalStates.sidebarRightSlide.progress === 1
                    RoomChange {
                        cleared: topChange.targetValue > shade.topOverOpen
                    }
                }
                readonly property real topRoom: shade.topOverFolded + tools.opened * (shade.topOverOpen - shade.topOverFolded)

                StyledFlickable { // Scrolls only on a screen too short for every tile with the tools folded
                    id: top
                    readonly property bool overflows: top.contentHeight > top.height + 0.5
                    anchors.left: parent.left
                    anchors.right: parent.right
                    height: Math.max(0, shade.topRoom - root.sidebarPadding)
                    contentHeight: topColumn.implicitHeight
                    interactive: top.overflows
                    clip: top.overflows
                    edgeFade: top.overflows

                    ColumnLayout {
                        id: topColumn
                        width: top.width
                        spacing: root.sidebarPadding

                        Loader {
                            id: slidersLoader
                            Layout.fillWidth: true
                            visible: active
                            active: {
                                const configQuickSliders = Config.options.sidebar.quickSliders
                                if (!configQuickSliders.enable) return false
                                if (!configQuickSliders.showMic && !configQuickSliders.showVolume && !configQuickSliders.showBrightness) return false;
                                return true;
                            }
                            sourceComponent: QuickSliders {}
                        }

                        AndroidQuickPanel {
                            onOpenAudioOutputPage: root.openDetail("audioOutput")
                            onOpenAudioInputPage: root.openDetail("audioInput")
                            onOpenBluetoothPage: root.openDetail("bluetooth")
                            onOpenNightLightPage: root.openDetail("nightLight")
                            onOpenWifiPage: root.openDetail("wifi")
                        }
                    }
                }

                CenterWidgetGroup {
                    id: notifications
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.topMargin: shade.topRoom
                    anchors.bottom: tools.top
                    anchors.bottomMargin: root.sidebarPadding
                }

                BottomWidgetGroup {
                    id: tools
                    anchors.left: parent.left
                    anchors.right: parent.right
                    y: shade.toolsFoot - tools.height
                    fits: shade.toolsFoot - notifications.leastHeight(shade.waitingAtOpen) - topColumn.implicitHeight - 2 * root.sidebarPadding >= tools.restHeight
                    room: shade.toolsRoomAlone - shade.topOverOpen
                }

                SystemButtonRow { // At the bottom, where the Pixel's shade has its settings and power
                    id: systemButtons
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                }
            }

            Loader {
                id: detailPage
                objectName: "detail"
                height: pages.height
                active: root.shownDetail !== ""
                sourceComponent: root.detailPages[root.shownDetail] ?? null
            }
        }
    }

    Component {
        id: wifiPage
        WifiPage {
            onDismiss: atOnce => root.back(atOnce)
        }
    }
    Component {
        id: bluetoothPage
        BluetoothPage {
            onDismiss: atOnce => root.back(atOnce)
        }
    }
    Component {
        id: audioOutputPage
        VolumePage {
            isSink: true
            onDismiss: atOnce => root.back(atOnce)
        }
    }
    Component {
        id: audioInputPage
        VolumePage {
            isSink: false
            onDismiss: atOnce => root.back(atOnce)
        }
    }
    Component {
        id: nightLightPage
        NightLightPage {
            onDismiss: atOnce => root.back(atOnce)
        }
    }
    Component {
        id: editPage
        EditTilesPage {
            onDismiss: atOnce => root.back(atOnce)
        }
    }

    component SystemButtonRow: Item {
        implicitHeight: Math.max(uptimeContainer.implicitHeight, systemButtonsRow.implicitHeight)

        Rectangle {
            id: uptimeContainer
            anchors {
                top: parent.top
                bottom: parent.bottom
                left: parent.left
            }
            color: Tokens.seeThrough.surfaceContainerLow
            radius: height / 2
            implicitWidth: uptimeRow.implicitWidth + Appearance.sizes.sessionRowPadding * 2
            implicitHeight: uptimeRow.implicitHeight + Appearance.sizes.sessionRowVerticalPadding * 2
            
            Row {
                id: uptimeRow
                anchors.centerIn: parent
                spacing: Appearance.sizes.iconTextSpacing
                CustomIcon {
                    id: distroIcon
                    anchors.verticalCenter: parent.verticalCenter
                    width: Appearance.sizes.sessionRowIconSize
                    height: Appearance.sizes.sessionRowIconSize
                    source: SystemInfo.distroIcon
                    colorize: true
                    color: Tokens.color.onSurface
                }
                StyledText {
                    anchors.verticalCenter: parent.verticalCenter
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: Tokens.color.onSurface
                    text: Translation.tr("Up %1").arg(DateTime.uptime)
                }
            }
        }

        ButtonGroup {
            id: systemButtonsRow
            anchors {
                top: parent.top
                bottom: parent.bottom
                right: parent.right
            }
            color: Tokens.seeThrough.surfaceContainerLow
            padding: Appearance.sizes.sectionItemSpacing

            QuickToggleButton {
                objectName: "editTiles"
                toggled: false
                buttonIcon: "edit"
                onClicked: root.openDetail("edit")
                tip: Translation.tr("Edit tiles")
            }
            QuickToggleButton {
                toggled: false
                buttonIcon: "frame_reload" // Not restart_alt, the computer's on the session screen
                onClicked: {
                    Quickshell.execDetached(["hyprctl", "reload"])
                    Quickshell.reload(true);
                }
                tip: Translation.tr("Reload Hyprland & Quickshell")
            }
            QuickToggleButton {
                toggled: false
                buttonIcon: "settings"
                onClicked: {
                    GlobalStates.sidebarRightOpen = false;
                    Quickshell.execDetached(["qs", "-p", root.settingsQmlPath]);
                }
                tip: Translation.tr("Settings")
            }
            QuickToggleButton {
                toggled: false
                buttonIcon: "power_settings_new"
                onClicked: {
                    GlobalStates.sessionOpen = true;
                }
                tip: Translation.tr("Session")
            }
        }
    }
}
