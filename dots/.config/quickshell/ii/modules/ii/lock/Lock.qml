pragma ComponentBehavior: Bound
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.panels.lock
import QtQuick
import Quickshell
import Quickshell.Io

LockScreen {
    id: root

    // Whether the lock is to show: from when it covers every screen until their workspaces are back. A screen or a
    // Hyprland that is slow holds it up no longer than this.
    property bool up: false
    Timer {
        interval: 300
        running: root.up !== GlobalStates.screenLocked
        onTriggered: root.up = GlobalStates.screenLocked
    }
    onSecureChanged: {
        if (GlobalStates.screenLocked && root.secure)
            root.up = true;
    }

    // How much of it shows, one number for every screen. Locked again as it goes, it turns back from where it is.
    property real shown: root.up ? 1 : 0
    property real zoomed: root.shown > 0 ? 1 : 0 // Back once nothing shows: what leaves only fades
    Behavior on shown {
        id: fade
        NumberAnimation {
            readonly property MotionToken token: fade.targetValue > 0 ? Tokens.motion.standard.defaultEffects : Tokens.motion.exit
            duration: token.duration
            easing.type: token.type
            easing.bezierCurve: token.bezierCurve
        }
    }
    Behavior on zoomed {
        animation: Tokens.motion.enter.numberAnimation.createObject(this)
    }

    lockSurface: LockView {
        id: view
        shared: root.context
        shown: root.shown
        zoomed: root.zoomed
        backdrop: measured.item
        onStill: (result, said) => {
            if (GlobalStates.screenLocked && view.screen)
                root.stills = Object.assign({}, root.stills, { [view.screen.name]: { result, said } });
        }
        onSaidChanged: root.hear(view)
        onScreenChanged: root.hear(view)
        Component.onCompleted: root.hear(view)
    }

    property var stills: ({}) // By the screen's name
    property var said: ({}) // What each says under the clock now, by the screen's name: null while that changes
    function hear(view) {
        if (GlobalStates.screenLocked && view.screen)
            root.said[view.screen.name] = view.said;
    }

    LazyLoader {
        id: measured
        activeAsync: Config.ready
        source: "LockBackdrop.qml"
    }
    onShownChanged: {
        if (root.shown === 0)
            root.stills = {};
    }
    Variants {
        id: veils
        model: Quickshell.screens
        LazyLoader {
            required property ShellScreen modelData
            readonly property var still: root.stills[modelData.name]
            activeAsync: still !== undefined
            component: LockVeil {
                screen: modelData
                still: root.stills[modelData.name]?.result.url ?? ""
                said: root.stills[modelData.name]?.said ?? null
                shown: root.shown
            }
        }
    }

    // Each screen's workspace, hidden as the lock is asked for and back as soon as it opens. Not once it covers them: should
    // the shell die first, Hyprland shows what's under its own lock (session_lock_xray) until there's another. One move at
    // a time, and each from what is so by then, so any of these may come at any time, or twice.
    onHidingChanged: Qt.callLater(root.settle)
    Connections {
        target: GlobalStates
        function onScreenLockedChanged() {
            // Too soon for one of the screens, or with another song, event or count by now than its veil has: all of them cut
            if (!GlobalStates.screenLocked) {
                if (!veils.instances.every(veil => typeof veil.item?.drawn === "string" && veil.item.drawn === root.said[veil.modelData.name]))
                    root.stills = {};
                root.said = {};
            }
            Qt.callLater(root.settle);
        }
    }
    Connections {
        target: HyprlandData
        function onMonitorsChanged() { // One that wasn't known yet, or has come since
            Qt.callLater(root.settle);
        }
    }
    function settle() {
        if (move.running)
            return;
        if (GlobalStates.screenLocked)
            root.hide();
        else
            root.bringBack();
    }
    function hide() {
        const hiding = Object.assign({}, root.hiding);
        for (const { name } of Quickshell.screens) {
            const workspace = HyprlandData.monitors.find(m => m.name === name)?.activeWorkspace;
            if (!workspace)
                continue;
            const shown = workspace.id > 0 ? workspace.id : workspace.name;
            const place = HiddenWorkspace.own(shown);
            if (hiding[name] !== undefined && !(root.late && place === shown))
                continue;
            hiding[name] = typeof place === "string" ? place : place - HyprlandData.workspaceOffset(name);
            move.hid = false;
        }
        root.late = false;
        if (move.hid || Object.keys(hiding).length === 0)
            return;
        root.hiding = hiding;
        move.start(false);
    }
    function bringBack() {
        if (Object.keys(root.hiding ?? {}).length > 0)
            return move.start(true);
        root.hiding = null;
        root.up = false;
    }
    Process {
        id: move
        property bool back: false
        property bool hid: false // All that `hiding` names are
        property int failures: 0
        // Not by going to each: the keyboard would hop between the lock's surfaces, and Qt can lose it there for good
        function start(back) {
            move.back = back;
            move.hid = false;
            const table = Object.entries(root.hiding).map(([name, kept]) => {
                // By its number, not its id, which changes when a screen comes or goes meanwhile (hypr/custom/workspaces.lua)
                const own = typeof kept === "string" ? kept : kept + HyprlandData.workspaceOffset(name);
                const place = back ? own : HiddenWorkspace.hide(own);
                return `["${name}"]=${typeof place === "string" ? move.quoted("name:" + place) : place}`;
            }).join(", ");
            const unlessGone = root.late ? `local shown = m.active_workspace if (shown.id or 0) < ${HiddenWorkspace.last / 2} and shown.name:find("${HiddenWorkspace.prefix}", 1, true) ~= 1 then return end ` : "";
            exec(["timeout", "1", "hyprctl", "eval", `local failed for _, m in ipairs(hl.get_monitors()) do local place = ({${table}})[m.name] if place and not pcall(function() ${unlessGone}m:set_special_workspace(nil) m:set_workspace(place) end) then failed = m.name end end if failed then error(failed) end`]);
        }
        // As Lua reads it, control characters too
        function quoted(text) {
            return `"${text.replace(/[\\"\x00-\x1f]/g, c => "\\" + String(c.charCodeAt(0)).padStart(3, "0"))}"`;
        }
        onExited: exitCode => {
            if (exitCode !== 0) {
                move.failures++;
                root.late = root.late || back;
                if (back === GlobalStates.screenLocked) // No longer what's wanted
                    root.settle();
                return;
            }
            move.failures = 0;
            move.hid = !back;
            if (back)
                root.hiding = null;
            root.settle();
        }
    }
    Timer { // What failed, again: `hiding` still names them all
        interval: Math.min(1000 * 2 ** (move.failures - 1), 60 * 1000)
        running: move.failures > 0 && !move.running
        onTriggered: root.settle()
    }
}
