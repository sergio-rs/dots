pragma ComponentBehavior: Bound
import qs.modules.common
import QtQuick

// Material 3's standard connected button group, for the few top-level parts of a page (Music's Playlists, Albums,
// Songs and DJ sets) and a settings row's fixed choice of two to four (ConfigSelectionArray): ConnectedButtons 2 apart
// sharing the width equally, each as wide as the widest with its glyph, so no label is cut wherever the pick is; outer
// corners round and inner ones small. The one picked is round all over in the tonal selected fill with its own icon,
// filled, where a share holds the widest label with its glyph (narrower, its label alone, so none is cut);
// the others show their label only, as the Pixel's Style · Colour · Size bar does. A held segment presses its inner
// corners in and grows by ButtonVariants.pressedGrowth, the segments beside it giving up the room, on the press tokens.
// Its filters below it stay chips (PopupChipRow). `options` is [{ key, label, icon, name (objectName), said (for a screen reader, the label else) }]; `current` the
// key picked; `picked` says a tap.
Item {
    id: root
    property var options: []
    property string current
    signal picked(string key)

    readonly property real gap: ButtonVariants.connected.gap
    readonly property real share: Math.max(0, root.width - root.gap * Math.max(0, root.options.length - 1)) / Math.max(1, root.options.length)
    property int revision: 0 // itemAt() doesn't notify: the bindings that read it read this too
    // A held segment's growth, as a share of a segment, and what each of its neighbours gives up of it
    function growth(index) {
        root.revision;
        return ButtonVariants.pressedGrowth * (segments.itemAt(index)?.held ?? 0);
    }
    function given(index) {
        return index < 0 || index >= root.options.length ? 0 : root.growth(index) / ((index > 0) + (index < root.options.length - 1));
    }
    // The widest segment with its glyph, from its label and glyph alone: no glyph shown or hidden changes it
    readonly property real widest: {
        root.revision;
        let widest = 0;
        for (let i = 0; i < segments.count; i++)
            widest = Math.max(widest, segments.itemAt(i)?.shownWidth ?? 0);
        return widest;
    }
    readonly property bool glyphFits: root.widest <= root.share
    implicitHeight: ButtonVariants.sizes.small.height
    // Room for a neighbour's press too, which takes up to pressedGrowth of a segment
    implicitWidth: Math.ceil(root.widest / (1 - ButtonVariants.pressedGrowth)) * root.options.length + root.gap * Math.max(0, root.options.length - 1)

    Repeater {
        id: segments
        model: root.options
        onItemAdded: root.revision++
        onItemRemoved: root.revision++
        ConnectedButton {
            id: segment
            required property var modelData
            required property int index
            readonly property Item before: {
                root.revision;
                return segment.index > 0 ? segments.itemAt(segment.index - 1) : null;
            }
            objectName: segment.modelData.name ?? ""
            // Widths are shares of the row, not of the label, so the icon coming changes no segment's width. Its edges
            // are whole pixels: a share of a row that doesn't divide (a third of 716) put a segment, and the label
            // centred in it, between two pixels, which drew its text soft
            readonly property real start: segment.before ? segment.before.start + segment.before.span + root.gap : 0
            readonly property real span: root.share * (1 + root.growth(segment.index) - root.given(segment.index - 1) - root.given(segment.index + 1))
            x: Math.round(segment.start)
            width: Math.round(segment.start + segment.span) - Math.round(segment.start)
            height: root.height
            selected: segment.modelData.key === root.current
            roundStart: segment.index === 0
            roundEnd: segment.index === root.options.length - 1
            label: segment.modelData.label
            Accessible.name: segment.modelData.said ?? segment.label
            symbol: segment.modelData.icon ?? ""
            symbolShown: segment.selected && root.glyphFits
            symbolFilled: true
            onClicked: root.picked(segment.modelData.key)
        }
    }
}
