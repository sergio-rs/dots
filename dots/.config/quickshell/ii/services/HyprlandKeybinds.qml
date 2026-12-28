pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

// The keys Hyprland binds, as the cheatsheet lists them. A bind says "Group: What it does" in its description (the
// keybinds.lua files), and the binds that say the same are one row with a key each: the ten numbers, the four arrows.
// One with no description is left out: another key for something listed, or a fallback for when the shell is dead.
Singleton {
    id: root
    property var groups: [] // [{ name, rows: [{ modmask, keys, text }] }]
    property bool read: false // Hyprland has said its binds
    property var binds: []
    property var keyNames: ({}) // By keycode, for the keys bound by their place
    // Groups in the order a newcomer needs them; one named nowhere here goes last
    readonly property var order: ["Start here", "Shell", "Session", "Windows", "Workspaces", "Capture", "Media", "Look"]

    function isNumber(bind) {
        return bind.keycode >= 10 && bind.keycode <= 19;
    }
    function show() {
        root.groups = root.grouped(root.binds);
        root.read = true;
    }
    function grouped(binds) {
        const groups = [];
        for (const bind of binds) {
            if (!bind.description)
                continue;
            const said = bind.description.match(/^(.+?): *(.+)$/);
            const name = said ? said[1] : "Other"; // One of the user's own, say
            const text = said ? said[2] : bind.description;
            let group = groups.find(g => g.name === name);
            if (!group)
                groups.push(group = { name: name, rows: [] });
            let row = group.rows.find(r => r.text === text && r.modmask === bind.modmask);
            if (!row)
                group.rows.push(row = { modmask: bind.modmask, keys: [], text: text });
            // The number keys are bound by their place, codes 10 to 19 for 1 to 0
            row.keys.push(root.isNumber(bind) ? String((bind.keycode - 9) % 10) : bind.key || (root.keyNames[bind.keycode] ?? `Key ${bind.keycode}`));
        }
        const place = group => (root.order.indexOf(group.name) + root.order.length + 1) % (root.order.length + 1);
        return groups.sort((a, b) => place(a) - place(b));
    }

    Connections {
        target: Hyprland

        function onRawEvent(event) {
            if (event.name == "configreloaded") {
                getKeybinds.running = true
            }
        }
    }

    Process {
        id: getKeybinds
        running: true
        command: ["hyprctl", "binds", "-j"]
        
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    root.binds = JSON.parse(text)
                } catch (e) {
                    console.error("[HyprlandKeybinds] Error parsing keybinds:", e)
                    return
                }
                const codes = root.binds.filter(bind => bind.description && !bind.key && bind.keycode && !root.isNumber(bind)).map(bind => String(bind.keycode))
                if (codes.length === 0) {
                    root.show()
                    return
                }
                getKeyNames.running = false
                getKeyNames.command = ["python3", Quickshell.shellPath("scripts/key_names.py"), ...codes]
                getKeyNames.running = true
            }
        }
    }

    Process {
        id: getKeyNames
        stdout: StdioCollector {
            onStreamFinished: {
                root.keyNames = JSON.parse(text || "{}")
                root.show()
            }
        }
    }
}
