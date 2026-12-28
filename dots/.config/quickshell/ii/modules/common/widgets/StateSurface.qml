import QtQuick
import qs.modules.common

// The one tinted background that wraps content: a launcher cell, a cover, a row, a tile's icon target. Its content
// sits `padding` in on all four sides (the bottom measured from a text's baseline), and its corner is concentric with the content's (`contentRadius` + padding;
// a pill round a pill stays a pill). It draws Material 3's layers: its container at rest (clear by default), the
// selected fill over it, and the state layer of the content's colour for hover, focus and press. Both fade their
// opacity, so no colour passes through another hue on the way: the selection on Tokens.motion.standard.fastEffects,
// the layer as a button's fill does (a press in on press's time, the rest on exit's); the selection moves at once
// with `instant`, as an action from the keyboard doesn't animate. Its owner says what state
// it is in; it takes no input of its own.
Item {
    id: root
    property bool hovered: false
    property bool pressed: false
    property bool focused: false
    property bool selected: false
    property bool instant: false

    property color restColor: "transparent"
    property color selectedColor: Tokens.color.secondaryContainer
    property color contentColor: Tokens.color.onSurface
    property color selectedContentColor: Tokens.color.onSecondaryContainer

    property real padding: Tokens.space.inset.small // inset.medium round a text label, inset.small round an icon or picture alone
    property Item label: null // The text line it ends with, if it does: the bottom is then measured from its letters (Tokens.underText)
    property real bottomPadding: root.label ? Tokens.underText(root.padding, root.label) : root.padding
    property real contentRadius: Tokens.shape.none
    property real radius: Tokens.concentric(root.contentRadius, root.padding)
    property real topLeftRadius: root.radius
    property real topRightRadius: root.radius
    property real bottomLeftRadius: root.radius
    property real bottomRightRadius: root.radius

    // What it wraps: its first child sets the surface's size, the padding round it
    default property alias content: inner.data
    readonly property Item contentItem: inner
    implicitWidth: (inner.children[0]?.implicitWidth ?? 0) + 2 * root.padding
    implicitHeight: (inner.children[0]?.implicitHeight ?? 0) + root.padding + root.bottomPadding

    readonly property real stateOpacity: root.pressed ? Tokens.state.press : root.hovered ? Tokens.state.hover
        : root.focused ? Tokens.state.focus : 0

    Rectangle {
        id: container
        anchors.fill: parent
        topLeftRadius: root.topLeftRadius
        topRightRadius: root.topRightRadius
        bottomLeftRadius: root.bottomLeftRadius
        bottomRightRadius: root.bottomRightRadius
        color: root.restColor
        visible: color.a > 0
    }
    Rectangle {
        objectName: "stateSurfaceSelected"
        anchors.fill: parent
        topLeftRadius: root.topLeftRadius
        topRightRadius: root.topRightRadius
        bottomLeftRadius: root.bottomLeftRadius
        bottomRightRadius: root.bottomRightRadius
        color: root.selectedColor
        opacity: root.selected ? 1 : 0
        visible: opacity > 0
        Behavior on opacity {
            enabled: !root.instant
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
    }
    Rectangle {
        objectName: "stateSurfaceLayer"
        anchors.fill: parent
        topLeftRadius: root.topLeftRadius
        topRightRadius: root.topRightRadius
        bottomLeftRadius: root.bottomLeftRadius
        bottomRightRadius: root.bottomRightRadius
        color: root.selected ? root.selectedContentColor : root.contentColor
        opacity: root.stateOpacity
        visible: opacity > 0
        Behavior on opacity { // A press comes in on the press's time, anything else on exit's, as a button's fill (ButtonFill)
            NumberAnimation {
                duration: root.pressed ? Tokens.motion.press.settle : Tokens.motion.exit.duration
                easing.type: Tokens.motion.press.type
                easing.bezierCurve: Tokens.motion.easeOut
            }
        }
    }
    Item {
        id: inner
        anchors.fill: parent
        anchors.margins: root.padding
        anchors.bottomMargin: root.bottomPadding
    }
}
