import qs.modules.common.functions
import QtQuick
import qs.modules.common
import qs.modules.common.widgets

// A bar pill: a RippleButton whose shape is the pills' fill (PillState), drawn from ButtonVariants as a clear icon
// button (hover and press colours, the selected one while its popup or list is open; never for a sidebar, whose own tabs
// or page show it's open) that squares off to its
// pressed corner while held and (with fork.json's appearance.shrinkOnPress) pulls in as every other button does. Its
// content and its popup are its children; a popup's hoverTarget reads containsMouse. A click is onClicked, a right
// click altAction (on press, as on any RippleButton).
RippleButton {
    id: root
    readonly property bool containsMouse: root.hovered
    // What it is and what it shows, for a screen reader: "Updates, 5"
    property string what
    property string reading
    Accessible.name: StringUtils.spoken([root.what, root.reading])
    // The list the pill opens is up (the tray's): it shows open, as while its popup is.
    property alias panelOpen: pillState.panelOpen
    readonly property alias barStop: pillState // BarKeys
    readonly property var look: ButtonVariants.variants.icon
    readonly property real restShape: pillState.height / 2
    property real held: root.down ? 1 : 0 // Eased, as PopupButton's, so only the press moves the shape
    Behavior on held {
        id: heldMotion
        NumberAnimation {
            duration: heldMotion.targetValue > 0 ? Tokens.motion.press.duration : Tokens.motion.release.duration // Lets go quicker than it comes; the target, as down's other bindings may not have run yet
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    padding: 0
    opacity: 1 // A pill turned off inside a card (Resources in Actions') still looks like a pill
    focusPolicy: Qt.NoFocus
    background: Item {
        PillState {
            id: pillState
            pill: root
            radius: root.restShape + (Math.min(ButtonVariants.sizes.xsmall.pressedShape, root.restShape) - root.restShape) * root.held
            colHover: root.look.hover
            colPressed: root.look.press
            colOpen: ButtonVariants.selected.container
            colOpenHover: ButtonVariants.selected.hover
            colOpenPressed: ButtonVariants.selected.press
        }
    }
    contentItem: Item {}
}
