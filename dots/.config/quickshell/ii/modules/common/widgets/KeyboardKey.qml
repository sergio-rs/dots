import qs.modules.common
import QtQuick

// A key of a shortcut, as Android's keyboard shortcut helper draws one: its name on a tonal plate, with no keycap edge
Rectangle {
    id: root
    property string key

    property real horizontalPadding: Appearance.sizes.keyCapHorizontalPadding
    property real verticalPadding: Appearance.sizes.keyCapVerticalPadding
    property real pixelSize: Appearance.font.pixelSize.smaller
    property color keyColor: Tokens.color.surfaceContainerHighest
    implicitWidth: keyText.implicitWidth + horizontalPadding * 2
    implicitHeight: keyText.implicitHeight + verticalPadding * 2
    radius: Tokens.shape.small
    color: keyColor

    StyledText {
        id: keyText
        anchors.centerIn: parent
        font.family: Appearance.font.family.monospace
        font.pixelSize: root.pixelSize
        color: Tokens.color.onSurface
        text: root.key
    }
}
