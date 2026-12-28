pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Wayland

// The clipboard's history (cliphist's) and what is pinned in it, read and changed by scripts/clipboard/clipboard.py. An
// entry is a line, its ID, a tab and a preview; a pin's ID is its content's SHA-256.
Singleton {
    id: root
    property bool sloppySearch: Config.options?.search.sloppy ?? false
    property real scoreThreshold: 0.2
    // All at once, so what shows never has an entry twice, or not at all, between two of them
    property var found: ({"entries": [], "pins": [], "held": {}})
    readonly property list<string> entries: root.found.entries // The history, newest first
    readonly property list<string> pins: root.found.pins // In the order pinned
    // The pins, then the rest of the history
    readonly property list<string> shown: [...root.pins, ...root.entries.filter(entry => !(root.idOf(entry) in root.found.held))]
    readonly property var preparedEntries: shown.map(a => ({
        name: Fuzzy.prepare(`${a.replace(/^\s*\S+\s+/, "")}`),
        entry: a
    }))
    // The window the launcher was opened over, which a paste goes to ("" for none)
    property string target: ""
    // Read from the start, as the list is empty until then. Hyprland.activeToplevel is null until the focus first changes
    readonly property string focused: ToplevelManager.activeToplevel?.HyprlandToplevel?.address ?? ""
    readonly property string terminals: DesktopEntries.applications.values.filter(app => app.categories.includes("TerminalEmulator"))
        .map(app => [app.id, app.startupClass, FileUtils.fileNameForPath(app.command[0] ?? "")]).join(",")

    // The pins first, each part by how well it matches
    function fuzzyQuery(search: string): var {
        const matches = root.matching(search);
        return [...matches.filter(root.isPinned), ...matches.filter(entry => !root.isPinned(entry))];
    }

    function matching(search: string): var {
        if (search.trim() === "") {
            return shown;
        }
        if (root.sloppySearch) {
            const results = shown.slice(0, 100).map(str => ({
                entry: str,
                score: Levendist.computeTextMatchScore(str.toLowerCase(), search.toLowerCase())
            })).filter(item => item.score > root.scoreThreshold)
                .sort((a, b) => b.score - a.score)
            return results
                .map(item => item.entry)
        }

        return Fuzzy.go(search, preparedEntries, {
            all: true,
            key: "name"
        }).map(r => {
            return r.obj.entry
        });
    }

    function idOf(entry: string): string {
        return entry.split("\t", 1)[0];
    }

    function entryIsImage(entry) {
        return !!(/^\w+\t\[\[.*binary data.*\d+x\d+.*\]\]$/.test(entry))
    }

    function isPinned(entry: string): bool {
        return root.pins.includes(entry);
    }

    // The same before and after it is pinned, while the history has it, so the launcher's selection stays on it
    function keyOf(entry: string): string {
        const id = root.idOf(entry);
        return Object.keys(root.found.held).find(number => root.found.held[number] === id) ?? id;
    }

    function pinFile(entry: string): string {
        return `${Directories.clipboardPins}/${root.idOf(entry)}`;
    }

    function refresh() {
        if (Fixture.active)
            return;
        readProc.again = readProc.running; // One under way may have read before the change that asks for this
        readProc.running = true;
    }

    function call(...words) {
        if (!Fixture.active)
            callComp.createObject(root, {"words": words});
    }

    function copy(entry) {
        root.call("copy", root.idOf(entry));
    }

    // Copies them and pastes them, in that order, into the window the launcher was opened over. The launcher has to close
    function paste(entries) {
        root.call("paste", root.target, root.terminals, ...entries.map(root.idOf));
    }

    function superpaste(count, isImage = false) {
        root.paste(root.entries.filter(entry => !isImage || root.entryIsImage(entry)).slice(0, count).reverse());
    }

    function togglePin(entry) {
        root.call(root.isPinned(entry) ? "unpin" : "pin", root.idOf(entry));
    }

    // From the history, and from the pins if it is one
    function deleteEntry(entry) {
        root.call("delete", root.idOf(entry));
    }

    // The history alone: the pins stay
    function wipe() {
        wipeProc.running = !Fixture.active;
    }

    Connections {
        target: GlobalStates
        function onOverviewOpenChanged() {
            if (GlobalStates.overviewOpen)
                root.target = root.focused ? `0x${root.focused}` : "";
        }
    }

    component Script: Process {
        property list<string> words
        command: ["python3", `${Directories.scriptPath}/clipboard/clipboard.py`, Directories.clipboardPins, ...words]
    }

    Component {
        id: callComp
        Script {
            id: callProc
            running: true
            onExited: exitCode => {
                const tell = (...text) => Quickshell.execDetached(["notify-send", "-a", "Shell", ...text]);
                const copies = ["copy", "paste"].includes(callProc.words[0]);
                if (copies && exitCode === 3)
                    tell(Translation.tr("Copied, but not pasted"), Translation.tr("You can paste it yourself."));
                else if (copies && exitCode !== 0)
                    tell(Translation.tr("Couldn't copy it"));
                root.refresh();
                callProc.destroy();
            }
        }
    }

    Process {
        id: wipeProc
        command: ["cliphist", "wipe"]
        onExited: (exitCode, exitStatus) => {
            root.refresh();
        }
    }

    Connections {
        target: Quickshell
        function onClipboardTextChanged() {
            delayedUpdateTimer.restart()
        }
    }

    Timer {
        id: delayedUpdateTimer
        interval: Config.options.hacks.arbitraryRaceConditionDelay
        repeat: false
        onTriggered: {
            root.refresh()
        }
    }

    Script {
        id: readProc
        property bool again: false
        words: ["list"]
        stdout: StdioCollector {
            id: readOut
        }
        onExited: (exitCode, exitStatus) => {
            if (exitCode === 0)
                root.found = JSON.parse(readOut.text);
            else
                console.error("[Cliphist] Failed to refresh with code", exitCode, "and status", exitStatus)
            if (readProc.again)
                root.refresh();
        }
    }

    IpcHandler {
        target: "cliphistService"

        function update(): void {
            root.refresh()
        }
    }
}
