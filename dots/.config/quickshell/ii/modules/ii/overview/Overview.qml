import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import Qt.labs.synchronizer
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland

Scope {
    id: overviewScope
    property bool dontAutoCancelSearch: false

    PanelWindow {
        id: panelWindow
        property string searchingText: ""
        readonly property HyprlandMonitor monitor: Hyprland.monitorFor(panelWindow.screen)
        property bool monitorIsFocused: (Hyprland.focusedMonitor?.id == monitor?.id)
        visible: GlobalStates.overviewOpen
        Component.onCompleted: DemoProbe.add("quickshell:overview", panelWindow)

        WlrLayershell.namespace: "quickshell:overview"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.keyboardFocus: GlobalStates.overviewOpen ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        color: "transparent"

        mask: Region {
            item: !GlobalStates.overviewOpen ? null : (ShellPicker.inSearch ? pickerBackdrop : columnLayout)
        }

        anchors {
            top: true
            bottom: true
            left: true
            right: true
        }

        Connections {
            target: GlobalStates
            function onOverviewOpenChanged() {
                if (!GlobalStates.overviewOpen) {
                    overviewScope.dontAutoCancelSearch = false;
                    GlobalFocusGrab.dismiss();
                    // After a choice's own answer (a row closes the overview before it runs)
                    Qt.callLater(() => {
                        if (!GlobalStates.overviewOpen && ShellPicker.inSearch)
                            ShellPicker.dismiss();
                    });
                } else {
                    Cliphist.noteTarget();
                    if (!overviewScope.dontAutoCancelSearch) {
                        searchWidget.cancelSearch();
                    }
                    GlobalFocusGrab.addDismissable(panelWindow);
                }
            }
        }

        Connections {
            target: GlobalFocusGrab
            function onDismissed() {
                GlobalStates.overviewOpen = false;
            }
        }
        implicitWidth: columnLayout.implicitWidth
        implicitHeight: columnLayout.implicitHeight

        function setSearchingText(text) {
            LauncherSearch.layouts = false;
            searchWidget.setSearchingText(text);
            searchWidget.focusFirstItem();
        }

        // A script's question (ShellPicker) takes the whole screen's clicks: one outside the
        // search dismisses it, as Esc does, rather than relying on the focus grab
        MouseArea {
            id: pickerBackdrop
            anchors.fill: parent
            visible: GlobalStates.overviewOpen && ShellPicker.inSearch
            onClicked: GlobalStates.overviewOpen = false
        }

        Column {
            id: columnLayout
            visible: GlobalStates.overviewOpen
            anchors {
                horizontalCenter: parent.horizontalCenter
                top: parent.top
            }
            spacing: -8

            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape) {
                    GlobalStates.overviewOpen = false;
                }
            }

            SearchWidget {
                id: searchWidget
                anchors.horizontalCenter: parent.horizontalCenter
                Synchronizer on searchingText {
                    property alias source: panelWindow.searchingText
                }
            }

            Loader {
                id: overviewLoader
                anchors.horizontalCenter: parent.horizontalCenter
                active: GlobalStates.overviewOpen && (Config?.options.overview.enable ?? true)
                visible: (panelWindow.searchingText == "") && !ShellPicker.inSearch && !LauncherSearch.layouts
                sourceComponent: OverviewWidget {
                    screen: panelWindow.screen
                }
            }
        }
    }

    function openPicker() {
        overviewScope.dontAutoCancelSearch = true;
        panelWindow.setSearchingText("");
        GlobalStates.overviewOpen = true;
    }

    IpcHandler {
        target: "picker"

        // A choice a script asks for here (ShellPicker); "ok" once it shows
        function open(request: string): string {
            if (/"mode"\s*:\s*"(files|folder)"/.test(request))
                return "files go to the filePicker target";
            const result = ShellPicker.open(request);
            if (result === "ok")
                overviewScope.openPicker();
            return result;
        }
        // The request being shown, "" for none: the script's way to tell the shell went away
        function pending(): string {
            return ShellPicker.requestId;
        }
    }

    function toggleClipboard() {
        if (GlobalStates.overviewOpen && overviewScope.dontAutoCancelSearch) {
            GlobalStates.overviewOpen = false;
            return;
        }
        overviewScope.dontAutoCancelSearch = true;
        GlobalStates.overviewOpen = true; // First, as what a row does depends on the window under it (Cliphist.target)
        panelWindow.setSearchingText(Config.options.search.prefix.clipboard);
    }

    // Super+O: the layouts, or with one's tile in front, what goes in it
    function toggleLayouts() {
        if (GlobalStates.overviewOpen && LauncherSearch.layouts) {
            GlobalStates.overviewOpen = false;
            return;
        }
        if (!GlobalStates.overviewOpen && ToplevelManager.activeToplevel?.appId === "hyprlayout-slot")
            return WindowLayouts.fillFocused();
        ShellPicker.dismiss();
        overviewScope.dontAutoCancelSearch = true;
        GlobalStates.overviewOpen = true;
        LauncherSearch.layouts = true;
        searchWidget.focusSearchInput();
    }
    // Their first answer, before they are asked for
    Timer {
        interval: 5000
        running: true
        onTriggered: WindowLayouts.ask()
    }

    function toggleEmojis() {
        if (GlobalStates.overviewOpen && overviewScope.dontAutoCancelSearch) {
            GlobalStates.overviewOpen = false;
            return;
        }
        overviewScope.dontAutoCancelSearch = true;
        panelWindow.setSearchingText(Config.options.search.prefix.emojis);
        GlobalStates.overviewOpen = true;
    }

    IpcHandler {
        target: "search"

        function toggle() {
            GlobalStates.overviewOpen = !GlobalStates.overviewOpen;
        }
        function workspacesToggle() {
            GlobalStates.overviewOpen = !GlobalStates.overviewOpen;
        }
        function close() {
            GlobalStates.overviewOpen = false;
        }
        function open() {
            GlobalStates.overviewOpen = true;
        }
        function toggleReleaseInterrupt() {
            GlobalStates.superReleaseMightTrigger = false;
        }
        function clipboardToggle() {
            overviewScope.toggleClipboard();
        }
        function layoutsToggle() {
            overviewScope.toggleLayouts();
        }
        function emojiToggle() {
            overviewScope.toggleEmojis();
        }
    }

    GlobalShortcut {
        name: "searchToggle"
        description: "Toggles search on press"

        onPressed: {
            GlobalStates.overviewOpen = !GlobalStates.overviewOpen;
        }
    }
    GlobalShortcut {
        name: "overviewWorkspacesClose"
        description: "Closes overview on press"

        onPressed: {
            GlobalStates.overviewOpen = false;
        }
    }
    GlobalShortcut {
        name: "overviewWorkspacesToggle"
        description: "Toggles overview on press"

        onPressed: {
            GlobalStates.overviewOpen = !GlobalStates.overviewOpen;
        }
    }
    GlobalShortcut {
        name: "searchToggleRelease"
        description: "Toggles search on release"

        onPressed: {
            GlobalStates.superReleaseMightTrigger = true;
        }

        onReleased: {
            if (!GlobalStates.superReleaseMightTrigger) {
                GlobalStates.superReleaseMightTrigger = true;
                return;
            }
            GlobalStates.overviewOpen = !GlobalStates.overviewOpen;
        }
    }
    GlobalShortcut {
        name: "searchToggleReleaseInterrupt"
        description: "Interrupts possibility of search being toggled on release. " + "This is necessary because GlobalShortcut.onReleased in quickshell triggers whether or not you press something else while holding the key. " + "To make sure this works consistently, use binditn = MODKEYS, catchall in an automatically triggered submap that includes everything."

        onPressed: {
            GlobalStates.superReleaseMightTrigger = false;
        }
    }
    GlobalShortcut {
        name: "overviewClipboardToggle"
        description: "Toggle clipboard query on overview widget"

        onPressed: {
            overviewScope.toggleClipboard();
        }
    }

    GlobalShortcut {
        name: "overviewLayoutsToggle"
        description: "Toggle the layouts of windows on overview widget"

        onPressed: {
            overviewScope.toggleLayouts();
        }
    }

    GlobalShortcut {
        name: "overviewEmojiToggle"
        description: "Toggle emoji query on overview widget"

        onPressed: {
            overviewScope.toggleEmojis();
        }
    }
}
