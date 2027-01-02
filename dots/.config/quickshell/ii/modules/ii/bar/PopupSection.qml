import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// One part of a bar popup or a sidebar tab: a heading with a note on its right, then its rows as a list (Pixel's
// segmented group, unless segmented is false).
// The heading and a segmented group's containers share the panel's content edge, as wide as a search field or a grid
// of figures on it, the rows' text groupRowSidePadding inside and the heading groupHeadingInset in from that edge, as Pixel's. Rows with no container of their own (segmented: false) keep
// their text on the edge instead, their hover plate reaching popupRowInset past it on either side in a panel that
// insets its content (PopupStyle.insetsContent).
ColumnLayout {
    id: root
    property string label
    property string note
    property alias noteBeside: heading.noteBeside
    property string rule // What holds for all its rows, in few words: on a line of its own under the heading, which it never widens
    property bool showIconsInCompact: false
    property bool posterColumn: false // Every row keeps a poster's slot, so their labels line up with the poster rows'
    // Pixel's segmented group (DESIGN.md): each row a filled container of its own, 2 apart, the group's outer
    // corners large and the ones between rows small.
    property bool segmented: true
    readonly property bool keyGroup: true // One stop for Tab (KeyNav.group)
    readonly property bool outdentsRows: !root.segmented && PopupStyle.insetsContent(root)
    property real rowInset: root.segmented ? Appearance.sizes.groupRowSidePadding
        : root.outdentsRows ? Appearance.sizes.popupRowInset
        : body.popupRowsHaveActions ? Appearance.sizes.rowPadding : 0
    default property alias rows: body.data
    property alias headingTrailing: heading.trailing
    readonly property int popupStyle: PopupStyle.of(root)
    Layout.fillWidth: true
    Layout.fillHeight: false // The filler at the end would otherwise make the section take a parent layout's spare height
    // Rows in containers under the heading, or tiles (HomeTiles), not a shelf of covers, chips or a note, which sit on
    // the edge itself
    readonly property bool grouped: root.segmented && (body.popupFirstSegment !== null
        || body.visible && body.children.some(item => item.visible && item.popupTiles === true))
    spacing: 0 // The heading's gap is the body's top margin, so the filler at the end adds none

    // The group's first or last row shown, looked for from that end, so a row added past it costs one look. A piece
    // that holds rows of its own (PopupStateRows, PopupRowLoader) gives them in popupOwnSegments.
    function segmentEnd(last) {
        if (!body.visible)
            return null;
        const items = body.children;
        for (let i = 0; i < items.length; i++) {
            const item = items[last ? items.length - 1 - i : i];
            const own = !item.visible ? [] : item.popupOwnSegments ?? (item.popupSegment === true ? [item] : []);
            if (own.length > 0) {
                // A keyed list moves a kept row among the others, which nothing announces either: the end's own
                // place is read, so the ends are looked for again once it is no longer there
                void item.y;
                return own[last ? own.length - 1 : 0];
            }
        }
        return null;
    }

    // What a PopupStateRows among the rows says of its source (what shows is old, and from when), in the heading:
    // whole where it fits beside the whole label, else its short form, else on a line of its own under the heading
    readonly property string stateNote: body.popupStateNote
    readonly property string stateNoteShown: wholeNote.advanceWidth <= heading.noteRoom ? root.stateNote
        : shortNote.advanceWidth <= heading.noteRoom ? body.popupStateNoteShort : ""
    readonly property bool stateNoteBelow: root.stateNote.length > 0 && root.stateNoteShown.length === 0
    TextMetrics {
        id: wholeNote
        font: heading.noteFont
        text: root.stateNote
    }
    TextMetrics {
        id: shortNote
        font: heading.noteFont
        text: body.popupStateNoteShort
    }

    // Appearing in a popup that's open (its rows arrived after it), it fades in as the card grows to
    // take it (PopupFrame.animateChanges); opening the popup shows it at once.
    onVisibleChanged: if (root.visible && PopupStyle.settled(root)) appear.restart()
    FadeIn {
        id: appear
        target: root
    }

    PopupHeading {
        id: heading
        visible: root.label.length > 0 || root.note.length > 0 || root.stateNote.length > 0
        Layout.fillWidth: true
        // A state note never widens the card it arrives in, nor cuts the label: only the label asks for width
        Layout.preferredWidth: root.stateNote.length > 0 ? heading.labelWidth : -1
        Layout.leftMargin: root.grouped ? Appearance.sizes.groupHeadingInset : 0
        Layout.rightMargin: Layout.leftMargin
        label: root.label
        note: root.stateNote.length === 0 ? root.note : root.stateNoteBelow ? "" : root.stateNoteShown // That what shows is old comes first
    }
    StyledText { // The state note where not even its short form fits beside the label, else the section's rule
        visible: text.length > 0
        Layout.fillWidth: true
        Layout.preferredWidth: 0
        Layout.leftMargin: heading.Layout.leftMargin
        Layout.rightMargin: heading.Layout.leftMargin
        wrapMode: Text.Wrap
        text: root.stateNoteBelow ? root.stateNote : root.rule
        font: heading.noteFont
        color: Tokens.color.subtext
    }
    ColumnLayout {
        id: body
        readonly property bool popupRowsShowIconsInCompact: root.showIconsInCompact
        readonly property bool popupRowsPosterSlot: root.posterColumn
        readonly property real popupRowInset: root.rowInset
        readonly property real popupRowOutdent: root.outdentsRows ? root.rowInset : 0
        // What looks through the rows asks first whether the section shows: hidden, so is each of them, and a page of 3,000
        // going looked through them all again for each one, 8 s in all
        readonly property bool popupRowsHaveMarks: body.visible && children.some(item => item.visible && item.hasMark === true)
        // What a PopupStateRows among them says of its source: what shows is from before, and from when
        readonly property Item popupStateRows: children.find(item => item.popupStateNote?.length > 0) ?? null
        readonly property string popupStateNote: body.popupStateRows?.popupStateNote ?? ""
        readonly property string popupStateNoteShort: body.popupStateRows?.popupStateNoteShort ?? ""
        readonly property bool popupRowsHaveActions: body.visible && children.some(item => item.visible && item.tappable === true)
        readonly property bool popupRowsSegmented: root.segmented
        // Typed, so a row's binding wakes only when an end changes hands (PopupRow's first and last)
        // A Repeater adds a row at the end of the children and only then moves it to its place, which nothing
        // announces: the ends are looked for again once it has (restacked), or a viewer who arrives above the
        // group's first row would take its last row's corners.
        property int restacked: 0
        onChildrenChanged: Qt.callLater(() => body.restacked++)
        readonly property Item popupFirstSegment: root.segmented ? (body.restacked, root.segmentEnd(false)) : null
        readonly property Item popupLastSegment: root.segmented ? (body.restacked, root.segmentEnd(true)) : null
        visible: body.children.length > 0
        Layout.fillWidth: true
        Layout.topMargin: heading.visible ? (root.grouped ? Appearance.sizes.groupHeadingGap : Appearance.sizes.sectionTitleGap) : 0
        spacing: root.segmented ? Tokens.space.connectedGap : 0
    }
    // Given more height than its rows (a fold closing, HomeSection), the section keeps them at its top: a layout
    // would spread them over it
    Item {
        Layout.fillHeight: true
    }
}
