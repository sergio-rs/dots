import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects

// A cover and its name on a state surface (StateSurface), the hovered or current one in M3's selected fill, with a
// cover (2:3 for a book or a film; its cell gives its shape), a second line and a bar for how far it's read or watched,
// or with no caption (a photo's tile), and a play mark on a video's (`item.video`). One whose press takes seconds to
// do what it does shows that it is on its way (`busy`). A right click asks for the item's menu. The cover's plate has no margin around it,
// so neighbouring covers sit two paddings apart and the row's first cover and its caption start on the card's or
// tab's content edge (CoverRow outdents the row by the padding).
MouseArea {
    id: root
    required property var item
    property string icon: "book_2" // Drawn while there is no cover
    property bool selected: false
    property bool captioned: true // Its title and second line under the picture; a photo's tile has none
    property bool busy: false
    property bool waiting: false // Held back until its turn, by a list that decodes its covers in order from the top
    property size coverSourceSize: Qt.size(Math.round(coverContainer.width * 2), Math.round(coverContainer.height * 2)) // What the picture is decoded at; a list that decodes covers ahead passes the size it decodes them at
    readonly property bool due: !root.waiting && root.coverSourceSize.width > 0 // Not before it has a size, or the picture is decoded whole first
    property bool asked: false // Once asked for, a picture stays while the item does, though the list's order moves
    onDueChanged: if (root.due) root.asked = true
    onItemChanged: root.asked = root.due // A cell given another item (a grid that reuses its cells) waits its turn again
    Component.onCompleted: if (root.due) root.asked = true

    readonly property alias picture: cover
    readonly property bool hasCover: (root.item.cover ?? "").length > 0
    readonly property color colText: root.selected ? Tokens.color.onSecondaryContainer : Tokens.color.onBackground
    readonly property color colSubtext: root.selected ? Tokens.color.onSecondaryContainer : Tokens.color.subtext

    signal activated()
    signal menuRequested()

    Accessible.role: Accessible.Button
    Accessible.name: root.item.said ?? StringUtils.spoken([root.item.title, root.item.subtitle])
    Accessible.onPressAction: if (root.enabled) root.activated()

    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    acceptedButtons: Qt.LeftButton | Qt.RightButton
    onClicked: mouse => mouse.button === Qt.RightButton ? root.menuRequested() : root.activated()

    // From the keyboard (DESIGN.md, "Keyboard and focus"): one of the surface's stops with its rows, so the arrows
    // move to the cover or row beside it, Enter or Space opens it, the Menu key or Shift+F10 its menu, and Tab
    // leaves the covers and rows for the next control.
    activeFocusOnTab: true
    // Where it was while it had the focus: when it goes with the focus on it, the cover or row nearest takes it
    property Item heldTop: null
    property Item heldSection: null
    property point heldAt
    onActiveFocusChanged: {
        if (root.activeFocus) {
            root.heldTop = KeyNav.top(root);
            root.heldSection = KeyNav.group(root);
            Qt.callLater(() => { // Once its shelf has scrolled to show it
                if (root.activeFocus)
                    root.heldAt = root.mapToItem(root.heldTop, 0, 0);
            });
        } else if (KeyNav.shown && root.heldTop) {
            Qt.callLater(KeyNav.recoverNear, root.heldTop, root.heldSection, root.heldAt.x, root.heldAt.y, root); // Once the list has settled
        }
    }
    onVisibleChanged: if (!root.visible && root.activeFocus && KeyNav.shown) Qt.callLater(KeyNav.recoverNear, root.heldTop, root.heldSection, root.heldAt.x, root.heldAt.y, root)
    Component.onDestruction: if (root.activeFocus && KeyNav.shown) Qt.callLater(KeyNav.recoverNear, root.heldTop, root.heldSection, root.heldAt.x, root.heldAt.y, null)
    // Qt's own Tab brought the focus here (from a control above the section, or below): a plain item isn't told
    // why it has the focus, but the key's release comes to it. Its section's first cover takes it, with the ring.
    Keys.onReleased: event => {
        if ((event.key === Qt.Key_Tab || event.key === Qt.Key_Backtab) && !(event.modifiers & ~Qt.ShiftModifier))
            KeyNav.focus(KeyNav.entry(root));
    }
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Menu || event.key === Qt.Key_F10 && event.modifiers === Qt.ShiftModifier)
            root.menuRequested();
        else if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier | Qt.ShiftModifier)) {
            if (!KeyNav.typed(root, event)) // A capital
                return;
        }
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space)
            root.activated();
        else if ([Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right].includes(event.key))
            KeyNav.arrow(root, event.key);
        else if (event.key === Qt.Key_Home || event.key === Qt.Key_End)
            KeyNav.focus(KeyNav.endCover(root, event.key === Qt.Key_End));
        else if (!KeyNav.typed(root, event))
            return;
        event.accepted = true;
    }
    Shortcut { // As a focused item hands Tab to Qt's own order before a Keys handler sees it
        sequences: ["Tab"]
        enabled: root.activeFocus
        onActivated: KeyNav.tabPast(root, true)
    }
    Shortcut {
        sequences: ["Shift+Tab"]
        enabled: root.activeFocus
        onActivated: KeyNav.tabPast(root, false)
    }
    FocusRing {
        targetRadius: background.radius
        inside: true // Covers sit plate to plate
    }

    StateSurface { // Its corner concentric with the cover's
        id: background
        anchors.fill: parent
        contentRadius: Tokens.shape.medium
        padding: root.captioned ? Tokens.space.inset.medium : Tokens.space.inset.small // A label's room round a name, a picture's round a picture alone
        label: root.captioned ? subtitle : null
        selected: root.selected
        pressed: root.pressed

        ColumnLayout {
            anchors.fill: parent
            spacing: 0

            Item {
                id: coverContainer
                Layout.fillHeight: true
                Layout.fillWidth: true

                Loader {
                    active: cover.status === Image.Ready
                    opacity: cover.opacity
                    anchors.fill: cover
                    sourceComponent: StyledRectangularShadow {
                        target: cover
                        anchors.fill: undefined
                        radius: Tokens.shape.medium
                    }
                }

                // A soft tile the cover's size while its picture comes, under it as it fades in; the item's icon only
                // when there's no picture to come.
                Rectangle {
                    anchors.fill: parent
                    visible: cover.opacity < 1
                    radius: Tokens.shape.medium
                    color: Tokens.seeThrough.surfaceContainer
                    MaterialSymbol {
                        anchors.centerIn: parent
                        visible: !root.hasCover || cover.status === Image.Error
                        text: root.icon
                        iconSize: Appearance.font.pixelSize.hugeass
                        color: Tokens.color.subtext
                    }
                }

                Image {
                    id: cover
                    objectName: "coverPicture"
                    asynchronous: true
                    opacity: cover.status === Image.Ready ? 1 : 0
                    visible: cover.opacity > 0
                    Behavior on opacity {
                        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                    }
                    anchors.fill: parent
                    source: !root.hasCover || !root.asked ? "" : root.item.cover.includes("://") ? root.item.cover : "file://" + root.item.cover
                    sourceSize: root.coverSourceSize
                    fillMode: Image.PreserveAspectCrop
                    clip: true
                    layer.enabled: true
                    layer.effect: OpacityMask {
                        maskSource: Rectangle {
                            width: coverContainer.width
                            height: coverContainer.height
                            radius: Tokens.shape.medium
                        }
                    }
                }

                Rectangle { // A video's mark, on the picture's corner, as the file picker's
                    visible: root.item.video === true
                    anchors {
                        right: parent.right
                        top: parent.top
                        margins: Tokens.space.inset.small
                    }
                    implicitWidth: videoMark.implicitWidth + Tokens.space.inset.small
                    implicitHeight: implicitWidth
                    radius: height / 2
                    color: ColorUtils.transparentize(Tokens.color.surfaceContainerHighest, 0.25)
                    MaterialSymbol {
                        id: videoMark
                        anchors.centerIn: parent
                        text: "play_arrow"
                        fill: 1
                        iconSize: Appearance.font.pixelSize.larger
                        color: Tokens.color.onSurface
                    }
                }

                Loader { // Made only for a busy cover, as PopupRow's: a grid would pay for one in each
                    anchors.centerIn: parent
                    active: root.busy
                    sourceComponent: Rectangle {
                        implicitWidth: busyMark.implicitWidth + Tokens.space.inset.small
                        implicitHeight: implicitWidth
                        radius: height / 2
                        color: ColorUtils.transparentize(Tokens.color.surfaceContainerHighest, 0.25)
                        LoadingIndicator {
                            id: busyMark
                            objectName: "coverBusy"
                            anchors.centerIn: parent
                            color: Tokens.color.onSurface
                        }
                    }
                }

                StyledProgressBar {
                    visible: (root.item.progress ?? 0) > 0 && root.item.progress < 1
                    value: root.item.progress ?? 0
                    anchors {
                        left: parent.left
                        right: parent.right
                        bottom: parent.bottom
                        margins: Tokens.space.inset.small
                    }
                }
            }

            StyledText {
                visible: root.captioned
                Layout.fillWidth: true
                Layout.topMargin: Tokens.space.imageLabelGap
                horizontalAlignment: Text.AlignLeft
                verticalAlignment: Text.AlignTop
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.smallie
                color: root.colText
                text: StringUtils.oneLine(root.item.title)
                Behavior on color {
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
            }

            StyledText {
                id: subtitle
                visible: root.captioned
                Layout.fillWidth: true
                Layout.topMargin: Appearance.sizes.captionMetaGap
                horizontalAlignment: Text.AlignLeft
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.smallie
                color: root.colSubtext
                text: StringUtils.oneLine(root.item.subtitle) || " "
                Behavior on color {
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
            }
        }
    }
}
