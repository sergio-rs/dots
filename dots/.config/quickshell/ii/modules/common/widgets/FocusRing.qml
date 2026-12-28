import qs.modules.common
import qs.modules.common.functions
import QtQuick

// The keyboard's mark on the control it is on: Material 3's focus indicator, 2px of the secondary
// colour 2px outside the control's own edge, following its rounding.  Only after the keyboard
// moved the focus there (KeyNav.shown), or Qt's own Tab did (a control's `visualFocus`, or its
// `focusReason`); a click
// hides it.  Put it in the control; `inside` draws it on the control's edge instead, where outside
// would be cut off (a row as wide as its clipped list).
Rectangle {
    id: ring
    property Item target: parent
    property Item holder: target // What has the focus: the list itself, for the ring on its current row
    property real targetRadius: Tokens.shape.none
    // Each side's own rounding, for a control rounded differently at each end (a segmented button).
    property real leftRadius: targetRadius
    property real rightRadius: targetRadius
    property bool inside: false
    // What counts as the focus being on it: its target's own, or a list's cursor on a row (the
    // list has the focus, and draws the ring on its current row).
    property bool active: !!holder && holder.activeFocus
    readonly property real gap: inside ? 0 : 4
    // Qt's own Tab onto a text field, which has no `visualFocus` but does say why it has the focus.
    readonly property bool byTab: !!holder && (holder.focusReason === Qt.TabFocusReason || holder.focusReason === Qt.BacktabFocusReason)
    readonly property bool shown: active && KeyNav.clicked !== holder && ((KeyNav.shown && target.Window.window === KeyNav.window) || !!holder.visualFocus || byTab)
    onActiveChanged: if (!ring.active && KeyNav.clicked === ring.holder) KeyNav.clicked = null
    onShownChanged: if (ring.shown && !KeyNav.still) KeyNav.reveal(ring.target) // The page follows the keys, Qt's own Tab too

    anchors.fill: target
    anchors.margins: -gap
    topLeftRadius: Tokens.concentric(leftRadius, gap)
    bottomLeftRadius: Tokens.concentric(leftRadius, gap)
    topRightRadius: Tokens.concentric(rightRadius, gap)
    bottomRightRadius: Tokens.concentric(rightRadius, gap)
    color: "transparent"
    border.width: 2
    border.color: Tokens.color.secondary
    z: 100
    // At once, as the key that moved it: an action from the keyboard doesn't wait on motion. The gallery sets opacity.
    opacity: shown ? 1 : 0
    visible: opacity > 0
}
