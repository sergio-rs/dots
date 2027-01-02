pragma ComponentBehavior: Bound
import QtQuick
import qs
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
    signal menuEscaped()

    // From the keys (BarKeys on the bar, its own in the list): Enter and Space are its click, which goes to the app, and
    // an arrow, the Menu key or Shift+F10 its right one
    readonly property Item barStop: iconPlace
    function barPress(key) {
        if (root.item.hasMenu && (key === Qt.Key_Down || key === Qt.Key_Up)) {
            root.altAction();
            return;
        }
        root.item.activate();
        GlobalStates.barKeys?.leave();
    }
    function altAction() {
        if (root.item.hasMenu)
            menu.open();
    }
    activeFocusOnTab: root.showTitle
    Keys.onPressed: event => {
        event.accepted = true;
        if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].includes(event.key))
            root.barPress(event.key);
        else if (event.key === Qt.Key_Right || event.key === Qt.Key_Menu || event.key === Qt.Key_F10 && event.modifiers & Qt.ShiftModifier)
            root.altAction();
        else
            event.accepted = false;
    }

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
        property real gap: 0
        function open() {
            const window = root.QsWindow.window, y = root.mapToItem(null, 0, 0).y;
            menu.gap = root.showTitle ? 0 : Appearance.sizes.barReservedHeight + Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
                - (Config.options.bar.bottom ? window.height - y : y + root.height);
            menu.item?.open(); // On its way out: it turns round
            menu.active = true;
        }
        active: false
        sourceComponent: SysTrayMenu {
            id: trayMenu
            instant: GlobalStates.barKeys !== null || root.activeMenu !== null && root.activeMenu !== trayMenu
            Component.onCompleted: this.open();
            trayItemMenuHandle: root.item.menu
            trayItemId: root.item.id
            title: root.name
            anchor {
                window: root.QsWindow.window
                item: root
                gravity: Config.options.bar.bottom ? Edges.Top : Edges.Bottom
                edges: Config.options.bar.bottom ? Edges.Top : Edges.Bottom
                // From the bar, as far from it as its cards (PopupFrame's barGap); in the list, under its row
                margins.top: Config.options.bar.bottom ? -menu.gap : 0
                margins.bottom: Config.options.bar.bottom ? 0 : -menu.gap
            }
            onMenuAsked: (window) => root.menuAsked(window);
            onMenuOpened: (window) => root.menuOpened(window);
            onMenuClosed: root.menuClosed()
            onMenuEscaped: root.menuEscaped()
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
    Item { // Its ring's place, whichever way the icon is drawn
        id: iconPlace
        readonly property real radius: Tokens.shape.extraSmall
        anchors.fill: trayIcon
    }
    FocusRing { // In the list
        targetRadius: Tokens.shape.extraSmall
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
