import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell.Io
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland

Scope {
    id: root
    property int sidebarWidth: Appearance.sizes.sidebarRightWidth

    readonly property SidebarSlide slide: GlobalStates.sidebarRightSlide
    SidebarOpenTimer { // Logs nothing unless QS_SIDEBAR_TIMING=1
        name: "right"
        open: GlobalStates.sidebarRightOpen
        progress: slide.progress
        window: sidebarContentLoader.Window.window
    }

    PanelWindow {
        id: panelWindow
        visible: slide.shown
        Component.onCompleted: DemoProbe.add("quickshell:sidebarRight", panelWindow) // On a fixture only
        mask: GlobalStates.sidebarRightOpen ? null : closingMask // Closing, it lets the pointer through
        Region {
            id: closingMask
        }

        function hide() {
            GlobalStates.sidebarRightOpen = false;
        }

        exclusiveZone: 0
        implicitWidth: sidebarWidth
        WlrLayershell.namespace: "quickshell:sidebarRight"
        WlrLayershell.keyboardFocus: GlobalStates.sidebarRightOpen ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        color: "transparent"

        anchors {
            top: true
            right: true
            bottom: true
        }

        // In the focus grab while it's open and up: the window stays up as it slides away, and may be opened again then
        function grab() {
            if (GlobalStates.sidebarRightOpen && panelWindow.visible)
                GlobalFocusGrab.addDismissable(panelWindow);
            else
                GlobalFocusGrab.removeDismissable(panelWindow);
        }
        onVisibleChanged: panelWindow.grab()
        Connections {
            target: GlobalStates
            function onSidebarRightOpenChanged() {
                panelWindow.grab();
            }
        }
        Connections {
            target: GlobalFocusGrab
            function onDismissed() {
                if (Immich.full?.key === "files") { // A task's picture goes first, the sidebar on the next click outside
                    Qt.callLater(panelWindow.grab);
                    return;
                }
                panelWindow.hide();
            }
        }

        Loader {
            id: sidebarContentLoader
            active: slide.shown || Config?.options.sidebar.keepRightSidebarLoaded
            opacity: slide.opacity
            transform: Translate {
                x: slide.offset(panelWindow.width)
            }
            anchors {
                fill: parent
                margins: Appearance.sizes.hyprlandGapsOut
                leftMargin: Appearance.sizes.elevationMargin
            }
            width: sidebarWidth - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
            height: parent.height - Appearance.sizes.hyprlandGapsOut * 2

            focus: GlobalStates.sidebarRightOpen
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape) {
                    if (sidebarContentLoader.item?.detail) // A setting's page goes back to the tiles first
                        sidebarContentLoader.item.back(true);
                    else
                        panelWindow.hide();
                }
            }

            sourceComponent: SidebarRightContent {}
        }
    }

    IpcHandler {
        target: "sidebarRight"

        function toggle(): void {
            GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen;
        }

        function close(): void {
            GlobalStates.sidebarRightOpen = false;
        }

        function open(): void {
            GlobalStates.sidebarRightOpen = true;
        }
    }

    GlobalShortcut {
        name: "sidebarRightToggle"
        description: "Toggles right sidebar on press"

        onPressed: {
            GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen;
        }
    }
    GlobalShortcut {
        name: "sidebarRightOpen"
        description: "Opens right sidebar on press"

        onPressed: {
            GlobalStates.sidebarRightOpen = true;
        }
    }
    GlobalShortcut {
        name: "sidebarRightClose"
        description: "Closes right sidebar on press"

        onPressed: {
            GlobalStates.sidebarRightOpen = false;
        }
    }
}
