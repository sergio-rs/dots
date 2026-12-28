pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// A group of the cheatsheet: its name, and a row for each thing its keys do
Column {
    id: root
    required property var group // { name, rows: [{ modmask, keys, text }] }, as HyprlandKeybinds makes them
    property int maxBindWidth: 0
    property real columnSpacing: Appearance.sizes.cheatsheetColumnGap
    property real titleSpacing: Appearance.sizes.groupHeadingGap

    spacing: titleSpacing

    StyledText {
        text: Translation.tr(root.group.name)
        font.pixelSize: Appearance.font.pixelSize.title
        color: Tokens.color.primary // M3's list subheader
    }

    Column {
        spacing: Appearance.sizes.sectionItemSpacing
        Repeater {
            model: root.group.rows
            delegate: BindLine {}
        }
    }

    component BindLine: Row {
        id: bindLine
        required property var modelData
        spacing: Appearance.sizes.cheatsheetKeyGap
        ShortcutKeys {
            Component.onCompleted: root.maxBindWidth = Math.max(root.maxBindWidth, implicitWidth)
            width: root.maxBindWidth
            modmask: bindLine.modelData.modmask ?? 0
            keys: bindLine.modelData.keys
        }
        StyledText {
            anchors.verticalCenter: parent.verticalCenter
            rightPadding: root.columnSpacing
            font.pixelSize: Config.options.cheatsheet.fontSize.comment || Appearance.font.pixelSize.smaller
            color: Tokens.color.onSurfaceVariant
            text: Translation.tr(bindLine.modelData.text)
        }
    }
}
