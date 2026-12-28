pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io

// How large everything is on the laptop's own screen: its scale, for the settings app. Hyprland's own files do the work
// (hypr/custom/displaySize.lua), this asks them and says what they answer: they know the rule the screen has and the
// sizes that fit it, keep the choice, and take a size on trial back by themselves if nobody keeps it or it goes wrong.
//
// A size is a whole number of 120ths, as Hyprland counts them.
Singleton {
    id: root

    // The built-in one, or null: { name, width, height, size, own, chosen, kept, offered, cramped, fixed }. `own` is the
    // size its rule gives (null: not known), `chosen` the one over it (null: none) and `kept` the one saved, which waits
    // while it doesn't fit; `offered`, the sizes that fit it; `cramped`, that some are left out as it would lie over
    // another screen; `fixed`, that only the config can change it
    property var screen: null
    property var trial: null // The size waiting for a yes: { left, sure }, in seconds; `sure` once the screen has it
    property bool loaded: false
    // What went wrong last: "absent" (no Hyprland answers), "old" (its files don't have this yet), "refused",
    // "overlap", "unsaved", or ""
    property string problem: ""

    function percent(size) {
        return Math.round(size / 1.2);
    }

    function choose(size) { // null: as configured
        root.problem = "";
        root.ask(size === null ? "set()" : `try(${size})`);
    }
    function keep() {
        root.ask("keep()");
    }
    function undo() {
        root.ask("undo()");
    }
    function refresh() {
        root.ask("list()");
    }

    // One question at a time, in the order they were made. Every answer says all that list()'s does, so it isn't asked
    // with another waiting, and none waits behind it
    property var questions: []
    function ask(call) {
        if (call === "list()" && root.questions.length > 0)
            return;
        root.questions = [...root.questions.filter(other => other !== "list()"), call];
        root.next();
    }
    function next() {
        if (asking.running) // An answer can have asked something by the time its process says it's over
            return;
        const call = root.questions.shift();
        if (call === undefined)
            return;
        asking.command = ["timeout", "5", "hyprctl", "repl", `displaySize.${call}`];
        asking.running = true;
    }
    function read(text) {
        let said;
        try {
            said = JSON.parse(text);
        } catch (e) {
            said = { screen: null, trial: null, problem: /lua|displaySize/.test(text) ? "old" : "absent" };
        }
        if (said.screen?.chosen !== root.screen?.chosen)
            settle.restart(); // Hyprland changes the size a moment after it answers
        root.screen = said.screen;
        root.trial = said.trial;
        root.loaded = true;
        if (said.problem || ["absent", "old"].includes(root.problem))
            root.problem = said.problem ?? "";
    }

    Component.onCompleted: root.refresh()

    Timer { // Hyprland counts, and takes it back by itself
        interval: 500
        repeat: true
        running: root.trial !== null
        onTriggered: root.refresh()
    }
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            if (event.name === "configreloaded" || event.name.startsWith("monitor"))
                settle.restart();
        }
    }
    Timer { // A screen that comes makes several events, and its size is given after them
        id: settle
        interval: 700
        onTriggered: root.refresh()
    }

    Process {
        id: asking
        stdout: StdioCollector {
            onStreamFinished: root.read(text)
        }
        onExited: root.next()
    }
}
