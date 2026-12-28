import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets

DockButton {
    id: root
    property var appToplevel
    property var appListRoot
    property int lastFocused: -1
    property real iconSize: 35
    property real countDotWidth: 10
    property real countDotHeight: 4
    property bool appIsActive: appToplevel.toplevels.find(t => (t.activated == true)) !== undefined

    readonly property bool isSeparator: appToplevel.appId === "SEPARATOR"
    readonly property var app: AppSearch.forWindow(appToplevel.appId) // Its icon, and the entry a click starts: one app's
    Accessible.name: root.app.entry?.name ?? root.appToplevel.appId
    Accessible.ignored: isSeparator
    enabled: !isSeparator
    implicitWidth: isSeparator ? 1 : implicitHeight - topInset - bottomInset

    Loader {
        active: isSeparator
        anchors.centerIn: parent
        sourceComponent: DockSeparator {}
    }

    Loader {
        anchors.fill: parent
        active: appToplevel.toplevels.length > 0
        sourceComponent: MouseArea {
            id: mouseArea
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.NoButton
            onEntered: {
                appListRoot.lastHoveredButton = root
                appListRoot.buttonHovered = true
                lastFocused = appToplevel.toplevels.length - 1
            }
            onExited: {
                if (appListRoot.lastHoveredButton === root) {
                    appListRoot.buttonHovered = false
                }
            }
        }
    }

    // Opens a new window of the app; null for one that only shows (the gallery's)
    property var launchAction: () => root.app.entry?.execute()

    onClicked: {
        if (appToplevel.toplevels.length === 0) {
            if (root.launchAction) root.launchAction();
            return;
        }
        lastFocused = (lastFocused + 1) % appToplevel.toplevels.length
        appToplevel.toplevels[lastFocused].activate()
    }

    middleClickAction: () => {
        if (root.launchAction) root.launchAction();
    }

    altAction: () => {
        TaskbarApps.togglePin(appToplevel.appId);
    }

    contentItem: Loader {
        active: !isSeparator
        sourceComponent: Item {
            anchors.centerIn: parent

            Loader {
                id: iconImageLoader
                anchors {
                    left: parent.left
                    right: parent.right
                    verticalCenter: parent.verticalCenter
                }
                active: !root.isSeparator
                sourceComponent: Item { // The app's own icon, or with none its symbol
                    implicitWidth: root.iconSize
                    implicitHeight: root.iconSize
                    IconImage {
                        objectName: "appIcon"
                        anchors.fill: parent
                        visible: root.app.icon.length > 0
                        source: root.app.icon
                    }
                    MaterialSymbol {
                        objectName: "appSymbol"
                        anchors.centerIn: parent
                        visible: root.app.icon.length === 0
                        text: root.app.symbol
                        iconSize: root.iconSize
                        color: Tokens.color.onSurfaceVariant
                    }
                }
            }

            Loader {
                active: Config.options.dock.monochromeIcons
                anchors.fill: iconImageLoader
                sourceComponent: Item {
                    Desaturate {
                        id: desaturatedIcon
                        visible: false // There's already color overlay
                        anchors.fill: parent
                        source: iconImageLoader
                        desaturation: 0.8
                    }
                    ColorOverlay {
                        anchors.fill: desaturatedIcon
                        source: desaturatedIcon
                        color: ColorUtils.transparentize(Tokens.color.primary, 0.9)
                    }
                }
            }

            RowLayout {
                spacing: Tokens.space.connectedGap
                anchors {
                    top: iconImageLoader.bottom
                    topMargin: Appearance.sizes.dockAppDotsGap
                    horizontalCenter: parent.horizontalCenter
                }
                Repeater {
                    model: Math.min(appToplevel.toplevels.length, 3)
                    delegate: Rectangle {
                        required property int index
                        radius: Tokens.shape.full
                        implicitWidth: (appToplevel.toplevels.length <= 3) ? 
                            root.countDotWidth : root.countDotHeight // Circles when too many
                        implicitHeight: root.countDotHeight
                        color: appIsActive ? Tokens.color.primary : Tokens.color.outline // A mid tone, so a focused app stands out in a monochrome scheme too
                    }
                }
            }
        }
    }
}
