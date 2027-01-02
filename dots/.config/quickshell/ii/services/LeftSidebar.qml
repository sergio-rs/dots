pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

// The left sidebar's tabs (HomeSidebarContent): Read, Watch, Music, Photos, Documents, Home, Server and GitHub, and which one
// shows. A bar pill, Super+Y (Read), Super+M (Music), Super+H (Home), Super+J (Server) and
// `qs ipc call sidebarTab open <tab>` open the sidebar on a tab; asked for the tab it already shows, open, toggle closes it
// instead. A tab shows while its module (bin/dots) is on, Watch while the bar's Watching pill does (Jellyfin, or the
// downloads), Photos while it has Immich's address too, Server while it has Uptime Kuma's or Beszel's and Settings doesn't
// turn it off; asked for one that's off, they open the first that shows, and with none on, the sidebar stays shut.
Singleton {
    id: root

    readonly property list<string> allTabs: ["read", "watch", "music", "photos", "documents", "home", "server", "github"]
    readonly property var tabOn: ({
        "read": ForkConfig.options.library.read,
        "watch": ForkConfig.options.bar.jellyfin.enable || ForkConfig.options.bar.downloads.sonarrUrl.length > 0
            || ForkConfig.options.bar.downloads.radarrUrl.length > 0 || ForkConfig.options.bar.downloads.decypharrUrl.length > 0,
        "music": ForkConfig.options.library.music,
        "photos": ForkConfig.options.library.photos && ForkConfig.options.library.immichUrl.length > 0,
        "documents": ForkConfig.options.library.documents,
        "home": ForkConfig.options.bar.homeAssistant.enable && ForkConfig.options.bar.homeAssistant.url.length > 0,
        "server": ForkConfig.options.bar.homeserver.enable && ForkConfig.options.bar.homeserver.sidebarTab
            && (ForkConfig.options.bar.homeserver.statusUrl.length > 0 || ForkConfig.options.bar.homeserver.beszelUrl.length > 0),
        "github": ForkConfig.options.bar.github.enable
    })
    readonly property list<string> tabs: root.allTabs.filter(tab => root.tabOn[tab])
    // The tab last asked for, which shows again once its module is back on.
    property string chosen: "read"
    readonly property string tab: root.shownFor(root.chosen)
    // A tab's item menu while it's open: a click outside the sidebar closes it rather than the sidebar.
    property Item openMenu: null
    // Whether it's at its wide width (Appearance.sizes.sidebarWidthExtended), which Ctrl+O toggles: wide each time it
    // opens, however it opens.
    property bool wide: true

    Connections {
        target: GlobalStates
        function onSidebarLeftOpenChanged() {
            if (GlobalStates.sidebarLeftOpen)
                root.wide = true;
            root.shutIfEmpty();
        }
    }
    onTabsChanged: root.shutIfEmpty()

    // Super+B, the bar's left half and the screen's corners open it directly: with no tab on, there is nothing to show.
    function shutIfEmpty() {
        if (GlobalStates.sidebarLeftOpen && root.tabs.length === 0)
            GlobalStates.sidebarLeftOpen = false;
    }

    function shownFor(tab) {
        return root.tabs.includes(tab) ? tab : (root.tabs[0] ?? "");
    }

    function open(tab) {
        if (!root.allTabs.includes(tab) || root.tabs.length === 0)
            return;
        SidebarTiming.ask();
        root.chosen = tab;
        GlobalStates.sidebarLeftOpen = true;
    }

    function toggle(tab) {
        if (!root.allTabs.includes(tab))
            return;
        if (GlobalStates.sidebarLeftOpen && root.tab === root.shownFor(tab))
            GlobalStates.sidebarLeftOpen = false;
        else
            root.open(tab);
    }

    IpcHandler {
        target: "sidebarTab"

        function open(tab: string): void {
            root.open(tab);
        }

        function toggle(tab: string): void {
            root.toggle(tab);
        }
    }

    GlobalShortcut {
        name: "sidebarReadToggle"
        description: "Opens the left sidebar on Read, or closes it"
        onPressed: root.toggle("read")
    }

    GlobalShortcut {
        name: "sidebarMusicToggle"
        description: "Opens the left sidebar on Music, or closes it"
        onPressed: root.toggle("music")
    }

    GlobalShortcut {
        name: "sidebarHomeToggle"
        description: "Opens the left sidebar on Home, or closes it"
        onPressed: root.toggle("home")
    }

    GlobalShortcut {
        name: "sidebarServerToggle"
        description: "Opens the left sidebar on Server, or closes it"
        onPressed: root.toggle("server")
    }
}
