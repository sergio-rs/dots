import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: root
    property rect area

    color: "transparent"
    WlrLayershell.namespace: "quickshell:regionSelector"
    WlrLayershell.layer: WlrLayer.Overlay
    exclusionMode: ExclusionMode.Ignore
    anchors {
        left: true
        right: true
        top: true
        bottom: true
    }
    mask: Region {} // Clicks go through

    DashedBorder { // Just outside the area, so it isn't in the recording
        x: Math.round(root.area.x) - borderWidth
        y: Math.round(root.area.y) - borderWidth
        width: Math.round(root.area.width) + borderWidth * 2
        height: Math.round(root.area.height) + borderWidth * 2
        color: Tokens.dark ? ColorUtils.mix(Tokens.color.onSurface, Tokens.color.secondary, 0.5) : ColorUtils.mix(Tokens.color.surface, Tokens.color.onSecondary, 0.5)
        dashLength: 8
        gapLength: 4
        borderWidth: 1
        opacity: 0.9
    }
}
