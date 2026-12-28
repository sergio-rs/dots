pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// A row of a segmented group cut into cells side by side, connectedGap apart, sharing the width (the Pixel's
// connected cells): a few figures, the day's meals, a week's plan. Its outer corners follow its place in the group as
// a row's do, the ones between cells small. A cell is { key, label, icon, value, unit, selected, tint, trend, threshold }:
// in `figures` its value at 17 px under its label, and its trend under that (HomeTrend), else its label over its value
// at 13. A tappable one says `tapped`.
Item {
    id: root
    property var cells: []
    property bool figures: false
    property bool tappable: false
    signal tapped(int index, Item cell)

    readonly property bool popupSegment: true
    property bool first: root.parent?.popupFirstSegment === root
    property bool last: root.parent?.popupLastSegment === root
    readonly property real topRadius: root.first ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
    readonly property real bottomRadius: root.last ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall

    Layout.fillWidth: true
    Layout.leftMargin: -(root.parent?.popupRowOutdent ?? 0)
    Layout.rightMargin: -(root.parent?.popupRowOutdent ?? 0)
    implicitHeight: cellRow.implicitHeight

    RowLayout {
        id: cellRow
        width: root.width
        spacing: Tokens.space.connectedGap

        Repeater {
            model: root.cells.length // A count, so a refresh keeps the cells (and a menu open on one)
            Item {
                id: cell
                required property int index
                readonly property var modelData: root.cells[cell.index] ?? {}
                readonly property bool atStart: cell.index === 0
                readonly property bool atEnd: cell.index === root.cells.length - 1

                objectName: "homeCell:" + (cell.modelData.key ?? cell.index)
                Layout.fillWidth: true
                Layout.preferredWidth: 1 // Equal shares of the width, whatever their text
                implicitHeight: content.implicitHeight + 2 * Appearance.sizes.groupRowVerticalPadding
                readonly property color ink: cell.modelData.tint ?? (cell.modelData.selected ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface)
                readonly property color meta: cell.modelData.selected ? Tokens.color.onSecondaryContainer : Tokens.color.subtext

                StateSurface { // A container, so its content lays itself out over it
                    anchors.fill: parent
                    topLeftRadius: cell.atStart ? root.topRadius : Tokens.shape.extraSmall
                    bottomLeftRadius: cell.atStart ? root.bottomRadius : Tokens.shape.extraSmall
                    topRightRadius: cell.atEnd ? root.topRadius : Tokens.shape.extraSmall
                    bottomRightRadius: cell.atEnd ? root.bottomRadius : Tokens.shape.extraSmall
                    restColor: Tokens.color.surfaceContainerHigh
                    selected: !!cell.modelData.selected
                    hovered: root.tappable && pointer.containsMouse
                    pressed: root.tappable && pointer.pressed
                }
                MouseArea {
                    id: pointer
                    Accessible.role: root.tappable ? Accessible.Button : Accessible.StaticText
                    Accessible.name: StringUtils.spoken([cell.modelData.label, cell.modelData.value, cell.modelData.unit])
                    Accessible.onPressAction: if (pointer.enabled) pointer.clicked(null)
                    anchors.fill: parent
                    enabled: root.tappable
                    hoverEnabled: root.tappable
                    cursorShape: root.tappable ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: root.tapped(cell.index, cell)
                }

                ColumnLayout {
                    id: content
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: Tokens.space.inset.medium // A labelled surface's padding
                    anchors.rightMargin: anchors.leftMargin
                    spacing: 0

                    RowLayout {
                        spacing: Appearance.sizes.sectionItemSpacing
                        Layout.fillWidth: true
                        MaterialSymbol {
                            visible: root.figures && (cell.modelData.icon ?? "").length > 0
                            text: cell.modelData.icon ?? ""
                            iconSize: Appearance.font.pixelSize.smallie
                            color: cell.meta
                        }
                        StyledText {
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            text: StringUtils.oneLine(cell.modelData.label)
                            font.pixelSize: root.figures ? Appearance.font.pixelSize.smallie : Appearance.font.pixelSize.small
                            font.weight: cell.modelData.selected && !root.figures ? Font.Medium : Font.Normal
                            color: root.figures ? cell.meta : cell.ink
                        }
                    }
                    RowLayout {
                        spacing: Appearance.sizes.sectionItemSpacing
                        Layout.fillWidth: true
                        MaterialSymbol {
                            visible: !root.figures && (cell.modelData.icon ?? "").length > 0
                            text: cell.modelData.icon ?? ""
                            iconSize: Appearance.font.pixelSize.small
                            color: cell.meta
                        }
                        StyledText {
                            Layout.fillWidth: !root.figures
                            elide: Text.ElideRight
                            text: StringUtils.oneLine(cell.modelData.value)
                            visible: text.length > 0
                            font.pixelSize: root.figures ? Appearance.font.pixelSize.large : Appearance.font.pixelSize.smallie
                            color: root.figures ? cell.ink : cell.meta
                        }
                        StyledText {
                            Layout.fillWidth: true
                            visible: root.figures && (cell.modelData.unit ?? "").length > 0
                            text: cell.modelData.unit ?? ""
                            font.pixelSize: Appearance.font.pixelSize.smallie
                            color: cell.ink
                        }
                    }
                    HomeTrend {
                        objectName: "homeTrend:" + (cell.modelData.key ?? cell.index)
                        Layout.fillWidth: true
                        Layout.topMargin: Appearance.sizes.sectionItemSpacing
                        values: root.figures ? cell.modelData.trend ?? [] : []
                        threshold: cell.modelData.threshold ?? NaN
                    }
                }
            }
        }
    }
}
