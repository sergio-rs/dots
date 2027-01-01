import QtQuick
import qs
import qs.modules.common
import qs.modules.common.functions

// Where the pointer is on the bar, under a pill (its parent, a MouseArea) or a popup's button (a RippleButton): M3's
// state layers, from ButtonVariants. A hovered pill shows its content colour at .08 over clear, .10 while pressed; a
// pill whose popup a click opened (pinned) or whose list is up is secondaryContainer,
// with onSecondaryContainer's .08 and .10 over it. A popup the pointer opened by resting on the pill leaves it hovered,
// so a hover is one change and a click another. One fill eases from where it is to the
// state's colour, premultiplied, so what shows moves straight from one to the other: never a mix of two fills that is
// no state, never a dip through clear black, never lighter or darker on the way than at both ends. It presses in the
// shape's time (Tokens.motion.press, kept with Reduce motion, as colour is); every other change, letting go included,
// fades on Tokens.motion.exit, quicker than a press but not the shape's 100 ms snap: a fill that far in one frame
// reads as a jump. A button sets its own radius and hover and press colours (and open ones, on a
// card tinted from cover art), and fills its background.
Item {
    id: root
    property Item pill: parent
    readonly property bool hovered: (root.pill.containsMouse ?? root.pill.hovered ?? false) || (root.pill.forceHover ?? false) // forceHover: the gallery's
    readonly property bool pressed: root.pill.down ?? root.pill.pressed ?? false
    // What the pill or button opens is up (the tray's list, a toggled button): it shows open, as while its popup is.
    property bool panelOpen: false
    readonly property var popup: GlobalStates.activeBarPopup
    readonly property bool open: root.panelOpen || root.popup !== null && root.popup.hoverTarget === root.pill
        && root.popup.pinned === true
    property real radius: Tokens.shape.full
    // A connected segment's sides differ (ConnectedButton): its left corners and its right ones
    property real startRadius: root.radius
    property real endRadius: root.radius
    property color colHover: ButtonVariants.variants.icon.hover
    property color colPressed: ButtonVariants.variants.icon.press
    property color colOpen: ButtonVariants.selected.container
    property color colOpenHover: ButtonVariants.selected.hover
    property color colOpenPressed: ButtonVariants.selected.press

    anchors.centerIn: parent
    implicitHeight: Appearance.sizes.rowIconSlot + Appearance.sizes.barButtonPadding * 2
    implicitWidth: root.pill.width - Appearance.sizes.rowPadding * 2 > Appearance.sizes.rowIconSlot ? root.pill.width : implicitHeight

    // The state's colour. At rest, the hover colour gone clear, so the way in has the hover's own hue.
    readonly property color target: root.open ? (root.pressed ? root.colOpenPressed : root.hovered ? root.colOpenHover : root.colOpen)
        : root.pressed ? root.colPressed : root.hovered ? root.colHover : ColorUtils.transparentize(root.colHover, 1)
    property color from: root.target
    property color to: root.target
    property real progress: 1
    property bool ready: false
    property bool instant: false // A change the keys made: its colour at once (DESIGN.md, "Motion")
    Component.onCompleted: root.ready = true // Before this, the fill has no colour of its own yet (white) to ease from
    function isPress(colour) {
        return Qt.colorEqual(colour, root.colPressed) || Qt.colorEqual(colour, root.colOpenPressed);
    }
    // From the colour on screen, so a change mid-way turns round rather than starting over. Chosen by the colours,
    // not by `pressed`, as the handlers of one change run in no set order.
    onTargetChanged: {
        if (!root.ready)
            return;
        const entering = root.isPress(root.target) && !root.isPress(root.to);
        root.from = fill.color;
        root.to = root.target;
        fade.duration = root.instant ? 0 : entering ? Tokens.motion.press.settle : Tokens.motion.exit.duration;
        fade.restart();
    }
    NumberAnimation {
        id: fade
        target: root
        property: "progress"
        from: 0
        to: 1
        easing.type: Tokens.motion.press.type
        easing.bezierCurve: Tokens.motion.easeOut
    }
    Rectangle {
        id: fill
        anchors.fill: parent
        topLeftRadius: root.startRadius
        bottomLeftRadius: root.startRadius
        topRightRadius: root.endRadius
        bottomRightRadius: root.endRadius
        color: ColorUtils.premultipliedMix(root.from, root.to, root.progress)
        visible: fill.color.a > 0
    }
}
