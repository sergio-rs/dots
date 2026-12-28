import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland

Scope {
    id: root
    property string protectionMessage: ""
    property var focusedScreen: Quickshell.screens.find(s => s.name === Hyprland.focusedMonitor?.name)

    property string currentIndicator: "volume"
    property var indicators: [
        {
            id: "volume",
            sourceUrl: "indicators/VolumeIndicator.qml"
        },
        {
            id: "brightness",
            sourceUrl: "indicators/BrightnessIndicator.qml"
        },
        {
            id: "gamma",
            sourceUrl: "indicators/GammaIndicator.qml"
        },
    ]

    function triggerOsd() {
        GlobalStates.osdVolumeOpen = true;
        osdTimeout.restart();
    }

    // A key brings the OSD up at once (its layer isn't animated: hypr/custom/rules.lua). It leaves on a fade, drawn
    // until the fade ends, and a key mid-fade brings it straight back.
    property real osdOpacity: 0
    readonly property alias drawn: osdLoader.active // Its window exists
    NumberAnimation {
        id: osdFadeOut
        target: root
        property: "osdOpacity"
        to: 0
        duration: Tokens.motion.exit.duration
        easing.type: Tokens.motion.exit.type
        easing.bezierCurve: Tokens.motion.exit.bezierCurve
        onFinished: root.protectionMessage = ""
    }
    Connections {
        target: GlobalStates
        function onOsdVolumeOpenChanged() {
            if (GlobalStates.osdVolumeOpen) {
                osdFadeOut.stop();
                root.osdOpacity = 1;
            } else {
                osdFadeOut.restart();
            }
        }
    }

    Timer {
        id: osdTimeout
        interval: Config.options.osd.timeout
        repeat: false
        running: false
        onTriggered: GlobalStates.osdVolumeOpen = false
    }

    Connections {
        target: Brightness
        function onBrightnessChanged() {
            if (Date.now() < GlobalStates.osdQuietUntil)
                return;
            root.protectionMessage = "";
            root.currentIndicator = "brightness";
            root.triggerOsd();
        }
    }

    Connections {
        target: Hyprsunset
        function onGammaChangeAttempt() {
            if (Date.now() < GlobalStates.osdQuietUntil)
                return;
            root.protectionMessage = "";
            root.currentIndicator = "gamma";
            root.triggerOsd();
        }
    }

    Connections {
        // Listen to volume changes
        target: Audio.sink?.audio ?? null
        function onVolumeChanged() {
            if (!Audio.ready || Date.now() < GlobalStates.osdQuietUntil)
                return;
            root.currentIndicator = "volume";
            root.triggerOsd();
        }
        function onMutedChanged() {
            if (!Audio.ready || Date.now() < GlobalStates.osdQuietUntil)
                return;
            root.currentIndicator = "volume";
            root.triggerOsd();
        }
    }

    Connections {
        // Listen to protection triggers
        target: Audio
        function onSinkProtectionTriggered(reason) {
            root.protectionMessage = reason;
            root.currentIndicator = "volume";
            root.triggerOsd();
        }
    }

    Loader {
        id: osdLoader
        active: GlobalStates.osdVolumeOpen || root.osdOpacity > 0

        sourceComponent: PanelWindow {
            id: osdRoot
            color: "transparent"

            Connections {
                target: root
                function onFocusedScreenChanged() {
                    osdRoot.screen = root.focusedScreen;
                }
            }

            WlrLayershell.namespace: "quickshell:onScreenDisplay"
            WlrLayershell.layer: WlrLayer.Overlay
            // Centred under the bar, as far from it as the bar's cards (rather than the Pixel's right edge)
            anchors {
                top: !Config.options.bar.bottom
                bottom: Config.options.bar.bottom
            }
            margins {
                top: Appearance.sizes.barReservedHeight + Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
                bottom: Appearance.sizes.barReservedHeight + Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
            }
            mask: Region {} // It only shows a value, so the pointer passes through it to what is under it

            // Never an exclusiveZone: assigning one turns Ignore back to Normal (PopupFrame.qml)
            exclusionMode: ExclusionMode.Ignore

            implicitWidth: osdValuesWrapper.implicitWidth
            implicitHeight: osdValuesWrapper.implicitHeight
            visible: osdLoader.active

            Item {
                id: osdValuesWrapper
                implicitWidth: contentColumn.implicitWidth
                implicitHeight: contentColumn.implicitHeight
                opacity: root.osdOpacity
                layer.enabled: root.osdOpacity < 1 // Fades as one surface, its shadow not showing through the pill

                Column { // The pill, its warning under it
                    id: contentColumn
                    spacing: 0

                    Loader {
                        id: osdIndicatorLoader
                        source: root.indicators.find(i => i.id === root.currentIndicator)?.sourceUrl
                    }
                    Item {
                        id: protectionMessageWrapper
                        anchors.horizontalCenter: parent.horizontalCenter
                        implicitHeight: protectionMessage.implicitHeight + Appearance.sizes.elevationMargin
                        implicitWidth: Appearance.sizes.osdNoticeWidth + 2 * Appearance.sizes.elevationMargin
                        visible: root.protectionMessage !== ""

                        StyledRectangularShadow {
                            target: protectionMessage
                        }
                        NoticeBox {
                            id: protectionMessage
                            anchors {
                                fill: parent
                                margins: Appearance.sizes.elevationMargin
                                topMargin: 0 // The pill above it keeps its own margin for its shadow
                            }
                            error: true
                            materialIcon: "dangerous"
                            text: root.protectionMessage
                        }
                    }
                }
            }
        }
    }

    IpcHandler {
        target: "osdVolume"

        function trigger() {
            root.triggerOsd();
        }

        function hide() {
            GlobalStates.osdVolumeOpen = false;
        }

        function toggle() {
            GlobalStates.osdVolumeOpen = !GlobalStates.osdVolumeOpen;
        }
    }
    GlobalShortcut {
        name: "osdVolumeTrigger"
        description: "Triggers volume OSD on press"

        onPressed: {
            root.triggerOsd();
        }
    }
    GlobalShortcut {
        name: "osdVolumeHide"
        description: "Hides volume OSD on press"

        onPressed: {
            GlobalStates.osdVolumeOpen = false;
        }
    }
}
