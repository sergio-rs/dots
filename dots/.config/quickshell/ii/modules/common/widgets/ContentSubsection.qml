import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// A titled part of a settings section. Among a section's rows it is a group of its own: its title a heading in
// onSurfaceVariant, under the section's, its rows' containers under it, groupGap from the rows above and below.
// Inside a row (two side by side in a ConfigRow) it is that row's title over what it holds.
ColumnLayout {
    id: root
    property string title: ""
    property string keywords // Other words the search finds it by (modules/settings/options.js)
    property string tooltip: ""
    default property alias contentData: rows.rows
    readonly property bool settingsOwnGroup: !!root.parent?.settingsGroupRows
    readonly property real outdent: root.settingsOwnGroup ? root.parent.settingsSidePadding : 0
    readonly property real groupPadding: root.settingsOwnGroup ? root.parent.settingsVerticalPadding : 0
    // Room from the rows' containers above and below it, past the connected gap between them
    readonly property real groupBreak: Tokens.space.groupGap - Tokens.space.connectedGap

    Layout.fillWidth: true
    Layout.leftMargin: -root.outdent
    Layout.rightMargin: -root.outdent
    Layout.topMargin: !root.settingsOwnGroup ? 0 : -root.groupPadding + (root.parent.visibleChildren[0] !== root ? root.groupBreak : 0)
    Layout.bottomMargin: !root.settingsOwnGroup ? 0 : -root.groupPadding
        + (root.parent.visibleChildren[root.parent.visibleChildren.length - 1] !== root ? root.groupBreak : 0)
    spacing: root.settingsOwnGroup ? Appearance.sizes.groupHeadingGap : Appearance.sizes.subsectionSpacing

    RowLayout {
        visible: root.title.length > 0
        Layout.leftMargin: root.settingsOwnGroup ? Appearance.sizes.groupHeadingInset : 0
        Layout.rightMargin: Layout.leftMargin
        ContentSubsectionLabel {
            text: root.title
            font.pixelSize: root.settingsOwnGroup ? Appearance.font.pixelSize.summary : Appearance.font.pixelSize.small
            font.weight: root.settingsOwnGroup ? Font.Medium : Font.Normal
            color: root.settingsOwnGroup ? Tokens.color.onSurfaceVariant : Tokens.color.subtext
            Layout.leftMargin: root.settingsOwnGroup ? 0 : Appearance.sizes.subsectionLabelInset
        }
        MaterialSymbol {
            visible: root.tooltip.length > 0
            text: "info"
            iconSize: Appearance.font.pixelSize.large
            color: Tokens.color.subtext
            MouseArea {
                id: infoMouseArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.WhatsThisCursor
                StyledToolTip {
                    extraVisibleCondition: false
                    alternativeVisibleCondition: infoMouseArea.containsMouse
                    text: root.tooltip
                }
            }
        }
        Item { Layout.fillWidth: true }
    }
    SettingsGroup {
        id: rows
        segmented: root.settingsOwnGroup
    }
}
