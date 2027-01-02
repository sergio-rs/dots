import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import Qt5Compat.GraphicalEffects

// A list row (shadcn's Item): a leading slot (an icon, a status dot, a poster, or any item in `leading`: a song's
// cover, a track's time), a label with an optional `subtitle` under it, a tag, a value, then its trailing buttons
// and a chevron when a tap opens something. A tappable one hovers, presses and, while `selected` (what plays now),
// shows selected as a pill does (PillState), with no ripple; a right click asks for its menu (menuRequested).
// From the keyboard (DESIGN.md, "Keyboard and focus") the rows of a surface are one list: Up, Down, Home and End
// move along them, Right and Left into a row's own buttons and back, the Menu key or Shift+F10 asks for its menu,
// and Tab leaves the list. When the row with the focus goes, the one that takes its place has it.
Item {
    id: root
    property string icon
    property bool showIconInCompact: !!root.parent?.popupRowsShowIconsInCompact
    property color dotColor: "transparent" // A status dot in place of the icon when set
    property string label
    property string spokenAs: root.label // Its buttons say it after their own name (PopupButton)
    property int labelLines: 1 // Lines the label wraps onto before it is cut short (a task's title, a step: 2)
    property string subtitle
    property int subtitleLines: 1 // Likewise for the subtitle (a message's body: 2)
    property string subtitleShort // Its short form, said instead where the whole one-line subtitle doesn't fit
    // What the row holds under its text, on the text's own start and inside its container (a message's actions)
    property alias below: belowSlot.data
    property bool showsBelow: belowSlot.children.length > 0 // A Repeater there is a child too: say it while it makes none
    readonly property bool textCut: labelText.truncated || subtitleText.truncated // Its whole text then on hover, by whoever shows it
    property string tag
    property color tagColor: root.selected ? Tokens.color.onSecondaryContainer : Tokens.color.onSurfaceVariant
    property string value
    readonly property real valueRoom: 170 - (root.iconSlotWidth - Appearance.sizes.rowIconSlot) // Past it the value is cut short
    property bool strong: false
    property bool selected: false
    property bool picks: false // One of a list to pick from, `selected` while chosen: a screen reader says which are
    property color selectedFill: Tokens.color.secondaryContainer // A main switch's while on, the Pixel's stronger primaryContainer
    property color labelColor: root.selected ? Tokens.color.onSecondaryContainer : root.muted ? Tokens.color.subtext : Tokens.color.onSurface
    readonly property color metaColor: root.selected ? Tokens.color.onSecondaryContainer : Tokens.color.subtext
    property color iconColor: Tokens.color.onSurfaceVariant
    property bool muted: false
    property bool tappable: false // A tap opens what the row summarises
    property bool keyStop: root.tappable // The keys land on it; set on a row a tap does nothing to (a song to move, the pick in use)
    property bool expandable: false // A tap unfolds something in place, there while `expanded`: a screen reader says so, and which
    property bool expanded: false
    property string spokenAfter // What only a screen reader is told, after the rest (a song's place in the list it is moved in)
    readonly property bool hovered: root.tappable && plate.hovered // Under the pointer, for what a row shows only then
    property bool showChevron: root.tappable
    property string chevron // Another glyph in the chevron's place: "expand_more" on a row that unfolds in place
    property alias trailing: trailingSlot.data
    property bool trailingOverValue: false // They take the value's place as they show, whoever shows them fading it (valueOpacity)
    property alias valueOpacity: valueText.opacity
    property alias leading: leadingSlot.data
    // A cover in place of the icon (a series' poster), in a poster's slot; the icon stands in while it
    // has none. Every row of a list with posters has the slot, so their labels keep one column: a section's
    // posterColumn gives it to all of its rows.
    property bool posterSlot: !!root.parent?.popupRowsPosterSlot
    property string poster: "" // A file's path, or an address
    // How far into it (0 to 1), none at 0: a bar along the poster's foot in a poster row, so the row keeps its two
    // lines' height, or else under its text
    property real progress: 0
    property bool busy: false // On its way: the loading indicator in the icon's place
    signal tapped()
    signal menuRequested()
    readonly property alias plate: plate
    // A row of a segmented group is a filled container, tappable or not; only a tappable one answers the pointer
    // and takes the focus ring, on the container's own shape. Its place in the group comes from the PopupSection
    // it is in; a list view's delegate sets it from its index instead, as its rows are built lazily.
    readonly property bool popupSegment: true
    property bool segmented: !!root.parent?.popupRowsSegmented
    property bool first: root.parent?.popupFirstSegment === root
    property bool last: root.parent?.popupLastSegment === root
    // A selected row keeps the corners its place in the group gives it and says so only by its fill; a row off the
    // list (the playlist editor's while dragged) rounds all over, an end's corners following its place at once
    property real roundness: 0
    Behavior on roundness {
        animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
    }
    readonly property real selectedRadius: Tokens.shape.extraSmall + (Tokens.shape.largeIncreased - Tokens.shape.extraSmall) * root.roundness
    readonly property real segmentTopRadius: root.first ? Tokens.shape.largeIncreased : root.selectedRadius
    readonly property real segmentBottomRadius: root.last ? Tokens.shape.largeIncreased : root.selectedRadius
    // What sits in the row's leading place (a cover, a poster) is concentric with the group's end corners: their
    // radius less the inset to it, the nearer of its side and its top
    function leadingRadius(itemHeight) {
        return Math.max(Tokens.shape.extraSmall, Tokens.nested(Tokens.shape.largeIncreased, Math.min(root.sidePadding, (root.height - itemHeight) / 2)));
    }
    // The focus is on the row or one of its buttons: the surface it is in then, and its place among its rows
    readonly property bool holdsFocus: root.keyStop && KeyNav.within(root.Window.activeFocusItem, root)
    property Item heldTop: null
    property int heldAt: -1
    property Item heldButton: null // The one of its buttons the focus is on or was last
    readonly property Item focused: root.holdsFocus ? root.Window.activeFocusItem : null
    onFocusedChanged: if (root.focused) root.heldButton = root.focused === plate ? null : root.focused
    // A button that hides keeps the focus, where one that goes off drops it
    readonly property bool buttonHid: root.visible && root.focused !== null && !root.focused.visible
    onButtonHidChanged: if (root.buttonHid && KeyNav.shown) Qt.callLater(KeyNav.recover, root.heldTop, root.heldAt, root, root.heldButton)
    onHoldsFocusChanged: {
        if (root.holdsFocus) {
            root.heldTop = KeyNav.top(root);
            root.heldAt = KeyNav.rows(root).indexOf(root);
            Qt.callLater(KeyNav.arrived, root.Window.activeFocusItem); // Later: Qt says why the focus came only after it has
        } else if (KeyNav.shown && root.heldTop) {
            Qt.callLater(KeyNav.recover, root.heldTop, root.heldAt, root, root.heldButton); // Once the list has settled
        }
    }
    // A Repeater's row goes with the focus still on it, as a hidden one keeps it; a list view's loses it first
    onVisibleChanged: {
        if (!root.visible && root.holdsFocus && KeyNav.shown)
            Qt.callLater(KeyNav.recover, root.heldTop, root.heldAt, root);
        else if (root.visible && root.fadesIn && PopupStyle.settled(root))
            appear.restart();
    }
    // Arriving in a popup that's open, it fades in as the card grows to take it, as a section does; a list view's row
    // is built as it's scrolled to, not arriving, so it shows at once
    readonly property bool fadesIn: !root.ListView.view && !root.parent?.ListView.view // Or a Loader's, the list view's own delegate
    Component.onCompleted: if (root.visible && root.fadesIn && PopupStyle.settled(root)) appear.restart()
    FadeIn {
        id: appear
        target: root
    }
    Component.onDestruction: if (root.holdsFocus && KeyNav.shown) Qt.callLater(KeyNav.recover, root.heldTop, root.heldAt, null)
    // Shortcuts, as a focused control hands Tab to Qt's own order before any Keys handler above it sees it
    Shortcut {
        sequences: ["Tab"]
        enabled: root.holdsFocus
        onActivated: KeyNav.tabPast(root.Window.activeFocusItem, true)
    }
    Shortcut {
        sequences: ["Shift+Tab"]
        enabled: root.holdsFocus
        onActivated: KeyNav.tabPast(root.Window.activeFocusItem, false)
    }
    Keys.onPressed: event => {
        const sideways = event.key === Qt.Key_Left || event.key === Qt.Key_Right;
        // A row that does nothing still takes the arrows from its own buttons (a question's answers), those under its
        // text first, as they come first in reading order
        const arrow = sideways || event.key === Qt.Key_Up || event.key === Qt.Key_Down;
        const buttons = KeyNav.focusables(belowSlot).concat(KeyNav.focusables(trailingSlot));
        if (!root.keyStop && !(arrow && buttons.some(button => button.activeFocus)))
            return;
        if (event.key === Qt.Key_Menu || event.key === Qt.Key_F10 && event.modifiers === Qt.ShiftModifier) {
            root.menuRequested();
            event.accepted = true;
            return;
        }
        if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier | Qt.ShiftModifier)) {
            event.accepted = KeyNav.typed(root, event); // A capital
            return;
        }
        if (sideways) {
            const stops = (root.keyStop ? [plate] : []).concat(buttons);
            const at = stops.findIndex(stop => stop.activeFocus);
            if (at >= 0)
                KeyNav.focus(stops[at + (event.key === Qt.Key_Right ? 1 : -1)]);
            event.accepted = at >= 0; // The row's own even at its ends
            return;
        }
        // The keys are the list's even at its ends, where they do nothing rather than scroll what is behind
        if (event.key === Qt.Key_Up || event.key === Qt.Key_Down)
            KeyNav.arrow(root, event.key);
        else if (event.key === Qt.Key_Home || event.key === Qt.Key_End)
            KeyNav.focus(KeyNav.endRow(root, event.key === Qt.Key_End).plate);
        else if (!KeyNav.typed(root, event))
            return;
        event.accepted = true;
    }
    readonly property bool hasLeading: leadingSlot.children.length > 0
    readonly property int popupStyle: PopupStyle.of(root)
    readonly property bool compact: root.popupStyle === PopupFrame.Compact
    readonly property color dot: root.dotColor.a > 0 ? root.dotColor : root.compact && root.tag.length > 0 ? root.tagColor : "transparent"
    readonly property bool showsIcon: (!root.compact || root.showIconInCompact) && root.icon.length > 0 && root.dot.a === 0
    readonly property bool hasMark: root.showsIcon || root.busy || root.dot.a > 0
    readonly property bool hasIconSlot: !root.hasLeading && (root.posterSlot || root.busy || root.hasMark || !!root.parent?.popupRowsHaveMarks)
    readonly property real iconSlotWidth: root.posterSlot ? Appearance.sizes.rowPosterWidth : Appearance.sizes.rowIconSlot
    // A row's plate past its text; a sidebar page's list, outside any PopupSection, sets popupRowInset itself
    property real sidePadding: root.parent?.popupRowInset ?? (root.tappable ? Appearance.sizes.rowPadding : 0)
    readonly property real labelInset: root.sidePadding + (root.hasLeading ? leadingSlot.width + row.spacing : root.hasIconSlot ? root.iconSlotWidth + row.spacing : 0)
    Layout.fillWidth: true
    Layout.leftMargin: -(root.parent?.popupRowOutdent ?? 0)
    Layout.rightMargin: -(root.parent?.popupRowOutdent ?? 0)
    implicitWidth: row.implicitWidth + 2 * sidePadding
    // A segmented row is the Pixel's list item at the desktop's compact density (listRowHeight), at its 16 and 14 px
    // text, unless what it holds needs more; a compact one keeps the shell's density, its text 12 from its edges.
    readonly property bool pixelRow: root.segmented && !root.compact
    readonly property real lineHeight: Math.max(row.implicitHeight + 2 * Appearance.sizes.settingsRowVerticalPadding,
        root.pixelRow ? (root.subtitle.length > 0 ? Appearance.sizes.listRowTwoLineHeight : Appearance.sizes.listRowHeight) : 0,
        root.segmented ? texts.implicitHeight + 2 * (root.pixelRow ? Appearance.sizes.settingsRowVerticalPadding : Appearance.sizes.groupRowVerticalPadding) : 0)
    // What's below sits in the row's bottom padding, its buttons' own room making the gap under it
    readonly property real targetHeight: root.showsBelow ? root.lineHeight - Appearance.sizes.settingsRowVerticalPadding + belowSlot.implicitHeight + Appearance.sizes.sectionItemSpacing
        : root.lineHeight
    // A row that opens on a tap (an event's details) grows to them as a notification expands, what's below fading in;
    // rows whose buttons are always there keep their height as it is
    property bool easesBelow: false
    implicitHeight: root.targetHeight
    Behavior on implicitHeight {
        enabled: root.easesBelow
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    clip: root.easesBelow && Math.abs(root.implicitHeight - root.targetHeight) > 0.5

    StateSurface { // Solid, as the card under it is (Tokens.seeThrough carries the content transparency)
        z: -1
        visible: root.segmented
        anchors.fill: parent
        topLeftRadius: root.segmentTopRadius
        topRightRadius: root.segmentTopRadius
        bottomLeftRadius: root.segmentBottomRadius
        bottomRightRadius: root.segmentBottomRadius
        restColor: Tokens.color.surfaceContainerHigh
        selectedColor: root.selectedFill
        selected: root.selected
        selectedContentColor: Tokens.color.onSurface
        hovered: root.tappable && plate.hovered
        pressed: root.tappable && plate.down
    }
    Binding {
        when: root.segmented
        plate.focusRing.topLeftRadius: root.segmentTopRadius
        plate.focusRing.topRightRadius: root.segmentTopRadius
        plate.focusRing.bottomLeftRadius: root.segmentBottomRadius
        plate.focusRing.bottomRightRadius: root.segmentBottomRadius
    }
    RippleButton { // Hovered in the icon button's state layer (PillState), which shows on the card where end-4's layer hover barely did
        id: plate
        z: -0.5 // Under the row's own content
        visible: root.keyStop
        pointingHandCursor: root.tappable
        anchors.fill: parent
        buttonRadius: Tokens.shape.small // A plain row's plate (segmented: false); a segmented row's ring takes the container's corners
        focusRingInside: true
        Accessible.name: StringUtils.spoken([root.label, root.tag, root.subtitle, root.value, root.spokenAfter])
        Accessible.expandable: root.expandable
        Accessible.expanded: root.expanded
        Accessible.selectable: root.picks
        Accessible.selected: root.picks && root.selected
        background: Item {
            PillState {
                visible: root.tappable && !root.segmented
                pill: plate
                width: parent.width
                height: parent.height
                radius: plate.buttonRadius
                panelOpen: root.selected
            }
        }
        onClicked: if (root.tappable) root.tapped()
        altAction: () => root.menuRequested()
    }
    RowLayout {
        id: row
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: root.showsBelow ? root.lineHeight : parent.height
        anchors.leftMargin: root.sidePadding
        anchors.rightMargin: root.sidePadding
        spacing: root.segmented ? Appearance.sizes.groupRowIconGap : Appearance.sizes.settingsRowGap
        Row {
            id: leadingSlot
            // What sits here is concentric with the group's end corners: their radius less the inset to it
            readonly property real popupLeadingRadius: root.leadingRadius(leadingSlot.height)
            visible: root.hasLeading
            spacing: Appearance.sizes.iconTextSpacing
            Layout.alignment: Qt.AlignVCenter
        }
        Item {
            visible: root.hasIconSlot
            implicitWidth: root.iconSlotWidth
            implicitHeight: root.posterSlot ? Appearance.sizes.rowPosterHeight : Appearance.font.pixelSize.normal
            Item { // The poster and its progress, round as end-4's media covers are (BooruImage), through one mask
                id: posterFrame
                anchors.fill: parent
                visible: root.posterSlot
                layer.enabled: posterImage.visible || posterProgress.visible
                layer.effect: OpacityMask {
                    maskSource: Rectangle {
                        width: posterFrame.width
                        height: posterFrame.height
                        radius: root.leadingRadius(posterFrame.height)
                    }
                }
                Image {
                    id: posterImage
                    anchors.fill: parent
                    // Fades in over the icon as it comes, as a cover over its tile (CoverItem): one that comes after its row doesn't pop
                    opacity: root.poster.length > 0 && status === Image.Ready ? 1 : 0
                    visible: opacity > 0
                    Behavior on opacity {
                        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                    }
                    source: !root.posterSlot || root.poster.length === 0 ? "" : root.poster.includes("://") ? root.poster : "file://" + root.poster
                    asynchronous: true
                    fillMode: Image.PreserveAspectCrop
                    sourceSize.height: Appearance.sizes.rowPosterHeight * 2
                }
                StyledProgressBar {
                    id: posterProgress
                    visible: root.progress > 0
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    value: root.progress
                }
            }
            Loader { // Made only for a busy row: the indicator works out its shapes as it's made, which every row would pay
                anchors.centerIn: parent
                active: root.busy
                sourceComponent: LoadingIndicator {
                    implicitSize: root.posterSlot ? Appearance.sizes.rowPosterWidth : Math.round(Appearance.font.pixelSize.larger * 48 / 38) // The glyph's size: the shape fills 38/48 of its box
                }
            }
            MaterialSymbol {
                anchors.centerIn: parent
                visible: root.showsIcon && !root.busy && posterImage.opacity < 1
                z: -1 // Under the poster, which fades in over it
                text: root.icon
                iconSize: Appearance.font.pixelSize.larger
                color: root.iconColor
            }
            Rectangle {
                anchors.centerIn: parent
                visible: root.dot.a > 0
                implicitWidth: root.compact ? 5 : 8
                implicitHeight: implicitWidth
                radius: Tokens.shape.full
                color: root.dot
            }
        }
        ColumnLayout {
            id: texts
            Layout.fillWidth: true
            Layout.minimumWidth: 80
            Layout.preferredWidth: Layout.minimumWidth
            spacing: 0
            StyledText {
                id: labelText
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignLeft
                elide: Text.ElideRight
                wrapMode: root.labelLines > 1 ? Text.Wrap : Text.NoWrap
                maximumLineCount: root.labelLines > 1 ? root.labelLines : Math.pow(2, 31) - 1 // Qt's own no limit: one line by NoWrap
                text: root.labelLines > 1 ? root.label : StringUtils.oneLine(root.label)
                font.pixelSize: root.compact ? Appearance.font.pixelSize.smallie : root.pixelRow ? Appearance.font.pixelSize.normal : Appearance.font.pixelSize.small
                font.weight: root.strong || (root.compact && root.tag.length > 0) ? Font.DemiBold : Font.Normal
                color: root.labelColor
            }
            StyledText {
                id: subtitleText
                visible: root.subtitle.length > 0
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignLeft
                elide: Text.ElideRight
                wrapMode: root.subtitleLines > 1 ? Text.Wrap : Text.NoWrap
                maximumLineCount: root.subtitleLines > 1 ? root.subtitleLines : Math.pow(2, 31) - 1
                text: root.subtitleLines > 1 ? root.subtitle
                    : StringUtils.oneLine(root.subtitleShort.length === 0 || wholeSubtitle.advanceWidth <= subtitleText.width ? root.subtitle : root.subtitleShort)
                TextMetrics {
                    id: wholeSubtitle
                    font: subtitleText.font
                    text: root.subtitleShort.length > 0 ? StringUtils.oneLine(root.subtitle) : "" // Measured only with a short form
                }
                font.pixelSize: root.pixelRow ? Appearance.font.pixelSize.summary : Appearance.font.pixelSize.smallie
                color: root.metaColor
            }
            StyledProgressBar {
                visible: root.progress > 0 && !root.posterSlot
                Layout.fillWidth: true
                Layout.topMargin: Appearance.sizes.sectionItemSpacing
                value: root.progress
            }
        }
        PopupBadge {
            visible: !root.compact && root.tag.length > 0
            text: root.tag
            dot: false
            tint: root.tagColor
        }
        StyledText { // A poster's extra width comes out of its room, so a row with one is no wider than one without
            id: valueText
            visible: root.value.length > 0
            Layout.maximumWidth: root.valueRoom
            Layout.rightMargin: root.trailingOverValue && trailingSlot.visible ? -row.spacing : 0
            elide: Text.ElideRight
            text: StringUtils.oneLine(root.value)
            font.pixelSize: root.compact ? Appearance.font.pixelSize.smallie : Appearance.font.pixelSize.small
            color: root.metaColor
        }
        Row {
            id: trailingSlot
            visible: children.length > 0
            Layout.leftMargin: root.trailingOverValue ? -trailingSlot.implicitWidth : 0 // In no room of its own: the value takes back the gap before it
            Layout.alignment: Qt.AlignVCenter
        }
        MaterialSymbol {
            visible: root.showChevron
            text: root.chevron || (root.LayoutMirroring.enabled ? "chevron_left" : "chevron_right")
            iconSize: root.compact ? Appearance.font.pixelSize.normal : Appearance.font.pixelSize.larger
            color: Tokens.color.subtext
        }
    }
    ColumnLayout { // Under the whole row, from its text's start to its end (declared after it: callers find the row as the first laid-out child)
        id: belowSlot
        visible: root.showsBelow || root.easesBelow && root.implicitHeight > root.lineHeight + 0.5 // Until a closing row has folded
        enabled: root.showsBelow // Not while a closing row folds
        opacity: root.showsBelow ? 1 : 0
        Behavior on opacity {
            enabled: root.easesBelow
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
        x: root.labelInset
        y: root.lineHeight - Appearance.sizes.settingsRowVerticalPadding
        width: root.width - root.labelInset - root.sidePadding
        spacing: 0
    }
}
