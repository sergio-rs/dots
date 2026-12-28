pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// Capture, one pill: a click screenshots an area at once, as end-4's util button did; hovering shows the card
// with each way to capture by name. While a recording runs the pill is a red stop, and a click stops it.
BarPill {
    id: root
    what: Capture.recording ? Translation.tr("Stop recording") : Translation.tr("Capture")
    readonly property var buttons: Config.options.bar.utilButtons
    visible: root.buttons.showScreenSnip || root.buttons.showScreenRecord
    implicitWidth: glyph.implicitWidth + Appearance.sizes.rowPadding * 2
    implicitHeight: Appearance.sizes.barHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    onClicked: {
        popup.forceClose(true);
        if (Capture.recording)
            Capture.stop();
        else if (root.buttons.showScreenSnip)
            Capture.screenshotArea();
        else
            Capture.recordArea();
    }

    RowIcon {
        id: glyph
        anchors.centerIn: parent
        slotted: false
        icon: Capture.recording ? "stop_circle" : "screenshot_region"
        color: Capture.recording ? Tokens.color.error : Tokens.color.onSurfaceVariant
        fill: Capture.recording ? 1 : 0
    }

    BarCard {
        id: popup
        CapturePopup {
            hoverTarget: root
            screenName: root.QsWindow?.window?.screen?.name ?? ""
        }
    }
}
