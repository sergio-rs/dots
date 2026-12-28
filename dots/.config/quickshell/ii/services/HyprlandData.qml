pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland

/**
 * Provides access to some Hyprland data not available in Quickshell.Hyprland.
 */
Singleton {
    id: root
    property var windowList: []
    property var addresses: []
    property var windowByAddress: ({})
    property var monitors: []
    property var layers: ({})
    // The screens on and the ids each has, as hypr/custom/workspaces.lua shared them out: { name, first, last }. One
    // screen has every id, and with the user's own workspace rules there are none.
    property var workspaceScreens: []

    // Convenient stuff

    function ownWorkspaces(monitorName) {
        return root.workspaceScreens.length > 1 ? root.workspaceScreens.find(screen => screen.name === monitorName) : undefined;
    }

    // What to take off an id of this screen's for its number there: the second screen's 11 is its 1
    function workspaceOffset(monitorName) {
        return (root.ownWorkspaces(monitorName)?.first ?? 1) - 1;
    }

    // The SIZE workspaces the one with this id goes with on this screen. One past the screen's own (its eleventh) keeps
    // its id as its number.
    function workspaceGroup(monitorName, id, size) {
        const own = root.ownWorkspaces(monitorName);
        const inOwn = own !== undefined && id >= own.first && id <= own.last;
        const offset = inOwn ? root.workspaceOffset(monitorName) : 0;
        const first = offset + Math.floor((id - offset - 1) / size) * size + 1;
        return { first: first, last: Math.min(first + size - 1, inOwn ? own.last : Infinity), offset: offset };
    }

    function toplevelsForWorkspace(workspace) {
        return ToplevelManager.toplevels.values.filter(toplevel => {
            const address = `0x${toplevel.HyprlandToplevel?.address}`;
            var win = HyprlandData.windowByAddress[address];
            return win?.workspace?.id === workspace;
        })
    }

    function hyprlandClientsForWorkspace(workspace) {
        return root.windowList.filter(win => win.workspace.id === workspace);
    }

    function clientForToplevel(toplevel) {
        if (!toplevel || !toplevel.HyprlandToplevel) {
            return null;
        }
        const address = `0x${toplevel?.HyprlandToplevel?.address}`;
        return root.windowByAddress[address];
    }

    // Internals

    function updateWindowList() {
        getClients.running = true;
    }

    function updateLayers() {
        getLayers.running = true;
    }

    function updateMonitors() {
        getMonitors.running = true;
    }

    function updateAll() {
        updateWindowList();
        updateMonitors();
    }

    function biggestWindowForWorkspace(workspaceId) {
        const windowsInThisWorkspace = HyprlandData.windowList.filter(w => w.workspace.id == workspaceId);
        return windowsInThisWorkspace.reduce((maxWin, win) => {
            const maxArea = (maxWin?.size?.[0] ?? 0) * (maxWin?.size?.[1] ?? 0);
            const winArea = (win?.size?.[0] ?? 0) * (win?.size?.[1] ?? 0);
            return winArea > maxArea ? win : maxWin;
        }, null);
    }

    Component.onCompleted: {
        updateAll();
        updateLayers(); // Then only as the region selector opens: nothing else reads them
    }

    Connections {
        target: Hyprland

        function onRawEvent(event) {
            // console.log("Hyprland raw event:", event.name);
            if (["openlayer", "closelayer", "screencast", "screencastv2"].includes(event.name)) return;
            if (event.name === "changeworkspaceid") { // Quickshell doesn't follow it: its workspaces would keep the old id
                Hyprland.refreshWorkspaces();
                Hyprland.refreshMonitors();
            }
            if (["configreloaded", "monitoradded", "monitorremoved"].includes(event.name)) // It's written by now
                workspaceScreensFile.reload();
            updateAll()
        }
    }

    FileView {
        id: workspaceScreensFile
        path: `${Quickshell.env("XDG_RUNTIME_DIR")}/hypr/${Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE")}/workspace-screens`
        printErrors: false // There is none until Hyprland's files are the ones that write it
        onLoaded: root.workspaceScreens = workspaceScreensFile.text().split("\n").filter(line => line.startsWith("on\t")).map(line => {
            const [, first, last, name] = line.split("\t");
            return { name: name, first: Number(first), last: Number(last) };
        })
    }

    Process {
        id: getClients
        command: ["hyprctl", "clients", "-j"]
        stdout: StdioCollector {
            id: clientsCollector
            onStreamFinished: {
                root.windowList = JSON.parse(clientsCollector.text)
                let tempWinByAddress = {};
                for (var i = 0; i < root.windowList.length; ++i) {
                    var win = root.windowList[i];
                    tempWinByAddress[win.address] = win;
                }
                root.windowByAddress = tempWinByAddress;
                root.addresses = root.windowList.map(win => win.address);
            }
        }
    }

    Process {
        id: getMonitors
        command: ["hyprctl", "monitors", "-j"]
        stdout: StdioCollector {
            id: monitorsCollector
            onStreamFinished: {
                root.monitors = JSON.parse(monitorsCollector.text);
            }
        }
    }

    Process {
        id: getLayers
        command: ["hyprctl", "layers", "-j"]
        stdout: StdioCollector {
            id: layersCollector
            onStreamFinished: {
                root.layers = JSON.parse(layersCollector.text);
            }
        }
    }
}
