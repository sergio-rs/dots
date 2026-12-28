import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// A cover cell's size for a page this wide: a 2:3 cover (an album's square, `aspectRatio`) inside its plate's padding (CoverItem's StateSurface), with
// its title on one line and its subtitle under it. The plates have no margin, the row reaches one padding past the
// page on either side, and every cell is a shelf cover and its padding wide, `columns` of them spread over the row with
// even gaps (cellSpacing).
Item {
    id: root
    readonly property real inset: Tokens.space.inset.medium * 2 // Across: a labelled plate's padding on both sides
    property int columns: Appearance.sizes.shelfColumns
    property real aspectRatio: Appearance.sizes.libraryCoverAspectRatio // A cover's width over its height
    readonly property real rowWidth: Math.max(0, root.width + root.inset) // Never under 0 while the page has no width yet: ListView loses its first cell's place to cells of a negative width
    readonly property real minimumSpacing: Appearance.sizes.coverGap - root.inset // Between two cells, so their pictures are coverGap apart
    readonly property int fittingColumns: Math.max(1, Math.floor((root.rowWidth + root.minimumSpacing) / (root.cellWidth + root.minimumSpacing))) // As many shelf cells as fit, for a page whose width changes
    readonly property real cellWidth: Appearance.sizes.shelfCoverWidth + root.inset
    readonly property real cellSpacing: root.columns > 1 ? Math.max(0, (root.rowWidth - root.columns * root.cellWidth) / (root.columns - 1)) : 0
    readonly property real cellHeight: (root.cellWidth - root.inset) / root.aspectRatio + root.captionHeight
    // A captioned cell's height past its picture: the plate's padding above and under, and the two lines between
    readonly property real captionHeight: Tokens.space.inset.medium + Tokens.underText(Tokens.space.inset.medium, subtitleProbe) // As CoverItem's plate pads it
        + Tokens.space.imageLabelGap + Appearance.sizes.captionMetaGap
        + titleProbe.implicitHeight + subtitleProbe.implicitHeight
    readonly property real rowPitch: root.cellHeight + root.cellSpacing // A grid's rows as far apart as its columns
    readonly property size coverSourceSize: Qt.size(Math.round((root.cellWidth - root.inset) * 2), Math.round((root.cellWidth - root.inset) / root.aspectRatio * 2)) // A cover's picture as CoverItem decodes it, at twice its size

    visible: false
    StyledText {
        id: titleProbe
        font.pixelSize: Appearance.font.pixelSize.smallie
        text: "Ag"
    }
    StyledText {
        id: subtitleProbe
        font.pixelSize: Appearance.font.pixelSize.smallie
        text: "Ag"
    }
}
