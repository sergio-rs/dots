import qs.modules.common
import QtQuick
import QtQuick.Layouts

// A segment of a PopupSection's group that holds a control rather than a row's text (a slider under its label, an
// app's volume), on the same filled container as the rows beside it, its corners following its place in the group.
Item {
    id: root
    default property alias contentData: box.data
    readonly property bool popupSegment: true
    readonly property bool first: root.parent?.popupFirstSegment === root
    readonly property bool last: root.parent?.popupLastSegment === root
    readonly property real topRadius: root.first ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
    readonly property real bottomRadius: root.last ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
    Layout.fillWidth: true
    implicitHeight: box.implicitHeight + 2 * Appearance.sizes.groupRowVerticalPadding

    Rectangle { // Solid, as a row's is
        anchors.fill: parent
        topLeftRadius: root.topRadius
        topRightRadius: root.topRadius
        bottomLeftRadius: root.bottomRadius
        bottomRightRadius: root.bottomRadius
        color: Tokens.color.surfaceContainerHigh
    }
    ColumnLayout {
        id: box
        anchors {
            left: parent.left
            right: parent.right
            verticalCenter: parent.verticalCenter
            leftMargin: Appearance.sizes.groupRowSidePadding
            rightMargin: Appearance.sizes.groupRowSidePadding
        }
        spacing: 0
    }
}
