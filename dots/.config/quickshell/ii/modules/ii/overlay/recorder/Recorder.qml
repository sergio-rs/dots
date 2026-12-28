pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Quickshell
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.overlay

StyledOverlayWidget {
    id: root
    title: Translation.tr("Recorder")
    minimumWidth: 310
    minimumHeight: 130

    contentItem: OverlayBackground {
        id: contentItem
        radius: root.contentRadius
        ColumnLayout {
            id: contentColumn
            anchors.centerIn: parent
            spacing: Tokens.space.groupGap

            Row {
                Layout.alignment: Qt.AlignHCenter | Qt.AlignVCenter
                spacing: Tokens.space.groupGap

                PopupButton {
                    variant: "tonal"
                    size: "medium"
                    symbol: "screenshot_region"
                    tip: Translation.tr("Screenshot region")
                    onClicked: {
                        GlobalStates.overlayOpen = false;
                        Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "region", "screenshot"]);
                    }
                }

                PopupButton {
                    variant: "tonal"
                    size: "medium"
                    symbol: "photo_camera"
                    tip: Translation.tr("Screenshot")
                    onClicked: {
                        GlobalStates.overlayOpen = false;
                        Quickshell.execDetached(["bash", "-c", "grim - | wl-copy"]);
                    }
                }

                PopupButton {
                    variant: "tonal"
                    size: "medium"
                    symbol: "screen_record"
                    tip: Translation.tr("Record region")
                    onClicked: {
                        GlobalStates.overlayOpen = false;
                        Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "region", "recordWithSound"]);
                    }
                }
                
                PopupButton {
                    variant: "tonal"
                    size: "medium"
                    symbol: "capture"
                    tip: Translation.tr("Record screen")
                    onClicked: {
                        GlobalStates.overlayOpen = false;
                        Quickshell.execDetached([Directories.recordScriptPath, "--fullscreen", "--sound"]);
                    }
                }
            }

            PopupButton {
                Layout.alignment: Qt.AlignHCenter | Qt.AlignVCenter
                variant: "outlined"
                symbol: "animated_images"
                label: Translation.tr("Open recordings folder")
                onClicked: {
                    GlobalStates.overlayOpen = false;
                    Qt.openUrlExternally(`file://${Config.options.screenRecord.savePath}`);
                }
            }
        }
    }
}
