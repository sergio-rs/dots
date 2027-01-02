pragma ComponentBehavior: Bound

import qs.services
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell

PopupWindow {
    id: root
    required property QsMenuHandle trayItemMenuHandle
    property string trayItemId: ""
    property string title: "" // Its app's name
    property real popupBackgroundMargin: 0
    property alias instant: menu.instant // Another item's menu was up: there at once
    readonly property bool up: menu.shown || arriving.running

    signal menuAsked(qsWindow: var) // It waits for its app's entries
    signal menuClosed // It starts to leave
    signal menuGone // It has left
    signal menuEscaped // By Escape
    signal menuOpened(qsWindow: var) // Correct type is QsWindow, but QML does not like that

    color: "transparent"
    property real padding: Appearance.sizes.elevationMargin

    // Never taller than the screen leaves it beside the bar: past that its entries scroll
    readonly property real heightLimit: (root.anchor.window?.screen?.height ?? Infinity) - Appearance.sizes.barHeight - popupBackground.padding * 2 - root.padding * 2

    implicitHeight: {
        let result = 0;
        for (let child of stackView.children) {
            result = Math.max(child.implicitHeight, result);
        }
        return Math.min(result, root.heightLimit) + popupBackground.padding * 2 + root.padding * 2;
    }
    implicitWidth: {
        let result = Appearance.sizes.trayMenuMinWidth;
        for (let child of stackView.children) {
            result = Math.max(child.implicitWidth, result);
        }
        return result + popupBackground.padding * 2 + root.padding * 2;
    }

    property bool dropped: false // Gone at once, with no fade
    visible: menu.drawn && !root.dropped
    mask: Region { // On its way out, a click goes to what is behind it
        item: menu.shown ? root.contentItem : null
    }

    // It comes with its entries, which the app sends once asked, rather than small and growing as they land
    function open() {
        if (root.up)
            return;
        while (stackView.depth > 1)
            stackView.pop();
        root.menuAsked(root);
        if (stackView.currentItem.entryCount > 0)
            root.show();
        else
            arriving.start();
    }

    // Only while it waits: one that's up stays
    function callOff() {
        if (!arriving.running)
            return;
        arriving.stop();
        if (!menu.drawn)
            root.menuGone();
    }

    function arrived() {
        if (arriving.running)
            root.show();
    }

    function show() {
        arriving.stop();
        root.dropped = false;
        const icon = root.anchor.item;
        menu.iconX = icon ? icon.mapToItem(null, icon.width / 2, 0).x : root.width / 2;
        menu.shown = true;
        root.menuOpened(root);
        root.focusFirst();
    }

    // Its ring shows only once the keys drive
    function focusFirst() {
        KeyNav.focus(KeyNav.focusables(stackView.currentItem)[0], GlobalStates.barKeys === null);
    }
    function onKey(event) {
        const at = KeyNav.focusables(stackView.currentItem).find(entry => entry.activeFocus);
        const out = event.key === Qt.Key_Escape, back = out || event.key === Qt.Key_Left;
        if (back && stackView.depth > 1)
            stackView.pop();
        else if (out)
            root.menuEscaped();
        else if (event.key === Qt.Key_Right && at?.opensSubmenu)
            at.click();
        else if (!KeyNav.listKeys(event, stackView.currentItem, false, true))
            return;
        event.accepted = true;
    }

    // A submenu stays as it is, so the menu fades out showing what it showed; `drop` for one whose window's own goes
    function close(drop = false) {
        root.callOff();
        if (drop)
            root.dropped = true;
        if (!menu.shown)
            return;
        root.menuClosed();
        menu.shown = false;
    }

    Timer { // An app that never answers, or has nothing in its menu: it opens with the shell's own Pin
        id: arriving
        interval: 300
        onTriggered: root.show()
    }

    MenuMotion {
        id: menu
        anchors.fill: parent
        // The menu opens centred on its icon, slid to stay on the screen, which its bar's window spans
        property real iconX: 0
        readonly property real leftEdge: Math.max(0, Math.min(menu.iconX - width / 2, (root.anchor.window?.width ?? 0) - width))
        origin: Qt.point(menu.iconX - menu.leftEdge, Config.options.bar.bottom ? height : 0)
        onDrawnChanged: if (!menu.drawn) root.menuGone()

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.BackButton | Qt.RightButton
            Keys.onPressed: event => root.onKey(event)
            onPressed: event => {
                if ((event.button === Qt.BackButton || event.button === Qt.RightButton) && stackView.depth > 1)
                    stackView.pop();
            }

            StyledRectangularShadow {
                target: popupBackground
            }

            Rectangle {
                id: popupBackground
                readonly property real padding: Appearance.sizes.sectionItemSpacing
                anchors {
                    left: parent.left
                    right: parent.right
                    top: Config.options.bar.bottom ? undefined : parent.top
                    bottom: Config.options.bar.bottom ? parent.bottom : undefined
                    margins: root.padding
                }

                color: Tokens.color.surfaceContainerLow // Solid, and without end-4's border: ItemMenu's container
                radius: Tokens.shape.large
                clip: true

                implicitHeight: Math.min(stackView.implicitHeight, root.heightLimit) + popupBackground.padding * 2

                Behavior on implicitHeight { // For a submenu taking the menu's place; coming in, it's there at its height
                    enabled: menu.opacity === 1
                    animation: Tokens.motion.resize.numberAnimation.createObject(this)
                }

                StyledFlickable {
                    id: entryFlickable
                    objectName: "menuEntries"
                    anchors {
                        fill: parent
                        margins: popupBackground.padding
                    }
                    readonly property bool scrolls: stackView.implicitHeight > root.heightLimit
                    contentHeight: stackView.implicitHeight
                    interactive: entryFlickable.scrolls
                    edgeFade: entryFlickable.scrolls
                    clip: entryFlickable.scrolls // Else an entry scrolled out still takes the pointer, over the name or the padding
                    function scrollToTop() { // At once: another menu's entries have taken the place
                        entryFlickable.smoothScroll = false;
                        entryFlickable.contentY = 0;
                        entryFlickable.smoothScroll = true;
                    }

                    StackView {
                        id: stackView
                        width: entryFlickable.width
                        height: Math.max(stackView.implicitHeight, entryFlickable.height)
                        pushEnter: NoAnim {}
                        pushExit: NoAnim {}
                        popEnter: NoAnim {}
                        popExit: NoAnim {}

                        implicitWidth: currentItem.implicitWidth
                        implicitHeight: currentItem.implicitHeight

                        onCurrentItemChanged: {
                            entryFlickable.scrollToTop();
                            if (menu.shown)
                                root.focusFirst();
                        }
                        initialItem: SubMenu {
                            handle: root.trayItemMenuHandle
                        }
                    }
                }
            }
        }
    }

    component NoAnim: Transition {
        NumberAnimation {
            duration: 0
        }
    }

    component SubMenu: ColumnLayout {
        id: submenu
        required property QsMenuHandle handle
        property bool isSubMenu: false
        readonly property alias entryCount: entryRepeater.count
        // With no icon and nothing to check in the whole menu, no entry keeps the room of one
        readonly property bool icons: submenu.isSubMenu || menuOpener.children.values.some(entry => entry.icon.length > 0 || entry.buttonType !== QsMenuButtonType.None)
        StackView.onRemoved: destroy()

        QsMenuOpener {
            id: menuOpener
            menu: submenu.handle
        }

        spacing: 0

        // ItemMenu's title and entries, a submenu's way back reading as its heading; unlike ItemMenu, a separator draws
        // M3's divider, which an app's own menu asks for, and one sets the shell's own Pin apart, last (docs/design/lists.md)
        MenuTitle {
            visible: !submenu.isSubMenu && root.title.length > 0
            iconSlot: submenu.icons
            text: root.title
        }
        MenuEntry {
            visible: submenu.isSubMenu
            focusRingInside: entryFlickable.scrolls
            symbol: "arrow_back"
            label: submenu.handle.text ?? ""
            altAction: event => event.accepted = false // A right click goes back too, from the window's MouseArea
            onClicked: stackView.pop()
        }

        Repeater {
            id: entryRepeater
            onItemAdded: Qt.callLater(root.arrived) // Once they are all in
            model: menuOpener.children
            delegate: ColumnLayout {
                id: entry
                required property QsMenuEntry modelData
                readonly property bool checks: entry.modelData.buttonType === QsMenuButtonType.CheckBox
                readonly property bool radio: entry.modelData.buttonType === QsMenuButtonType.RadioButton
                Layout.fillWidth: true
                spacing: 0
                Divider {
                    visible: entry.modelData.isSeparator
                }
                MenuEntry {
                    visible: !entry.modelData.isSeparator
                    focusRingInside: entryFlickable.scrolls
                    enabled: entry.modelData.enabled // An entry the app greys out takes no click
                    iconSlot: submenu.icons
                    opacity: entry.modelData.enabled ? 1 : Tokens.state.disabledContent
                    symbol: entry.radio ? (entry.modelData.checkState === Qt.Checked ? "radio_button_checked" : "radio_button_unchecked")
                        : !entry.checks || entry.modelData.checkState === Qt.Unchecked ? ""
                        : entry.modelData.checkState === Qt.PartiallyChecked ? "check_indeterminate_small" : "check"
                    image: entry.checks || entry.radio ? "" : entry.modelData.icon // A checked entry shows its state there instead
                    label: entry.modelData.text
                    opensSubmenu: entry.modelData.hasChildren
                    altAction: event => event.accepted = false
                    onClicked: {
                        if (entry.modelData.hasChildren) {
                            stackView.push(subMenuComponent.createObject(null, {
                                handle: entry.modelData,
                                isSubMenu: true
                            }));
                            return;
                        }
                        entry.modelData.triggered();
                        root.close();
                    }
                }
            }
        }

        Divider {
            visible: pin.visible && submenu.entryCount > 0
        }
        MenuEntry {
            id: pin
            visible: root.trayItemId.length > 0 && stackView.depth === 1
            iconSlot: submenu.icons
            focusRingInside: entryFlickable.scrolls
            symbol: "push_pin"
            label: TrayService.isPinned(root.trayItemId) ? Translation.tr("Unpin") : Translation.tr("Pin")
            altAction: event => event.accepted = false
            onClicked: TrayService.togglePin(root.trayItemId)
        }
    }

    component Divider: Rectangle { // M3's divider
        Layout.fillWidth: true
        Layout.topMargin: Appearance.sizes.sectionItemSpacing
        Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
        implicitHeight: 1
        color: Tokens.color.outlineVariant
    }

    Component {
        id: subMenuComponent
        SubMenu {}
    }
}
