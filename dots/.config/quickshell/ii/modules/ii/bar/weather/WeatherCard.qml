import QtQuick
import QtQuick.Layouts

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

Rectangle {
    id: root
    radius: Tokens.shape.medium
    color: Tokens.color.surfaceContainerHigh
    implicitWidth: columnLayout.implicitWidth + 2 * Appearance.sizes.weatherCardPadding
    implicitHeight: columnLayout.implicitHeight + 2 * Appearance.sizes.weatherCardPadding
    Layout.fillWidth: true

    property alias title: title.text
    property string value
    property alias symbol: symbol.text
    property alias valueSize: value.font.pixelSize

    ColumnLayout {
        id: columnLayout
        anchors.fill: parent
        spacing: Appearance.sizes.weatherCardSpacing
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Appearance.sizes.weatherGridSpacing
            MaterialSymbol {
                id: symbol
                fill: 0
                iconSize: Appearance.font.pixelSize.normal
                color: Tokens.color.onSurfaceVariant
            }
            StyledText {
                id: title
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Tokens.color.onSurfaceVariant
            }
        }
        StyledText {
            id: value
            text: StringUtils.oneLine(root.value) // A tile's figure has one line
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
        }
    }
}
