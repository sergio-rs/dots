import qs.modules.common.functions
import qs.services
import qs.modules.common
import QtQuick
import QtQuick.Layouts

RippleButton { // Expand button
    id: root
    required property int count
    required property bool expanded
    Accessible.name: StringUtils.spoken([root.expanded ? Translation.tr("Collapse") : Translation.tr("Expand"), root.count > 1 ? root.count : ""])
    property real fontSize: Appearance?.font.pixelSize.small ?? 12
    property real iconSize: Appearance?.font.pixelSize.normal ?? 16
    implicitHeight: fontSize + 4 * 2
    implicitWidth: Math.max(contentItem.implicitWidth + 5 * 2, 30)
    Layout.alignment: Qt.AlignVCenter
    Layout.fillHeight: false

    buttonRadius: Tokens.shape.full
    colBackground: Tokens.seeThrough.surfaceContainer

    contentItem: Item {
        anchors.centerIn: parent
        implicitWidth: contentRow.implicitWidth
        RowLayout {
            id: contentRow
            anchors.centerIn: parent
            spacing: Appearance.sizes.subsectionSpacing
            StyledText {
                Layout.leftMargin: Appearance.sizes.iconTextSpacingCompact
                visible: root.count > 1
                text: root.count
                font.pixelSize: root.fontSize
                color: Tokens.color.onSurface
            }
            MaterialSymbol {
                text: root.expanded ? "keyboard_arrow_up" : "keyboard_arrow_down"
                iconSize: root.iconSize
                color: Tokens.color.onSurface
            }
        }
    }
}
