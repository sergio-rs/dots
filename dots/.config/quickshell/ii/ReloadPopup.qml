import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

/**
 * Says at the top of the screen that the shell has reloaded, or that it couldn't and why. It goes by itself, as its
 * bar counts down; the pointer on it holds the count, and a press closes it. It's in place of Quickshell's own popup,
 * which shell.qml turns off (QS_NO_RELOAD_POPUP).
 */
Scope {
    id: root

    property bool shown: false
    property string problem: "" // Why the last reload failed, or nothing if it didn't
    readonly property bool worked: root.problem === ""
    // How long the popup stays up: a wait the countdown bar shows, not a motion's time
    readonly property int shownFor: root.worked ? 1000 : 10000

    function tell(problem) {
        root.shown = false; // A failure on top of another gets a popup, and a countdown, of its own
        root.problem = problem;
        root.shown = true;
    }

    Connections {
        target: Quickshell
        function onReloadCompleted() {
            root.tell("");
        }
        function onReloadFailed(errorString: string) {
            root.tell(errorString || Translation.tr("No reason given"));
        }
    }

    LazyLoader {
        activeAsync: root.shown

        PanelWindow {
            WlrLayershell.namespace: "quickshell:reloadPopup"
            anchors.top: true
            exclusiveZone: 0
            color: "transparent"
            implicitWidth: card.implicitWidth + Appearance.sizes.elevationMargin * 2
            implicitHeight: card.implicitHeight + Appearance.sizes.elevationMargin * 2

            StyledRectangularShadow {
                target: card
            }

            Rectangle {
                id: card
                readonly property color ink: root.worked ? Tokens.color.onSuccessContainer : Tokens.color.onErrorContainer

                anchors.centerIn: parent
                implicitWidth: said.implicitWidth + Appearance.sizes.dialogButtonPadding * 2
                implicitHeight: said.implicitHeight + Appearance.sizes.dialogButtonPadding * 2
                radius: Tokens.shape.medium
                color: root.worked ? Tokens.color.successContainer : Tokens.color.errorContainer

                HoverHandler {
                    id: reader
                }
                TapHandler {
                    onPressedChanged: if (pressed) root.shown = false
                }

                ColumnLayout {
                    id: said
                    anchors.centerIn: parent
                    spacing: Appearance.sizes.sectionSpacing

                    StyledText {
                        text: root.worked ? Translation.tr("Quickshell reloaded") : Translation.tr("Quickshell: Reload failed")
                        color: card.ink
                        font.pixelSize: Appearance.font.pixelSize.large
                    }

                    StyledText {
                        visible: !root.worked
                        text: root.problem
                        color: card.ink
                        font {
                            family: Appearance.font.family.monospace
                            pixelSize: Appearance.font.pixelSize.small
                        }
                    }

                    StyledProgressBar {
                        Layout.fillWidth: true
                        highlightColor: card.ink
                        trackColor: ColorUtils.transparentize(card.ink, 0.75)

                        NumberAnimation on value { // A countdown: time, not motion
                            from: 1
                            to: 0
                            duration: root.shownFor
                            easing.type: Easing.BezierSpline
                            easing.bezierCurve: Tokens.motion.linear
                            paused: reader.hovered
                            onFinished: root.shown = false
                        }
                    }
                }
            }
        }
    }
}
