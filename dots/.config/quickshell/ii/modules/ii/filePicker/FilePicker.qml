import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland

/**
 * The shell's file picker, for a script that asks for files or a folder (ShellPicker's "files"
 * and "folder" modes; hyprlayout.py's "Choose files…"): `qs ipc call filePicker open REQUEST`.
 * Shown while the request is open; a click outside it, Esc or its close button dismiss it.
 */
Scope {
    id: root

    Loader {
        active: ShellPicker.inFiles

        sourceComponent: PanelWindow {
            id: panelWindow
            Component.onCompleted: GlobalFocusGrab.addUngrabbed(panelWindow)
            // the screen the pointer's monitor shows, as the picker is asked for from a keybind there
            screen: Quickshell.screens.find(s => s.name === Hyprland.focusedMonitor?.name) ?? Quickshell.screens[0]

            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.namespace: "quickshell:filePicker"
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"

            anchors {
                top: true
                bottom: true
                left: true
                right: true
            }

            // The whole screen: a click outside the picker dismisses it, and goes no further
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                onClicked: ShellPicker.dismiss()
            }

            FilePickerContent {
                id: content
                anchors {
                    top: parent.top
                    horizontalCenter: parent.horizontalCenter
                    topMargin: Appearance.sizes.barHeight + Appearance.sizes.hyprlandGapsOut
                }
                width: Math.min(Appearance.sizes.wallpaperSelectorWidth, panelWindow.width - 40)
                height: Math.min(Appearance.sizes.wallpaperSelectorHeight, panelWindow.height - anchors.topMargin - 40)
            }
        }
    }

    IpcHandler {
        target: "filePicker"

        // REQUEST as ShellPicker.open takes it, mode "files" or "folder"; "ok" once it shows
        function open(request: string): string {
            if (!/"mode"\s*:\s*"(files|folder)"/.test(request))
                return "only files or folder";
            return ShellPicker.open(request);
        }
        // The request being shown, "" for none
        function pending(): string {
            return ShellPicker.requestId;
        }
    }
}
