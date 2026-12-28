import QtQuick
import qs.modules.common

// Material 3's split button: an action and, 2 apart, the menu of what else can be done with it, where a button used to
// sit beside a ⋮. Two ConnectedButtons in one `variant` and `size` of ButtonVariants, their shared corners extra small
// and pressing out to small; the menu half is square, so while its menu is open (`menuOpen`) it is round all over in
// the selected fill, as androidx's checked trailing button is. Its arrow doesn't turn: a turned glyph wobbles
// (CLAUDE.md), and the round fill already says the menu is open. `clicked` is the action; `menuRequested(item)` gives
// the menu half, to open the menu beside.
Row {
    id: root
    property string variant: "tonal"
    property string size: root.label.length === 0 ? "xsmall" : "small"
    property string symbol
    property bool symbolFilled: false
    property string label
    property string tip
    property string menuTip
    property string about // Which one it is, as RippleButton's
    property bool menuOpen: false
    readonly property alias menuButton: menuHalf
    signal clicked
    signal menuRequested(Item item)
    spacing: ButtonVariants.connected.gap

    ConnectedButton {
        objectName: "splitAction"
        look: ButtonVariants.variants[root.variant]
        size: root.size
        roundStart: true
        inner: ButtonVariants.connected.split.inner
        innerPressed: ButtonVariants.connected.split.innerPressed
        symbol: root.symbol
        symbolFilled: root.symbolFilled
        label: root.label
        tip: root.tip
        about: root.about
        onClicked: root.clicked()
    }
    ConnectedButton {
        id: menuHalf
        objectName: "splitMenu"
        look: ButtonVariants.variants[root.variant]
        size: root.size
        roundEnd: true
        selected: root.menuOpen
        selectedFill: false
        inner: ButtonVariants.connected.split.inner
        innerPressed: ButtonVariants.connected.split.innerPressed
        symbol: "keyboard_arrow_down"
        tip: root.menuTip
        about: root.about
        onClicked: root.menuRequested(menuHalf)
    }
}
