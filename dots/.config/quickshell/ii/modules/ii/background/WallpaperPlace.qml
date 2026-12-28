import QtQuick
import Quickshell
import Quickshell.Hyprland
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions

// A screen's wallpaper: its file, and how far along it the workspace and the sidebars are, for the desktop
// (Background) and the lock (LockView) to have it in one place.
QtObject {
    id: root
    required property ShellScreen screen
    readonly property HyprlandMonitor monitor: Hyprland.monitorFor(root.screen)

    readonly property bool video: [".mp4", ".webm", ".mkv", ".avi", ".mov"].some(end => Config.options.background.wallpaperPath.endsWith(end))
    readonly property string path: root.video ? Config.options.background.thumbnailPath : Config.options.background.wallpaperPath

    readonly property list<int> windowWorkspaces: HyprlandData.windowList.filter(win => win.monitor === root.monitor?.id && win.workspace.id >= 0).map(win => win.workspace.id)
    readonly property int chunk: Config.options.bar.workspaces.shown
    readonly property int offset: HyprlandData.workspaceOffset(root.monitor?.name)
    readonly property int total: Math.ceil(((root.windowWorkspaces.length > 0 ? Math.max(...root.windowWorkspaces) : 10) - root.offset) / root.chunk) * root.chunk
    readonly property real workspaceFraction: { // 0 - start of the picture, 1 - end of the picture
        if (!Config.options.background.parallax.enableWorkspace || root.total <= 1)
            return 0.5;
        const index = HiddenWorkspace.own(root.monitor?.activeWorkspace?.id ?? 1) - root.offset - 1;
        return Math.max(0, Math.min(1, index / (root.total - 1)));
    }
    readonly property real sidebarFraction: Config.options.background.parallax.enableSidebar
        ? Config.options.background.parallax.workspaceZoom / root.chunk / 2 * (GlobalStates.sidebarRightOpen - GlobalStates.sidebarLeftOpen) : 0
}
