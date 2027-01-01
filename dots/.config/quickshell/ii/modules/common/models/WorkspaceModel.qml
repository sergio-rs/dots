import QtQuick
import Quickshell.Wayland
import Quickshell.Hyprland
import qs.services
import qs.modules.common as C
import qs.modules.common.functions

NestableObject {
    id: root

    required property var monitor // A HyprlandMonitor: its id and activeWorkspace
    readonly property var liveMonitorData: HyprlandData.monitors.find(m => m.id === monitor?.id)
    readonly property Toplevel activeWindow: ToplevelManager.activeToplevel
    readonly property int activeWorkspace: HiddenWorkspace.own(monitor?.activeWorkspace?.id ?? 1)
    readonly property int shownCount: C.Config.options.bar.workspaces.shown // A group's size: 1 to 10, 11 to 20...
    readonly property var group: HyprlandData.workspaceGroup(root.monitor?.name, root.activeWorkspace, root.shownCount) // Of this monitor's own
    readonly property int activeNumber: activeWorkspace - group.offset // As shown: see getNumberAt
    readonly property var specialWorkspace: liveMonitorData?.specialWorkspace
    readonly property string specialWorkspaceName: specialWorkspace?.name.replace("special:", "") ?? "special"
    readonly property bool specialWorkspaceActive: specialWorkspaceName !== ""

    // The group's workspaces that have windows
    readonly property list<int> withWindows: {
        const { first, last } = root.group;
        return HyprlandData.windowList.map(window => window.workspace?.id ?? 0)
            .filter((id, index, all) => id >= first && id <= last && all.indexOf(id) === index);
    }
    readonly property int leastShown: 3
    // What the bar shows, by workspace id: the first three, those with windows and the one this monitor shows, and an
    // empty one to go to once the last is taken, so moving to an empty one adds nothing. Where the user's own rules have
    // the monitors share the numbers, those the others show are taken too. A dot per workspace kept for nothing (end-4's
    // ten) made the group the bar's widest.
    readonly property list<int> shownIds: {
        const { first, last } = root.group;
        // Not this monitor's: HyprlandData asks hyprctl after each event, so its entry lags the live one a moment
        const others = HyprlandData.monitors.filter(other => other.id !== root.monitor?.id).map(other => other.activeWorkspace?.id ?? 0);
        const taken = [...root.withWindows, ...others];
        const least = Array.from({ length: first > 0 ? root.leastShown : 0 }, (_, index) => first + index); // A named one's id is below 0
        const ids = [...least, ...taken, root.activeWorkspace].filter((id, index, all) => id >= first && id <= last && all.indexOf(id) === index)
            .sort((a, b) => a - b);
        const end = ids[ids.length - 1];
        return end < last && taken.includes(end) ? [...ids, end + 1] : ids;
    }
    readonly property int count: shownIds.length
    readonly property list<bool> occupied: shownIds.map(id => root.withWindows.includes(id))
    // Each one's apps, one for all of an app's windows, in the order they opened: { entry, name, icon, symbol }, as AppSearch
    // has them. By Hyprland's stableId, which only counts up: a window's place changes as it is maximised, and its place in
    // hyprctl's list as it floats.
    readonly property var apps: shownIds.map(id => root.appsOn(id))

    function appsOn(id) {
        const opened = window => parseInt(window.stableId, 16) || 0;
        const windows = HyprlandData.windowList.filter(window => window.workspace?.id === id).sort((a, b) => opened(a) - opened(b));
        return windows.filter((window, index) => windows.findIndex(other => other.class === window.class) === index).map(window => {
            const app = AppSearch.forWindow(window.class);
            return { entry: app.entry, name: app.name || window.class || window.title || "", icon: app.icon, symbol: app.symbol };
        }).filter((app, index, all) => !app.entry || all.findIndex(other => other.entry === app.entry) === index); // Two classes of one app's
    }

    function getWorkspaceIdAt(index) {
        return root.shownIds[index] ?? root.activeWorkspace;
    }
    function getNumberAt(index) { // On this monitor: 1 for the second one's 11
        return root.getWorkspaceIdAt(index) - root.group.offset;
    }
}
