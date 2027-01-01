import QtQuick
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services

// A slot of a layout's large drawing (LayoutChooser.qml): what it is for, what goes in it and what opening the layout does
// there, as far as its words fit. The marked one is in the selected fill; a click chooses what goes in it.
RippleButton {
    id: root
    focusPolicy: Qt.NoFocus // The search field keeps the keys
    required property var drawn
    property bool current: false
    readonly property string name: WindowLayouts.title(root.drawn.slot)
    readonly property string detail: WindowLayouts.detail(root.drawn.slot)
    readonly property color ink: root.current ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
    Accessible.name: StringUtils.spoken([root.name, root.detail])

    padding: Tokens.space.inset.small
    background: StateSurface {
        restColor: Tokens.color.surfaceContainerHigh
        radius: Tokens.shape.small
        hovered: root.hovered
        pressed: root.down
        selected: root.current
        instant: true // The keys mark it at once (DESIGN.md, "Motion")
    }

    contentItem: Item {
        id: room
        readonly property bool worded: words.implicitHeight + Appearance.sizes.launcherLeadingSize + column.spacing <= height && width >= Appearance.sizes.layoutSlotWordsWidth
        Column {
            id: column
            anchors.centerIn: parent
            width: parent.width
            spacing: Tokens.space.imageLabelGap
            IconOrSymbol {
                anchors.horizontalCenter: parent.horizontalCenter
                implicitSize: Math.min(Appearance.sizes.launcherLeadingSize, room.width, room.height)
                opacity: root.drawn.faint ? Tokens.state.disabledContent : 1
                icon: root.drawn.icon
                symbol: root.drawn.symbol
                symbolColor: root.ink
            }
            Column {
                id: words
                visible: room.worded
                width: parent.width
                StyledText {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    font.pixelSize: Appearance.font.pixelSize.small
                    font.weight: Font.Medium
                    color: root.ink
                    text: root.name
                }
                StyledText {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: root.current ? Tokens.color.onSecondaryContainer : Tokens.color.subtext
                    text: root.detail
                }
            }
        }
    }

    StyledToolTip {
        extraVisibleCondition: !room.worded
        text: root.detail === "" ? root.name : `${root.name}\n${root.detail}`
    }
}
