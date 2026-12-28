import qs.modules.common
import QtQuick

StyledText {
    id: root
    property real iconSize: Appearance?.font.pixelSize.small ?? 16
    property real fill: 0
    // The stroke weight, on the font's own axis: 400 is the font's default, as before this was a
    // setting.  RowIcon matches it to the text beside the icon.
    property real iconWeight: 400
    // Where the glyph's ink is centred in this item: a Material Symbol is drawn one em tall on its
    // baseline, so half its size above it.  Not the box's middle: on screen that sits 1-2px higher.
    readonly property real inkMiddle: baselineOffset - iconSize / 2
    property real truncatedFill: fill.toFixed(1) // Reduce memory consumption spikes from constant font remapping
    renderType: Text.NativeRendering
    axes: ({ // Its opsz is its size, as for text
        "FILL": truncatedFill,
        "wght": root.iconWeight,
    })
    font {
        hintingPreference: Font.PreferNoHinting
        family: Appearance?.font.family.iconMaterial ?? "Material Symbols Rounded"
        pixelSize: iconSize
        weight: Font.Normal + (Font.DemiBold - Font.Normal) * truncatedFill
    }

    Behavior on fill { // Leaky leaky, no good
        NumberAnimation {
            duration: Tokens.motion.moveSmall.duration
            easing.type: Tokens.motion.moveSmall.type
            easing.bezierCurve: Tokens.motion.moveSmall.bezierCurve
        }
    }
}
