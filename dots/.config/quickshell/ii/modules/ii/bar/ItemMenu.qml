pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts

// A short menu beside an item of a card or of a left sidebar tab, Pixel's menu: one container holding the item's
// name, then what can be done with it, the first entry the usual one.
// An entry is { icon, text, note, action (a function), submenu (entries), separator }; a separator draws nothing, and
// a submenu takes the menu's place with a way back. Choosing an entry or Escape closes it, and so does a press
// anywhere else in its window, as a desktop menu: a left one does nothing else, a right one goes on to what is under it
// (another item's menu, which opens where the pointer is). A press outside the window comes from its owner
// (pressedElsewhere).
// It's drawn in the window of what it opens from, over the rest, rather than as a popup window of its own: a
// popup on a card that has the keyboard and the focus grab never got the pointer. So it never outlives that card
// or sidebar either: it closes once it (parentShown) or its item goes. Its parent is what it may cover.
MenuMotion {
    id: root
    property bool parentShown: true
    readonly property bool hovered: root.shown && menuHover.hovered
    readonly property bool anchorShown: root.anchorItem?.visible ?? false
    onParentShownChanged: if (!root.parentShown) root.close()
    onAnchorShownChanged: if (!root.anchorShown) root.close()
    property Item anchorItem: null
    property rect anchorRect // The item, in the parent's coordinates, as the menu opened
    property string title
    property list<var> entries: []
    // The submenus open, the last one shown. Left as it is on closing, so the menu fades out showing what it showed;
    // openAt starts it again.
    property list<var> trail: []
    readonly property var shownMenu: root.trail.length > 0 ? root.trail[root.trail.length - 1] : null
    readonly property list<var> shownEntries: root.shownMenu
        ? [{icon: "arrow_back", text: root.shownMenu.text, back: true}].concat(root.shownMenu.submenu) // One group: the way back reads as the submenu's heading
        : root.entries
    // The menu is one container, as the Pixel's own: a separator only says where one kind of entry ends for whoever
    // builds the list, and draws nothing (a 2 px split between groups read as a flaw, DESIGN.md). Each shown entry
    // as { entry, index }, its index in shownEntries.
    readonly property list<var> groups: {
        const shown = [];
        root.shownEntries.forEach((entry, index) => {
            if (!entry.separator)
                shown.push({entry, index});
        });
        return shown.length > 0 ? [shown] : [];
    }
    property Item returnFocus: null // What had the keyboard before the menu took it
    property bool closedByPress: false // Closed by a press elsewhere, which closes only the menu, as Escape does

    // Where a right press was, in the parent, for a click's length: a menu it opens (on the press or on its click)
    // opens there rather than beside the whole item.
    property point rightPressAt
    Timer {
        id: rightPressTimer
        interval: 700
    }
    function openAt(item, title, entries) {
        if (!root.parentShown || !(item?.visible ?? false))
            return;
        root.closedByPress = false;
        root.instant = KeyNav.shown || (root.visible && !root.shown && item !== root.anchorItem);
        root.anchorItem = item;
        const pointer = rightPressTimer.running && item.contains(item.mapFromItem(root.parent, root.rightPressAt));
        rightPressTimer.stop();
        root.anchorRect = pointer ? Qt.rect(root.rightPressAt.x, root.rightPressAt.y, 0, 0)
            : item.mapToItem(root.parent, 0, 0, item.width, item.height);
        root.title = title;
        root.entries = entries;
        root.trail = [];
        if (!root.shown)
            root.returnFocus = root.Window.activeFocusItem;
        root.shown = true;
        root.forceActiveFocus();
        root.focusEntry(1);
    }
    function close() {
        const back = root.returnFocus;
        root.returnFocus = null;
        if (KeyNav.within(root.Window.activeFocusItem, root)) { // On an entry, mostly
            if (back)
                back.forceActiveFocus();
            else
                root.focus = false;
        }
        root.shown = false;
    }
    function choose(entry) {
        if (entry.back || entry.submenu) {
            root.trail = entry.back ? root.trail.slice(0, -1) : root.trail.concat([entry]);
            root.focusEntry(1);
            return;
        }
        root.close();
        entry.action?.();
    }
    // Every entry shown, in order, across the groups.
    function entryItems() {
        const items = [];
        for (let g = 0; g < groupList.count; g++) {
            const group = groupList.itemAt(g);
            for (let i = 0; i < (group?.entryList.count ?? 0); i++)
                items.push(group.entryList.itemAt(i));
        }
        return items;
    }
    // The entry after the focused one (step 1) or before it (-1), round the end.
    function focusEntry(step) {
        const items = root.entryItems();
        if (items.length === 0)
            return;
        const at = items.findIndex(item => item.focus);
        const from = at >= 0 ? at : step > 0 ? -1 : items.length;
        const next = items[(from + step + items.length) % items.length];
        next.forceActiveFocus();
        KeyNav.reveal(next);
    }
    // A press anywhere but on the menu, in its window or out of it.
    function pressedElsewhere() {
        root.closedByPress = true;
        root.close();
    }

    // Over the whole window, under nothing: a press on the menu goes on to it; one elsewhere closes the menu and,
    // unless it's a right one, stops here, so it doesn't also play or pick what it lands on. A press on a menu fading
    // out stops here too, as its entries take nothing. Closed, it only notes where a right press was.
    MouseArea {
        parent: root.Window.contentItem
        anchors.fill: parent
        z: Number.MAX_SAFE_INTEGER
        cursorShape: undefined // Unset, so the cursor is that of what's under it: a MouseArea's own would be the arrow
        enabled: root.visible || root.parentShown
        acceptedButtons: root.visible ? Qt.AllButtons : Qt.RightButton
        onPressed: mouse => {
            const at = mapToItem(root.parent, mouse.x, mouse.y);
            if (mouse.button === Qt.RightButton) {
                root.rightPressAt = at;
                rightPressTimer.restart();
            }
            const onMenu = background.contains(background.mapFromItem(root.parent, at));
            mouse.accepted = root.shown ? !onMenu : root.visible && onMenu;
            if (!mouse.accepted)
                return;
            if (root.shown)
                root.pressedElsewhere();
            mouse.accepted = mouse.button !== Qt.RightButton;
        }
    }

    // Beside the item when there's room on its right, else under it (or over it, near the bottom), within the parent.
    readonly property real parentWidth: root.parent?.width ?? 0
    // Never wider than what it's drawn in (a narrow card, a long name): its name and entries shorten instead, as
    // what's past the parent's edge is cut off.
    readonly property real widthLimit: root.parentWidth > 0 ? Math.max(0, root.parentWidth - Appearance.sizes.elevationMargin * 2) : Infinity
    readonly property real parentHeight: root.parent?.height ?? 0
    // Nor taller: past that its entries scroll under its name.
    readonly property real heightLimit: root.parentHeight > 0 ? Math.max(0, root.parentHeight - Appearance.sizes.elevationMargin * 2) : Infinity
    // A menu opened at the pointer has its card's corner on it; one beside an item stands a shadow's margin off it.
    readonly property real pointerShift: root.anchorRect.width > 0 ? 0 : Appearance.sizes.elevationMargin
    readonly property real anchorRight: root.anchorRect.x + root.anchorRect.width - root.pointerShift
    readonly property bool beside: root.anchorRight + root.width <= root.parentWidth
    x: Math.max(0, root.beside ? root.anchorRight
        : Math.min(root.anchorRect.x + root.anchorRect.width - root.width + root.pointerShift, root.parentWidth - root.width))
    y: {
        const below = root.anchorRect.y + root.anchorRect.height - root.pointerShift;
        const wanted = root.beside ? root.anchorRect.y - Appearance.sizes.elevationMargin
            : below + root.height <= root.parentHeight ? below : root.anchorRect.y - root.height + root.pointerShift;
        return Math.max(0, Math.min(wanted, root.parentHeight - root.height));
    }
    z: 1
    // What opened it, in the menu's own box: the item's middle, or the pointer, pulled onto the menu's nearest edge.
    origin: Qt.point(
        Math.max(0, Math.min(root.anchorRect.x + root.anchorRect.width / 2 - root.x, root.width)),
        Math.max(0, Math.min(root.anchorRect.y + root.anchorRect.height / 2 - root.y, root.height)))
    width: background.implicitWidth + Appearance.sizes.elevationMargin * 2
    height: background.implicitHeight + Appearance.sizes.elevationMargin * 2
    Keys.onEscapePressed: {
        if (root.trail.length === 0) {
            root.close();
            return;
        }
        root.trail = root.trail.slice(0, -1);
        root.focusEntry(1);
    }
    Keys.onUpPressed: root.focusEntry(-1)
    Keys.onDownPressed: root.focusEntry(1)

    StyledRectangularShadow {
        target: background
    }
    Rectangle { // The whole menu, for the shadow and the hit test; its groups draw it
        id: background
        x: Appearance.sizes.elevationMargin
        y: Appearance.sizes.elevationMargin
        width: implicitWidth
        height: implicitHeight
        implicitWidth: Math.min(groupColumn.implicitWidth, root.widthLimit)
        implicitHeight: groupColumn.implicitHeight
        color: "transparent"
        radius: Tokens.shape.large
        Behavior on implicitHeight {
            // Only for a submenu taking the menu's place: a menu coming in takes its height at once, as its layout
            // settles a frame after it shows
            enabled: root.opacity === 1
            animation: Tokens.motion.resize.numberAnimation.createObject(this)
        }
        HoverHandler {
            id: menuHover
        }
        MouseArea { // A press on the menu but on no entry (its padding, its name) stops here, not on what's under it
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
            onWheel: {} // Nor does the wheel scroll what's under it
        }

        ColumnLayout {
            id: groupColumn
            width: background.width
            spacing: Tokens.space.connectedGap // As a PopupSection's segmented rows

            Repeater {
                id: groupList
                model: root.groups
                delegate: Rectangle {
                    id: group
                    required property var modelData
                    required property int index
                    readonly property alias entryList: entryRepeater
                    readonly property real topRadius: group.index === 0 ? Tokens.shape.large : Tokens.shape.extraSmall
                    readonly property real bottomRadius: group.index === groupList.count - 1 ? Tokens.shape.large : Tokens.shape.extraSmall
                    Layout.fillWidth: true
                    implicitWidth: entryColumn.implicitWidth + Appearance.sizes.sectionItemSpacing * 2
                    implicitHeight: entryColumn.implicitHeight + Appearance.sizes.sectionItemSpacing * 2
                    topLeftRadius: group.topRadius
                    topRightRadius: group.topRadius
                    bottomLeftRadius: group.bottomRadius
                    bottomRightRadius: group.bottomRadius
                    color: Tokens.color.surfaceContainerLow // Solid: a floating card

                    ColumnLayout {
                        id: entryColumn
                        x: Appearance.sizes.sectionItemSpacing
                        y: Appearance.sizes.sectionItemSpacing
                        width: group.width - Appearance.sizes.sectionItemSpacing * 2
                        spacing: 0

                        MenuTitle {
                            id: menuTitle
                            visible: group.index === 0 && root.title.length > 0 && root.trail.length === 0
                            widthLimit: root.widthLimit - Appearance.sizes.sectionItemSpacing * 2
                            text: root.title
                        }
                        StyledFlickable {
                            id: entryFlickable
                            objectName: "menuEntries"
                            readonly property real room: root.heightLimit - Appearance.sizes.sectionItemSpacing * 2
                                - (menuTitle.visible ? menuTitle.implicitHeight + menuTitle.Layout.topMargin + menuTitle.Layout.bottomMargin : 0)
                            readonly property bool scrolls: entries.implicitHeight > entryFlickable.room
                            Layout.fillWidth: true
                            implicitWidth: entries.implicitWidth
                            implicitHeight: Math.max(0, Math.min(entries.implicitHeight, entryFlickable.room))
                            contentHeight: entries.implicitHeight
                            interactive: entryFlickable.scrolls
                            edgeFade: entryFlickable.scrolls
                            clip: entryFlickable.scrolls // Else an entry scrolled out still takes the pointer, over the name or the padding

                            ColumnLayout {
                                id: entries
                                width: entryFlickable.width
                                spacing: 0
                                Repeater {
                                    id: entryRepeater
                                    model: group.modelData
                                    delegate: MenuEntry {
                                        id: entry
                                        required property var modelData
                                        readonly property var item: entry.modelData.entry
                                        objectName: "menuEntry" + entry.modelData.index
                                        symbol: entry.item.icon ?? ""
                                        label: entry.item.text ?? ""
                                        note: entry.item.note ?? ""
                                        opensSubmenu: entry.item.submenu !== undefined
                                        focusRingInside: entryFlickable.scrolls
                                        onClicked: root.choose(entry.item)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
