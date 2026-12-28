pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// The capture pill's card: the four ways to capture, by name, or while recording how long it has run and Stop.
// Stop takes the width of the four buttons, so the card keeps one width and the ticking time never resizes it.
PopupFrame {
    id: root
    objectName: "captureMenu"
    name: "capture"
    style: PopupFrame.Card
    property string screenName
    readonly property var buttons: Config.options.bar.utilButtons
    readonly property string elapsed: {
        const s = Capture.recordingSeconds;
        const pad = n => String(n).padStart(2, "0");
        return s >= 3600 ? `${Math.floor(s / 3600)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}` : `${pad(Math.floor(s / 60))}:${pad(s % 60)}`;
    }
    function run(action) {
        root.forceClose(true);
        action();
    }
    onFocusableChanged: {
        if (root.focusable)
            (Capture.recording ? stopButton : choices.children.find(button => button.visible))?.forceActiveFocus();
    }

    ColumnLayout {
        anchors.centerIn: parent
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            Layout.fillWidth: true
            icon: Capture.recording ? "stop_circle" : "screenshot_region"
            title: Capture.recording ? Translation.tr("Recording %1").arg(root.elapsed) : Translation.tr("Capture")
            subtitle: Capture.recording ? Translation.tr("Saved when you stop") : Translation.tr("Click the icon to screenshot an area")
            tone: Capture.recording ? "error" : "neutral"
        }

        PopupButton {
            id: stopButton
            objectName: "capture:stop"
            visible: Capture.recording
            Layout.fillWidth: true
            Layout.preferredWidth: choices.implicitWidth
            variant: "filled"
            symbol: "stop_circle"
            label: Translation.tr("Stop")
            onClicked: root.run(Capture.stop)
        }

        GridLayout { // Each column as wide as its own longest label: halves would cut the longest of all short
            id: choices
            visible: !Capture.recording
            Layout.fillWidth: true
            columns: 2
            columnSpacing: Appearance.sizes.sectionItemSpacing
            rowSpacing: Appearance.sizes.sectionItemSpacing
            PopupButton {
                objectName: "capture:screenshotArea"
                visible: root.buttons.showScreenSnip
                Layout.fillWidth: true
                symbol: "screenshot_region"
                label: Translation.tr("Screenshot an area")
                onClicked: root.run(Capture.screenshotArea)
            }
            PopupButton {
                objectName: "capture:screenshotScreen"
                visible: root.buttons.showScreenSnip
                Layout.fillWidth: true
                symbol: "screenshot_monitor"
                label: Translation.tr("Screenshot the whole screen")
                onClicked: root.run(() => Capture.screenshotScreen(root.screenName))
            }
            PopupButton {
                objectName: "capture:recordArea"
                visible: root.buttons.showScreenRecord
                Layout.fillWidth: true
                symbol: "videocam"
                label: Translation.tr("Record an area")
                onClicked: root.run(Capture.recordArea)
            }
            PopupButton {
                objectName: "capture:recordScreen"
                visible: root.buttons.showScreenRecord
                Layout.fillWidth: true
                symbol: "screen_record"
                label: Translation.tr("Record the screen")
                onClicked: root.run(Capture.recordScreen)
            }
        }
    }
}
