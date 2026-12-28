import qs.modules.common
import QtQuick
import QtQuick.Layouts

// A segment of a group that holds controls rather than a row's text (a thermostat's modes, a vacuum's buttons, a
// camera's still): the row's container, its corners from its place in the group, its content inset as a row's text.
Item {
    id: root
    default property alias content: inner.data
    readonly property bool popupSegment: true
    property bool first: root.parent?.popupFirstSegment === root
    property bool last: root.parent?.popupLastSegment === root
    readonly property real inset: root.parent?.popupRowInset ?? Appearance.sizes.groupRowSidePadding

    Layout.fillWidth: true
    Layout.leftMargin: -(root.parent?.popupRowOutdent ?? 0)
    Layout.rightMargin: -(root.parent?.popupRowOutdent ?? 0)
    implicitHeight: inner.implicitHeight + 2 * Appearance.sizes.groupRowVerticalPadding

    Rectangle { // Solid, as the card under it is
        anchors.fill: parent
        topLeftRadius: root.first ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
        topRightRadius: topLeftRadius
        bottomLeftRadius: root.last ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
        bottomRightRadius: bottomLeftRadius
        color: Tokens.color.surfaceContainerHigh
    }
    ColumnLayout {
        id: inner
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: root.inset
        anchors.rightMargin: root.inset
        spacing: Appearance.sizes.sectionItemSpacing
    }
}
