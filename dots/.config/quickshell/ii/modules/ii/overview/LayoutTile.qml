import QtQuick
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services

// A layout to choose (LayoutChooser.qml): its screen drawn to scale over its name and what is in it. The one Enter opens
// is in the selected fill, as the launcher's rows are. One that isn't a layout (Save these windows) has its symbol there.
RippleButton {
    id: root
    focusPolicy: Qt.NoFocus // The search field keeps the keys
    required property var tile
    property bool current: false
    Accessible.name: StringUtils.spoken([root.tile.name, root.tile.about])

    padding: Tokens.space.inset.medium
    horizontalPadding: root.padding // Even on all four sides (the style adds 2 at the sides)
    bottomPadding: Tokens.underText(root.padding, about)
    implicitHeight: topPadding + contentItem.implicitHeight + bottomPadding
    background: StateSurface {
        padding: root.padding
        contentRadius: Tokens.shape.small // The drawing's
        hovered: root.hovered
        pressed: root.down
        selected: root.current
        instant: true // Enter's target moves with the keys at once (DESIGN.md, "Motion")
    }

    contentItem: Column {
        spacing: Tokens.space.imageLabelGap
        LayoutPicture {
            width: parent.width
            height: Math.round(parent.width / Appearance.sizes.layoutTileRatio) // One height for every tile, whatever the screen
            ratio: WindowLayouts.ratio
            slots: root.tile.layout ? WindowLayouts.drawn(root.tile.layout, false) : []
            MaterialSymbol {
                visible: !!root.tile.symbol
                anchors.centerIn: parent
                text: root.tile.symbol ?? ""
                iconSize: Appearance.sizes.iconButtonMediumIcon
                color: Tokens.color.onSurfaceVariant
            }
        }
        Column {
            width: parent.width
            StyledText {
                objectName: "layoutName"
                width: parent.width
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.small
                font.weight: Font.Medium
                color: root.current ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
                text: root.tile.name
            }
            StyledText {
                id: about
                objectName: "layoutAbout"
                width: parent.width
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.smallie
                color: root.current ? Tokens.color.onSecondaryContainer : Tokens.color.subtext
                text: root.tile.about
            }
        }
    }
}
