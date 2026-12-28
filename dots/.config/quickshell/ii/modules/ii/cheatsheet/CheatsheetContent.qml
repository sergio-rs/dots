import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// The cheatsheet's panel, apart from its layer window so a test can load it offscreen
Rectangle {
    id: root
    signal hideRequested()
    color: Tokens.color.surfaceContainer // Solid: it floats over windows
    radius: Tokens.shape.extraLarge
    property real padding: Appearance.sizes.cheatsheetPadding
    implicitWidth: cheatsheetColumnLayout.implicitWidth + padding * 2
    implicitHeight: cheatsheetColumnLayout.implicitHeight + padding * 2

    Keys.onEscapePressed: root.hideRequested()

    ColumnLayout {
        id: cheatsheetColumnLayout
        anchors.centerIn: parent
        spacing: Tokens.space.groupGap

        RowLayout {
            StyledText {
                Layout.fillWidth: true
                Layout.leftMargin: Tokens.shape.large // Over the columns
                text: Translation.tr("Keyboard shortcuts")
                font.pixelSize: Appearance.font.pixelSize.title
                color: Tokens.color.onSurface
            }
            PopupButton {
                focus: true
                variant: "icon"
                symbol: "close"
                tip: Translation.tr("Close")
                onClicked: root.hideRequested()
            }
        }

        CheatsheetKeybinds {}
    }
}
