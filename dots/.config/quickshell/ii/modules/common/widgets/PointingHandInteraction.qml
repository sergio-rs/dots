import QtQuick

// The pointer rule: a pointing hand over whatever a click acts on (buttons, rows, switches, tabs,
// links), the arrow over everything else (cards that only show a tooltip, scrims, labels), the
// I-beam over text, and the drag cursors while dragging. RippleButton, GroupButton and
// ButtonMouseArea set the hand themselves; this is for a clickable that isn't one of them.
MouseArea {
    anchors.fill: parent
    onPressed: (mouse) => mouse.accepted = false
    cursorShape: Qt.PointingHandCursor
}
