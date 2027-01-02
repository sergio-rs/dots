pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io

// Which shortcuts have something to open: a module's only while it's on, the left sidebar's while it has a tab, and
// screen translation's while the keyring has its Google key. Hyprland binds the ones in this file (hypr/hyprland/keybinds.lua),
// so it reloads when they change, and the cheatsheet, which lists what Hyprland binds, follows.
Singleton {
    id: root

    readonly property string path: FileUtils.trimFileProtocol(`${Directories.state}/user/shell-keys`)
    property bool read: false
    property string written: ""
    // A locked keyring says nothing: what it held last time stands
    readonly property bool translates: KeyringStorage.loaded ? !!KeyringStorage.keyringData?.googleCloud?.serviceAccountKey?.project_id
        : root.written.split("\n").includes("translate")
    readonly property var on: ({
        "sidebar": LeftSidebar.tabs.length > 0,
        "read": LeftSidebar.tabOn.read,
        "music": LeftSidebar.tabOn.music,
        "home": LeftSidebar.tabOn.home,
        "server": LeftSidebar.tabOn.server,
        "passwords": ForkConfig.options.bar.bitwarden.enable,
        "translate": root.translates
    })
    readonly property string names: Object.keys(root.on).filter(name => root.on[name]).map(name => `${name}\n`).join("")
    readonly property bool ready: root.read && ForkConfig.ready

    onNamesChanged: settle.restart()
    onReadyChanged: settle.restart()

    function load() {} // Makes this. The lock screen reads the keyring as the session starts, once it's unlocked

    IpcHandler {
        target: "shellKeys"

        // The Settings window, a process of its own, saved a key (KeyringStorage)
        function keyringChanged(): void {
            KeyringStorage.fetchKeyringData();
        }
    }

    Timer { // Settings that change together make one reload
        id: settle
        interval: 200
        onTriggered: {
            if (!root.ready || (file.exists && root.names === root.written))
                return;
            file.setText(root.names);
            file.exists = true;
            root.written = root.names;
            Quickshell.execDetached(["hyprctl", "reload"]);
        }
    }

    FileView {
        id: file
        property bool exists: false
        path: root.path
        blockWrites: true // On disk before Hyprland reads it
        onLoaded: {
            file.exists = true;
            root.written = file.text();
            root.read = true;
        }
        onLoadFailed: root.read = true
    }
}
