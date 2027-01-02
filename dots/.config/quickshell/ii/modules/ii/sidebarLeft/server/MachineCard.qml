import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// One of the machine's figures in the Server tab: its name, the figure large with what puts it in its place beside it
// (the day's highest), a note at its end, and what it holds under them (its graph, the disk's bar). No figure, no card.
Rectangle {
    id: root
    property string icon
    property string label
    property string value
    property string others // More of the same, after it and quieter (the load at 5 and 15 minutes)
    property string beside
    property string note
    default property alias content: under.data

    property int span: 3 // Of the grid's six columns

    visible: root.value.length > 0
    Layout.columnSpan: root.span
    Layout.preferredWidth: root.parent?.across(root.span) ?? 0
    Layout.fillHeight: true // As tall as the one beside it
    radius: Tokens.shape.largeIncreased
    color: Tokens.color.surfaceContainerHigh
    implicitHeight: column.implicitHeight + 2 * Appearance.sizes.groupRowVerticalPadding

    ColumnLayout {
        id: column
        x: Appearance.sizes.groupRowSidePadding
        y: Appearance.sizes.groupRowVerticalPadding
        width: root.width - 2 * x
        height: root.height - 2 * y
        spacing: Appearance.sizes.sectionItemSpacing

        RowLayout {
            spacing: Appearance.sizes.iconTextSpacing
            MaterialSymbol {
                text: root.icon
                iconSize: Appearance.font.pixelSize.larger
                color: Tokens.color.onSurfaceVariant
            }
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.label
                font.pixelSize: Appearance.font.pixelSize.small
                color: Tokens.color.onSurfaceVariant
            }
            Caption {
                text: root.note
            }
        }
        RowLayout {
            spacing: Appearance.sizes.iconTextSpacing
            Figure {
                text: root.value
            }
            Figure {
                Layout.leftMargin: Appearance.sizes.iconTextSpacing / 2 // As far as the two spaces between them
                visible: root.others.length > 0
                text: root.others
                color: Tokens.color.subtext
            }
            Caption {
                objectName: "beside"
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.alignment: Qt.AlignBaseline
                elide: Text.ElideRight
                text: root.beside
            }
        }
        Item {
            Layout.fillHeight: true
        }
        ColumnLayout {
            id: under
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionItemSpacing
        }
    }

    component Figure: StyledText {
        Layout.alignment: Qt.AlignBaseline
        font.pixelSize: Appearance.font.pixelSize.title
        color: Tokens.color.onSurface
    }
    component Caption: StyledText {
        visible: text.length > 0
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.subtext
    }
}
