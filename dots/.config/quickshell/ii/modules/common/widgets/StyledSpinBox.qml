import qs.modules.common
import QtQuick
import QtQuick.Controls

/**
 * Material 3 styled SpinBox component.
 */
SpinBox {
    id: root

    property real baseHeight: 35
    property real radius: Tokens.shape.medium
    property real innerButtonRadius: Tokens.shape.extraSmall
    editable: true

    opacity: root.enabled ? 1 : 0.4

    background: Rectangle {
        color: Tokens.seeThrough.surfaceContainer
        radius: root.radius
        FocusRing {
            holder: labelText
            targetRadius: root.radius
        }
    }

    contentItem: Item {
        implicitHeight: root.baseHeight
        Component.onCompleted: activeFocusOnTab = false // Qt makes it Tab's stop, but the number in it takes the keys
        implicitWidth: Math.max(labelText.implicitWidth, 40)

        StyledTextInput {
            id: labelText
            Accessible.name: root.Accessible.name
            anchors.centerIn: parent
            text: root.value // displayText would make the numbers weird like 1,000 instead of 1000
            color: Tokens.color.onSurface
            font.family: Appearance.font.family.numbers
            axes: Appearance.font.variableAxes.numbers
            font.pixelSize: Appearance.font.pixelSize.small
            validator: root.validator
            onTextChanged: {
                root.value = parseFloat(text);
            }
        }
    }

    down.indicator: Rectangle {
        anchors {
            verticalCenter: parent.verticalCenter
            left: parent.left
        }
        implicitHeight: root.baseHeight
        implicitWidth: root.baseHeight
        topLeftRadius: root.radius
        bottomLeftRadius: root.radius
        topRightRadius: root.innerButtonRadius
        bottomRightRadius: root.innerButtonRadius

        color: Tokens.stateLayer(Tokens.color.onSurface, root.down.pressed ? Tokens.state.press : root.down.hovered ? Tokens.state.hover : 0)
        Behavior on color {
            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
        }

        MaterialSymbol {
            anchors.centerIn: parent
            text: "remove"
            iconSize: 20
            color: Tokens.color.onSurface
        }
    }

    up.indicator: Rectangle {
        anchors {
            verticalCenter: parent.verticalCenter
            right: parent.right
        }
        implicitHeight: root.baseHeight
        implicitWidth: root.baseHeight
        topRightRadius: root.radius
        bottomRightRadius: root.radius
        topLeftRadius: root.innerButtonRadius
        bottomLeftRadius: root.innerButtonRadius

        color: Tokens.stateLayer(Tokens.color.onSurface, root.up.pressed ? Tokens.state.press : root.up.hovered ? Tokens.state.hover : 0)
        Behavior on color {
            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
        }

        MaterialSymbol {
            anchors.centerIn: parent
            text: "add"
            iconSize: 20
            color: Tokens.color.onSurface
        }
    }
}
