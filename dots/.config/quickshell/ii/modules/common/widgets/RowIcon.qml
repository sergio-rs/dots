import qs.modules.common
import qs.modules.common.functions
import QtQuick

// An icon beside a text, drawn the one way every row and chip draws one (Appearance.sizes):
//
// - sized from the text beside it (`textSize`), a quarter bigger and even, not picked per place;
// - an SVG mark (`mark`) drawn at Appearance.sizes.markScale, so it carries the same margin as a
//   Material Symbol (`icon`) and the two look the same size;
// - as heavy as the text (`textWeight`), so a bold label does not sit beside a thin icon;
// - placed on whole pixels inside an even box, so centring it on the text does not land on a half
//   pixel that rounds a different way in each row;
// - in a slot of Appearance.sizes.rowIconSlot (`slotted`, for rows) so the text after it starts at
//   the same x whatever the glyph's width, or its own width (chips).
//
// Vertically, given the text beside it (`textItem`), the icon's middle goes on the middle of the
// text's capitals, as CSS's `text-box: cap` does: the text's own baseline (Qt's, hinting and all)
// less half its measured cap height.  A Material Symbol is drawn one em tall on its baseline, so its
// middle is half its size above that baseline; a mark's is its box's middle.  Centring the two
// boxes instead left every icon 1-2.5px low on screen: the text is hinted and the icon is not, and
// their boxes are not where the font files put them.  Without a `textItem` (a chip's figures) the
// boxes are centred.  A glyph drawn off-centre by design gets its correction in `opticalOffsets`,
// measured on screen once, rather than a nudge at each place that shows it.
Item {
    id: root

    property string icon: ""
    property string mark: ""
    // The text beside it: its size, weight and baseline are read from it.
    property Text textItem: null
    property real textSize: textItem?.font.pixelSize ?? Appearance.font.pixelSize.small
    property int textWeight: textItem?.font.weight ?? Font.Normal
    property real size: Appearance.sizes.iconSizeFor(textSize)
    property color color: Tokens.color.onSurfaceVariant
    property real fill: 0
    property bool slotted: true
    // Crossfade between glyphs when `icon` changes, rather than rotating one (see CLAUDE.md).
    property bool animateChange: false

    // Glyph or mark name → pixels to move it down (negative: up), measured on screen.
    readonly property var opticalOffsets: ({})
    readonly property real opticalOffset: opticalOffsets[root.mark.length > 0 ? root.mark : root.icon] ?? 0

    // Font.Normal and Font.DemiBold are 50 and 63 in Qt's scale; the font's axis is CSS's 400 and 600.
    readonly property real weightAxis: root.textWeight >= Font.DemiBold ? 600 : root.textWeight >= Font.Medium ? 500 : 400

    implicitWidth: slotted ? Math.max(Appearance.sizes.rowIconSlot, size) : size
    implicitHeight: size

    // Where the text's capitals are centred, in this item's coordinates, or NaN without a text.
    readonly property real capMiddle: root.textItem ? AlignUtils.capMiddle(root.textItem, root) : NaN
    // Where to put the glyph's box so its middle lands on `middle`, on a whole pixel.
    function placed(middle, middleInBox) {
        const target = isNaN(middle) ? root.height / 2 : middle;
        return Math.round(target - middleInBox) + root.opticalOffset;
    }

    Item { // Placed here; the glyph inside only moves while it crossfades (animateChange), and
           // comes back to 0, so its animation never overwrites this placement.
        visible: root.mark.length === 0
        width: symbol.width
        height: symbol.height
        x: Math.round((root.width - width) / 2)
        y: root.placed(root.capMiddle, isNaN(root.capMiddle) ? height / 2 : symbol.inkMiddle)

        MaterialSymbol {
            id: symbol
            text: root.icon
            iconSize: root.size
            iconWeight: root.weightAxis
            fill: root.fill
            animateChange: root.animateChange
            color: root.color
        }
    }

    Loader { // Only with a mark: an empty source still asks for a file (the icons folder itself)
        active: root.mark.length > 0
        readonly property real markSize: Math.round(root.size * Appearance.sizes.markScale)
        width: markSize
        height: markSize
        x: Math.round((root.width - width) / 2)
        y: root.placed(root.capMiddle, height / 2)
        sourceComponent: CustomIcon {
            width: root.size > 0 ? Math.round(root.size * Appearance.sizes.markScale) : 0
            height: width
            source: root.mark
            colorize: true
            color: root.color
        }
    }
}
