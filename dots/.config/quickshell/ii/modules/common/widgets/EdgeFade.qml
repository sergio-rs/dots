import qs.modules.common
import qs.modules.common.functions
import Qt5Compat.GraphicalEffects
import QtQuick

// A scrolling list's rows fade out toward an edge that has more past it, as Android's lists do (top and bottom, or
// left and right for a list that scrolls across), the fade following how
// far there is to scroll (no timed motion: it is where the list is, not something that happens). Set as the list's
// `layer.effect`, with `layer.enabled: true`; StyledFlickable and StyledListView carry it themselves. It fades the list itself (an alpha mask), not a colour laid over it:
// the sidebar's card is see-through (contentTransparency), so a colour on top would let the rows show through and
// their cut edge with them. Only the mask's alpha counts; its colour is the scheme's opaque black.
OpacityMask {
    id: root
    required property Flickable target
    property real size: 40 // end-4's old fade's, in dark mode
    property bool vertical: true

    // The leading fade, the solid middle and the trailing fade, end to end along the way the list scrolls
    component Band: Rectangle {
        required property real from
        required property real span
        x: root.vertical ? 0 : from
        y: root.vertical ? from : 0
        width: root.vertical ? root.target.width : span
        height: root.vertical ? span : root.target.height
    }

    maskSource: Item {
        id: mask
        width: root.target.width
        height: root.target.height
        readonly property real length: root.vertical ? height : width
        readonly property real edge: Math.min(root.size, length / 2)
        // How far the list goes past each edge (its start and its end, along the way it scrolls), in the fade's own
        // length, up to a whole fade
        readonly property real pastTop: root.vertical ? root.target.contentY - root.target.originY + root.target.topMargin
            : root.target.contentX - root.target.originX + root.target.leftMargin
        readonly property real pastBottom: root.vertical
            ? root.target.originY + root.target.contentHeight + root.target.bottomMargin - root.target.contentY - root.target.height
            : root.target.originX + root.target.contentWidth + root.target.rightMargin - root.target.contentX - root.target.width
        readonly property real topFade: edge > 0 ? Math.max(0, Math.min(1, pastTop / edge)) : 0
        readonly property real bottomFade: edge > 0 ? Math.max(0, Math.min(1, pastBottom / edge)) : 0

        Band {
            from: 0
            span: mask.edge
            gradient: Gradient {
                orientation: root.vertical ? Gradient.Vertical : Gradient.Horizontal
                GradientStop { position: 0; color: ColorUtils.applyAlpha(Tokens.color.scrim, 1 - mask.topFade) }
                GradientStop { position: 1; color: ColorUtils.applyAlpha(Tokens.color.scrim, 1) }
            }
        }
        Band {
            from: mask.edge
            span: Math.max(0, mask.length - 2 * mask.edge)
            color: ColorUtils.applyAlpha(Tokens.color.scrim, 1)
        }
        Band {
            from: mask.length - mask.edge
            span: mask.edge
            gradient: Gradient {
                orientation: root.vertical ? Gradient.Vertical : Gradient.Horizontal
                GradientStop { position: 0; color: ColorUtils.applyAlpha(Tokens.color.scrim, 1) }
                GradientStop { position: 1; color: ColorUtils.applyAlpha(Tokens.color.scrim, 1 - mask.bottomFade) }
            }
        }
    }
}
