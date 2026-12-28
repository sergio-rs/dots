import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// One group of the gallery (buttons, inputs, …): its title, then its components' specimens.
ColumnLayout {
    id: root
    property string title
    default property alias specimens: column.data
    Layout.fillWidth: true
    spacing: Appearance.sizes.sectionTitleGap
    StyledText {
        text: root.title
        font.pixelSize: Appearance.font.pixelSize.large
        font.weight: Font.Medium
        color: Tokens.color.onSurface
    }
    ColumnLayout {
        id: column
        Layout.fillWidth: true
        spacing: Appearance.sizes.panelBlockSpacing
    }
}
