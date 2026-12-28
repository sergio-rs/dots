import QtQuick
import qs.modules.common
import qs.modules.common.widgets

// Material 3 Expressive's contained loading indicator: the LoadingIndicator's morphing shape in onPrimaryContainer on
// a primaryContainer circle (androidx's LoadingIndicatorTokens: ContainedIndicatorColor, ContainedContainerColor),
// for a wait over content such as a screenshot.
Rectangle {
    id: root

    property real implicitSize: 48
    implicitWidth: implicitSize
    implicitHeight: implicitSize
    radius: Tokens.shape.full
    color: Tokens.color.primaryContainer

    LoadingIndicator {
        anchors.centerIn: parent
        implicitSize: root.implicitSize
        color: Tokens.color.onPrimaryContainer
    }
}
