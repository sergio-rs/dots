import qs.modules.common
import QtQuick
import QtQuick.Controls

/**
 * The Pixel's switch, Material 3's with icons (Pixel Settings, pixel-reference.md): a 52 by 32 track, a 24 thumb
 * carrying a check while on and a cross while off. See https://m3.material.io/components/switch/overview
 */
Switch {
    id: root
    implicitHeight: 32
    implicitWidth: 52
    property color activeColor: Tokens.color.primary
    property color inactiveColor: Tokens.color.surfaceContainerHighest

    // The row it is in, which flips it: the row is then the one control, for Tab and a screen reader too
    property Item row: null
    focusPolicy: root.row ? Qt.NoFocus : Qt.StrongFocus
    Accessible.ignored: !!root.row
    SpokenState {
        control: root.row
        on: root.checked
    }
    onRowChanged: if (root.row) root.row.Accessible.role = Accessible.Switch

    PointingHandInteraction {}
    readonly property alias focusRing: focusRing
    FocusRing {
        id: focusRing
        targetRadius: Tokens.shape.full
    }

    // Custom track styling
    background: Rectangle {
        width: parent.width
        height: parent.height
        radius: Tokens.shape.full
        color: root.checked ? root.activeColor : root.inactiveColor
        border.width: 2
        border.color: root.checked ? root.activeColor : Tokens.color.outline

        Behavior on color {
            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
        }
        Behavior on border.color {
            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
        }
    }

    // The thumb: 24 (M3's with an icon, on and off), 28 while held, its middle 16 from the track's left off and 36 on.
    // It slides and grows on Tokens.motion.press and lets go quicker, on release; both are travel, so Reduce motion
    // makes them instant.
    property real held: (root.pressed || root.down) ? 1 : 0
    Behavior on held {
        id: heldMotion
        NumberAnimation {
            duration: heldMotion.targetValue > 0 ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    property real thumbPosition: root.checked ? 1 : 0
    Behavior on thumbPosition { // A toggle's knob: a small move
        NumberAnimation {
            duration: Tokens.motion.moveSmall.duration
            easing.type: Tokens.motion.moveSmall.type
            easing.bezierCurve: Tokens.motion.moveSmall.bezierCurve
        }
    }
    indicator: Rectangle {
        width: 24 + 4 * root.held
        height: width
        radius: Tokens.shape.full
        color: root.checked ? Tokens.color.onPrimary : Tokens.color.outline
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.leftMargin: root.implicitHeight / 2 + (root.implicitWidth - root.implicitHeight) * root.thumbPosition - width / 2

        Behavior on color {
            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
        }
        // The icon swaps halfway along the slide, one leaving before the other comes, the check in the track's colour, the
        // cross in the off track's
        MaterialSymbol {
            anchors.centerIn: parent
            text: "check"
            iconSize: 16
            color: root.activeColor
            opacity: Math.max(0, 2 * root.thumbPosition - 1)
        }
        MaterialSymbol {
            anchors.centerIn: parent
            text: "close"
            iconSize: 16
            color: root.inactiveColor
            opacity: Math.max(0, 1 - 2 * root.thumbPosition)
        }
    }
}
