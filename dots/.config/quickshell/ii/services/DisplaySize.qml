pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io

// How large everything is on each screen: its scale, for the settings app. Hyprland's own files do the work
// (hypr/custom/displaySizes.lua), this asks them: they know the rule each screen has, keep the choice, and take a
// size on trial back by themselves if nobody keeps it.
//
// A size is a whole number here, in 120ths: Hyprland takes no other scale, and only one that leaves the screen a whole
// number of points each way (CMonitor::applyMonitorRule).
Singleton {
    id: root

    readonly property int whole: 120
    readonly property int leastSide: 600 // Points: less than this, and the Settings window doesn't fit
    // The screens on: { name, model, width, height, x, y, scale, transform, chosen, own, placed }. `chosen` is what
    // Settings keeps for it and `own` what its own rule says: a number, "auto", or null for nothing chosen. `placed`,
    // that the rule gives it a place by numbers
    property var screens: []
    property var trial: null // The size waiting for a yes: { name, left }, in seconds
    property bool loaded: false
    // What went wrong last: "absent" (no Hyprland answers), "old" (its files don't have this yet), "refused",
    // "overlap", "unsaved", or ""
    property string problem: ""

    function sizeOf(screen) {
        return Math.round(screen.scale * root.whole);
    }
    // What it is set to, "auto" or a size
    function current(screen) {
        return (screen.chosen ?? screen.own) === "auto" ? "auto" : root.sizeOf(screen);
    }
    function percent(size) {
        return Math.round(size / root.whole * 100);
    }

    // A few sizes for a screen of these pixels: the nearest to each step that Hyprland takes as it is, clearly larger
    // than the one before and with room for a window
    function sizesFor(width, height) {
        const points = (side, size) => side / (size / root.whole);
        const found = [];
        for (const step of [1, 1.25, 1.5, 1.75, 2, 2.5, 3]) {
            const near = Array.from({ length: 25 }, (_, i) => step * root.whole + (i % 2 ? 1 : -1) * Math.ceil(i / 2))
                .find(size => size >= root.whole && Number.isInteger(points(width, size)) && Number.isInteger(points(height, size)));
            if (near && points(Math.min(width, height), near) >= root.leastSide && near >= (found[found.length - 1] ?? 0) * 1.1)
                found.push(near);
        }
        return found;
    }
    // Those to offer for this screen, with the one it has
    function sizes(screen) {
        const now = root.sizeOf(screen);
        const free = root.sizesFor(screen.width, screen.height).filter(size => !root.covers(screen, size));
        return [...new Set([...free, now])].sort((a, b) => a - b);
    }
    // Some are left out, as the screen would lie over another
    function cramped(screen) {
        return root.sizesFor(screen.width, screen.height).some(size => size !== root.sizeOf(screen) && root.covers(screen, size));
    }

    // Where the screen is among the others, in points, at this size
    function box(screen, size) {
        const [width, height] = screen.transform % 2 ? [screen.height, screen.width] : [screen.width, screen.height];
        return { left: screen.x, top: screen.y, right: screen.x + width * root.whole / size, bottom: screen.y + height * root.whole / size };
    }
    function meet(a, b, slack) {
        return a.left < b.right + slack && b.left < a.right + slack && a.top < b.bottom + slack && b.top < a.bottom + slack;
    }
    // Whether it would lie over another screen. One with no place of its own is moved out of the way by Hyprland
    function covers(screen, size) {
        return screen.placed && root.screens.some(other => other.placed && other.name !== screen.name
            && root.meet(root.box(screen, size), root.box(other, root.sizeOf(other)), 0));
    }
    // Whether no other screen touches it: the pointer can't leave it
    function apart(screen) {
        return root.screens.length > 1 && !root.screens.some(other => other.name !== screen.name
            && root.meet(root.box(screen, root.sizeOf(screen)), root.box(other, root.sizeOf(other)), 1));
    }

    property var asked: null // What was picked: { name, size }
    property bool unseen: false // Hyprland said yes to it, and hasn't been seen to have done it
    function choose(name, size) {
        root.problem = "";
        root.asked = { name: name, size: size };
        root.ask(`try(${JSON.stringify(name)}, ${size === "auto" ? '"auto"' : (size / root.whole).toFixed(7)})`);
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
        asking.call = call;
        asking.late = root.unseen && !check.running;
        asking.command = ["timeout", "5", "hyprctl", "repl", `displaySizes.${call}`];
        asking.running = true;
    }
    function read(text) {
        let said;
        try {
            said = JSON.parse(text);
        } catch (e) {
            root.problem = /lua|displaySizes/.test(text) ? "old" : "absent";
            root.screens = [];
            root.trial = null;
            root.unseen = false;
            root.loaded = true;
            return;
        }
        root.screens = said.screens;
        if (asking.call.startsWith("try("))
            root.unseen = true;
        if (asking.call.startsWith("try(") || root.trial && !said.trial)
            check.restart(); // Its size as it is after
        root.trial = said.trial;
        root.loaded = true;
        if (said.problem === "unsaved") {
            root.problem = "unsaved";
            root.undo();
        } else if (["absent", "old"].includes(root.problem)) {
            root.problem = "";
        }
        if (asking.late)
            root.verify();
    }
    // Hyprland changes the size a moment after it answers, and another program can hold the screen to a scale of its own
    function verify() {
        const { name, size } = root.asked;
        root.unseen = false;
        const screen = root.screens.find(screen => screen.name === name);
        if (!screen || root.trial?.name !== name)
            return;
        if (size !== "auto" && root.sizeOf(screen) !== size)
            root.problem = "refused";
        else if (root.covers(screen, root.sizeOf(screen)))
            root.problem = "overlap";
        else
            return;
        root.undo();
    }

    Component.onCompleted: root.refresh()

    Timer { // Hyprland has changed the size by then
        id: check
        interval: 700
        onTriggered: root.refresh()
    }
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
        interval: 300
        onTriggered: root.refresh()
    }

    Process {
        id: asking
        property string call
        property bool late // Asked once Hyprland has had the time to do what was picked
        stdout: StdioCollector {
            onStreamFinished: root.read(text)
        }
        onExited: root.next()
    }
}
