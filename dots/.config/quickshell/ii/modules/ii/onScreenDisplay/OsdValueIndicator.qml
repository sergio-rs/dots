import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// The Pixel's volume panel lying under the bar: a pill round M3 Expressive's medium slider, its fill running from the
// start to a handle, its icon at the track's start. The value follows the keys at once.
Item {
    id: root
    required property real value
    required property string icon
    required property string name
    property real from: 0
    property real to: 1
    readonly property real position: Math.max(0, Math.min(1, (value - from) / (to - from)))

    Accessible.role: Accessible.Indicator
    Accessible.name: name

    // The shadow's room on every side
    implicitWidth: panel.width + 2 * Appearance.sizes.elevationMargin
    implicitHeight: panel.height + 2 * Appearance.sizes.elevationMargin

    StyledRectangularShadow {
        target: panel
    }
    Rectangle {
        id: panel
        x: Appearance.sizes.elevationMargin
        y: Appearance.sizes.elevationMargin
        width: Appearance.sizes.osdWidth
        height: Appearance.sizes.osdHeight
        radius: Tokens.shape.full
        color: Tokens.color.surfaceContainer

        Item {
            id: track
            anchors {
                fill: parent
                margins: Appearance.sizes.osdPadding
            }
            readonly property real handleThickness: Appearance.sizes.osdHandleThickness
            readonly property real gap: Appearance.sizes.osdHandleGap
            // The handle is taller than the track, so its ends stop where the pill's round end is still as tall as it
            readonly property real pillRadius: panel.height / 2
            readonly property real handleEndInset: pillRadius - Math.sqrt(pillRadius * pillRadius - Math.pow(Appearance.sizes.osdHandleLength / 2, 2)) - Appearance.sizes.osdPadding
            readonly property real handleTravel: width - 2 * handleEndInset - handleThickness
            readonly property real handleAt: handleEndInset + handleThickness / 2 + root.position * handleTravel
            readonly property real fillEnd: Math.max(0, handleAt - handleThickness / 2 - gap)
            readonly property real restStart: handleAt + handleThickness / 2 + gap
            // Inset as M3's, or past where the rest starts at 0, so the handle's gap never cuts it
            readonly property real iconInset: Math.max(Appearance.sizes.quickSliderIconInset, handleEndInset + handleThickness + gap)

            Rectangle { // What is left past the handle: square where it meets the handle, a pill's end in the pill
                x: track.restStart
                width: Math.max(0, parent.width - x)
                height: parent.height
                visible: width > 0
                color: Tokens.color.surfaceContainerHighest
                topLeftRadius: Tokens.shape.trackInside
                bottomLeftRadius: Tokens.shape.trackInside
                topRightRadius: Tokens.shape.full
                bottomRightRadius: Tokens.shape.full
            }
            Rectangle {
                id: fill
                objectName: "osdFill"
                width: track.fillEnd
                height: parent.height
                visible: width > 0
                color: Tokens.color.primary
                topLeftRadius: Tokens.shape.full
                bottomLeftRadius: Tokens.shape.full
                topRightRadius: Tokens.shape.trackInside
                bottomRightRadius: Tokens.shape.trackInside
            }
            MaterialSymbol {
                objectName: "osdIcon"
                anchors.verticalCenter: parent.verticalCenter
                x: track.iconInset
                iconSize: Appearance.sizes.osdIconSize
                renderType: Text.QtRendering
                text: root.icon
                // On the fill once it reaches the icon's middle
                color: fill.width >= x + width / 2 ? Tokens.color.onPrimary : Tokens.color.onSurfaceVariant
            }
            Rectangle { // The handle, taller than the track, over the icon as it passes
                anchors.verticalCenter: parent.verticalCenter
                x: track.handleAt - width / 2
                width: track.handleThickness
                height: Appearance.sizes.osdHandleLength
                radius: Tokens.shape.full
                color: Tokens.color.primary
            }
        }
    }
}
