pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// A copied colour: what was copied, the colour, and each way to write it, which a click copies as a style sheet takes it
ColumnLayout {
    id: root
    property var ways: null // Cliphist.content's `color`
    property string text
    signal copied(string text)

    readonly property var rows: !root.ways ? [] : [
        ["HEX", root.ways.hex, root.ways.hex],
        ["RGB", root.ways.rgb.join(", "), `rgb(${root.ways.rgb.join(", ")})`],
        ["HSL", `${root.ways.hsl[0]}°, ${root.ways.hsl[1]} %, ${root.ways.hsl[2]} %`, `hsl(${root.ways.hsl[0]}, ${root.ways.hsl[1]}%, ${root.ways.hsl[2]}%)`]
    ]
    spacing: Tokens.space.inset.medium

    StyledText {
        objectName: "previewCopied"
        Layout.fillWidth: true
        text: root.text
        wrapMode: Text.Wrap
        font.pixelSize: Appearance.font.pixelSize.title
        color: Tokens.color.onSurface
    }
    Rectangle {
        objectName: "previewSwatch"
        Layout.fillWidth: true
        Layout.fillHeight: true
        radius: Tokens.shape.small
        color: root.ways?.hex ?? "transparent"
        border.width: 1 // Else one like the card's own has no edge
        border.color: Tokens.color.outlineVariant
    }
    ColumnLayout {
        spacing: 0
        Repeater {
            model: root.rows.length
            PopupRow {
                required property int index
                readonly property var way: root.rows[index] ?? ["", "", ""]
                objectName: "previewColor"
                segmented: false
                label: way[0]
                muted: true
                value: way[1]
                tappable: true
                showChevron: false
                trailing: MaterialSymbol {
                    text: "content_copy"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.subtext
                }
                onTapped: root.copied(way[2])
                StyledToolTip {
                    text: Translation.tr("Copy %1").arg(parent.way[2])
                }
            }
        }
    }
}
