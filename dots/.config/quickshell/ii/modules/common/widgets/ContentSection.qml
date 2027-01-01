import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// A settings page's section, as a Pixel settings page's: its title as the category header (14 px Medium in primary,
// groupHeadingInset in from the rows' containers, groupHeadingGap above them), then its rows as a segmented group.
ColumnLayout {
    id: root
    property string title
    property string keywords // Other words the search finds it by (modules/settings/options.js)
    default property alias contentData: rows.rows

    Layout.fillWidth: true
    spacing: Appearance.sizes.groupHeadingGap

    StyledText {
        visible: root.title.length > 0 // A section of a page's subpage rows may have none
        Layout.fillWidth: true
        Layout.leftMargin: Appearance.sizes.groupHeadingInset
        Layout.rightMargin: Appearance.sizes.groupHeadingInset
        text: root.title
        font.pixelSize: Appearance.font.pixelSize.summary
        font.weight: Font.Medium
        color: Tokens.color.primary
    }

    SettingsGroup {
        id: rows
    }
}
