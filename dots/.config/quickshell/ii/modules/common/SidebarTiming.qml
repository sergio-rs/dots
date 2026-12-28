pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell

// An opt-in log of how long the sidebars take to open, for a look at the running shell: on only when the shell starts
// with QS_SIDEBAR_TIMING=1, and then each line is an INFO "sidebar-timing: …" in `qs log`. It logs each left sidebar
// page's build in the background (start, end, and whether a tab opened first), and each open: from what asked for it
// (a pill, a key, IPC) to the first frame the window draws, and the frames of its slide (SidebarOpenTimer).
Singleton {
    id: root

    readonly property bool enabled: Quickshell.env("QS_SIDEBAR_TIMING") === "1"
    readonly property real startedAt: Date.now() // Each line's time is from here, about when the shell started
    // When an open was last asked for (LeftSidebar.open), as the tab's page may change before the sidebar opens
    property real askedAt: 0
    property var opens: ({}) // How many times each sidebar has opened
    property var builds: ({}) // When each page's build started

    function log(text) {
        if (root.enabled)
            console.info(`sidebar-timing: +${Date.now() - root.startedAt} ms: ${text}`);
    }
    function ask() {
        if (root.enabled)
            root.askedAt = Date.now();
    }
    // A left sidebar page's Loader: its build starting in the background (once it's active) and its item made. A build
    // made at once is over before its start could be logged, so it has one line.
    function building(name, loader) {
        if (!root.enabled || !loader.active || loader.status !== Loader.Loading || root.builds[name])
            return;
        const builds = Object.assign({}, root.builds);
        builds[name] = Date.now();
        root.builds = builds;
        root.log(`${name} page: build started in the background`);
    }
    function built(name, loader) {
        if (!root.enabled)
            return;
        const started = root.builds[name];
        const when = (root.opens.left ?? 0) > 0 ? "after the left sidebar first opened" : "before the left sidebar first opened";
        if (!started)
            root.log(`${name} page: built at once, ${when}`);
        else
            root.log(`${name} page: built ${Date.now() - started} ms after its build started, `
                + (loader.asynchronous ? "in the background" : "finished at once as its tab opened first") + `, ${when}`);
    }
    function opened(name) {
        const opens = Object.assign({}, root.opens);
        opens[name] = (opens[name] ?? 0) + 1;
        root.opens = opens;
        return opens[name];
    }
}
