import QtQuick
import qs.modules.common
import qs.modules.common.widgets

// A screen drawn to scale, as large as it fits, with a layout's slots on it (WindowLayouts.drawn): each one's icon, or the
// symbol of what it is. A layout's large drawing puts buttons of its own on it instead, each in its `placed` box.
Item {
    id: root
    property var slots: []
    property real ratio: 16 / 9 // The real screen's, so a screen that stands up is drawn so
    property real padding: Appearance.sizes.iconTextSpacingCompact
    property real iconSize: Appearance.sizes.rowIconSlot
    default property alias content: inner.data

    function placed(box) { // A part of the screen, in pixels: half a gap in from its slot's edges
        const gap = Tokens.space.connectedGap / 2;
        const left = Math.round(box[0] * inner.width + gap), top = Math.round(box[1] * inner.height + gap);
        return Qt.rect(left, top, Math.round((box[0] + box[2]) * inner.width - gap) - left, Math.round((box[1] + box[3]) * inner.height - gap) - top);
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.round(Math.min(root.width, root.height * root.ratio))
        height: Math.round(Math.min(root.height, root.width / root.ratio))
        radius: Tokens.shape.small
        color: Tokens.color.surfaceContainerLowest

        Item {
            id: inner
            anchors.fill: parent
            anchors.margins: root.padding

            Repeater {
                model: root.slots.length
                Rectangle {
                    id: slot
                    required property int index
                    readonly property var drawn: root.slots[slot.index] ?? null
                    readonly property rect place: slot.drawn ? root.placed(slot.drawn.box) : Qt.rect(0, 0, 0, 0)
                    x: slot.place.x
                    y: slot.place.y
                    width: slot.place.width
                    height: slot.place.height
                    radius: Tokens.shape.extraSmall
                    color: Tokens.color.surfaceContainerHighest
                    opacity: slot.drawn?.faint ? Tokens.state.disabledContent : 1
                    IconOrSymbol {
                        anchors.centerIn: parent
                        implicitSize: Math.min(root.iconSize, slot.width - 2 * Tokens.space.connectedGap, slot.height - 2 * Tokens.space.connectedGap)
                        icon: slot.drawn?.icon ?? ""
                        symbol: slot.drawn?.symbol ?? ""
                    }
                }
            }
        }
    }
}
