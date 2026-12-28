import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    property alias materialIcon: icon.text
    property alias text: noticeText.text
    default property alias boxData: buttonRow.data
    // Something went wrong: the error container, its text in the colour that pairs with it
    property bool error: false
    readonly property color contentColor: root.error ? Tokens.color.onErrorContainer : Tokens.color.onPrimaryContainer

    radius: Tokens.shape.medium
    color: root.error ? Tokens.color.errorContainer : Tokens.color.primaryContainer
    implicitWidth: mainRowLayout.implicitWidth + mainRowLayout.anchors.margins * 2
    implicitHeight: mainRowLayout.implicitHeight + mainRowLayout.anchors.margins * 2

    RowLayout {
        id: mainRowLayout
        anchors.fill: parent
        anchors.margins: Appearance.sizes.noticePadding
        spacing: Appearance.sizes.iconTextSpacing

        MaterialSymbol {
            id: icon
            Layout.fillWidth: false
            Layout.alignment: Qt.AlignTop
            text: "info"
            iconSize: Appearance.font.pixelSize.huge
            color: root.contentColor
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0

            StyledText {
                id: noticeText
                Layout.fillWidth: true
                text: "Notice message"
                color: root.contentColor
                wrapMode: Text.WordWrap
            }

            RowLayout {
                id: buttonRow
                Layout.fillWidth: true
                Layout.topMargin: implicitHeight > 0 ? Appearance.sizes.sectionItemSpacing : 0 // None while its buttons are all hidden
            }
        }
    }
}
