import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// The way back from a view opened inside a card, as an opened album's: the back arrow top left, then the view's
// name and a note. A card's See all page has it (PopupPages), and so has a view another card opened in its place
// (PopupFrame's cameFrom). Escape and the mouse's back button do what the arrow does.
RowLayout {
    id: root
    property string label
    property string note
    readonly property alias button: backButton
    signal back()
    // On the card's content edge, as the Pixel's Settings put a page's back arrow and title, its rows further in inside
    // their groups: the arrow's glyph centred where a PopupHeader's icon is and the name on its title's column, so a
    // detail's two top lines read as one block. The button's own room past its glyph reaches out on either side.
    // onRowColumns is the other place for it: the arrow where a row's leading icon is and the name where a
    // row's text starts (a compact card's rows the shell's dense ones, any other's the segmented groups').
    property bool onRowColumns: false
    readonly property real headerIcon: Appearance.sizes.iconSizeFor(Appearance.font.pixelSize.large) // PopupHeader's
    // From it to what it heads: a group's gap, so it reads as the view's bar rather than glued to the first row
    readonly property real gapBelow: Tokens.space.groupGap
    readonly property bool compact: PopupStyle.of(root) === PopupFrame.Compact
    readonly property real iconInset: !root.onRowColumns ? (root.headerIcon - Appearance.sizes.rowIconSlot) / 2
        : root.compact ? Appearance.sizes.rowPadding : Appearance.sizes.groupRowSidePadding
    readonly property real textInset: !root.onRowColumns ? root.headerIcon + Appearance.sizes.sectionSpacing
        : root.compact ? Appearance.sizes.rowPadding + Appearance.sizes.rowIconSlot + Appearance.sizes.iconTextSpacing
        : Appearance.sizes.groupRowTextInset
    readonly property real buttonOverhang: (backButton.implicitWidth - Appearance.sizes.rowIconSlot) / 2
    spacing: root.textInset - root.iconInset - Appearance.sizes.rowIconSlot - root.buttonOverhang

    PopupButton {
        id: backButton
        Layout.leftMargin: root.iconInset - root.buttonOverhang
        objectName: "backButton"
        variant: "icon"
        symbol: "arrow_back"
        tint: Tokens.color.onSurfaceVariant
        tip: Translation.tr("Back")
        onClicked: root.back()
    }
    PopupHeading {
        objectName: "pageHeading"
        Layout.fillWidth: true
        label: root.label
        note: root.note
    }
}
