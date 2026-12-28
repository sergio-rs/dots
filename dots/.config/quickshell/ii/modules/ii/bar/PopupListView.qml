import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// A scrolling list of a sidebar tab or a card: its rows a segmented group (PopupRow, each taking its ends from its
// index), Tokens.space.connectedGap apart, fading out toward an edge with more past it (StyledListView's EdgeFade).
// The row with the focus is its current one (KeyNav.hold), kept however far it is scrolled.
StyledListView {
    id: root
    clip: true
    popin: false
    spacing: Tokens.space.connectedGap
    readonly property bool keepsFocused: true
    property int held: -1
}
