pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Services.SystemTray
import Quickshell.Widgets
import Qt5Compat.GraphicalEffects
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

MouseArea {
    id: root
    required property SystemTrayItem item
    property real unit: 1 // The tray's
    readonly property int iconSize: Math.round(20 * root.unit)
    property bool targetMenuOpen: false
    property var activeMenu: null // The tray's menu that is up, or on its way out: another item's gives way to this one's at once

    function callOffMenu() {
        menu.item?.callOff();
    }

    signal menuAsked(qsWindow: var)
    signal menuOpened(qsWindow: var)
    signal menuClosed()

    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    // In a list (the collapsed tray's), its name beside its icon.
    property bool showTitle: false
    implicitWidth: showTitle ? iconSize + Appearance.sizes.iconTextSpacing + titleText.implicitWidth : iconSize
    implicitHeight: iconSize
    onPressed: (event) => {
        switch (event.button) {
        case Qt.LeftButton:
            item.activate();
            break;
        case Qt.RightButton:
            if (item.hasMenu)
                if (menu.item?.up)
                    menu.item.close();
                else
                    menu.open();
            break;
        }
        event.accepted = true;
    }
    onEntered: {
        tooltip.text = TrayService.getTooltipForItem(root.item);
    }

    Loader {
        id: menu
        function open() {
            menu.item?.open(); // On its way out: it turns round
            menu.active = true;
        }
        active: false
        sourceComponent: SysTrayMenu {
            id: trayMenu
            instant: root.activeMenu !== null && root.activeMenu !== trayMenu
            Component.onCompleted: this.open();
            trayItemMenuHandle: root.item.menu
            trayItemId: root.item.id
            anchor {
                window: root.QsWindow.window
                item: root
                gravity: Config.options.bar.bottom ? Edges.Top : Edges.Bottom
                edges: Config.options.bar.bottom ? Edges.Top : Edges.Bottom
            }
            onMenuAsked: (window) => root.menuAsked(window);
            onMenuOpened: (window) => root.menuOpened(window);
            onMenuClosed: root.menuClosed()
            onMenuGone: menu.active = false
        }
    }

    readonly property string name: root.item.title || root.item.tooltipTitle || root.item.id
    Accessible.role: Accessible.Button
    Accessible.name: root.name
    Accessible.onPressAction: if (root.enabled) root.item.activate()

    FallbackIconImage {
        id: trayIcon
        // A theme's symbolic icon comes in one dark colour, for whoever shows it to draw in its own text's
        readonly property bool symbolic: String(source).split("?")[0].endsWith("-symbolic")
        visible: !Config.options.tray.monochromeIcons && !symbolic
        preferred: root.item.icon
        fallback: AppSearch.forNamed([root.item.id, root.item.title, root.item.tooltipTitle]).icon // The app's own
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: root.iconSize
        height: root.iconSize
    }

    MaterialSymbol { // Neither an icon nor an app to take one from
        anchors.centerIn: trayIcon
        visible: trayIcon.empty
        text: "apps"
        iconSize: Math.round(Appearance.font.pixelSize.larger * root.unit)
        color: Tokens.color.onSurfaceVariant
    }

    StyledText {
        id: titleText
        visible: root.showTitle
        anchors.left: trayIcon.right
        anchors.leftMargin: Appearance.sizes.iconTextSpacing
        anchors.verticalCenter: parent.verticalCenter
        font.pixelSize: Appearance.font.pixelSize.small
        color: Tokens.color.onSurfaceVariant
        text: root.name
    }

    Loader {
        active: Config.options.tray.monochromeIcons || trayIcon.symbolic
        anchors.fill: trayIcon
        sourceComponent: Item {
            Desaturate {
                id: desaturatedIcon
                visible: false // There's already color overlay
                anchors.fill: parent
                source: trayIcon
                desaturation: 0.8 // 1.0 means fully grayscale
            }
            ColorOverlay {
                anchors.fill: desaturatedIcon
                source: desaturatedIcon
                color: trayIcon.symbolic ? Tokens.color.onSurfaceVariant
                    : ColorUtils.transparentize(Tokens.color.onBackground, 0.9)
            }
        }
    }

    PopupToolTip {
        id: tooltip
        extraVisibleCondition: root.containsMouse
        alternativeVisibleCondition: extraVisibleCondition
        anchorEdges: Config.options.bar.bottom ? Edges.Top : Edges.Bottom
    }

}
