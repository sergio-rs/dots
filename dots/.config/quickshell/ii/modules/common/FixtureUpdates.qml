pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import qs.modules.common.functions
import qs.services

// Where an update can stand, on invented packages: the Updates card and pill in each of its states, for a picture or a look
// at them (DemoProbe's `updates`). Nothing is installed, asked or read.
Singleton {
    id: root
    readonly property var states: Object.keys(root.shows)
    readonly property int minute: 60000

    function packages(from, all) {
        return all.map(([name, oldVer, newVer]) => ({ name, oldVer, newVer, from }));
    }
    readonly property var repos: root.packages("pacman", [["linux", "6.11.8-1", "6.12.1-1"], ["mesa", "24.2.7-1", "24.3.0-1"], ["harbor-sync", "2.4.1-1", "2.5.0-1"],
        ["lumen-editor", "1:9.0.3-2", "1:9.1.0-1"], ["orbit-terminal", "0.38.1-1", "0.39.0-1"], ["paperlane", "3.12-4", "3.13-1"], ["quill-notes", "1.8.2-1", "1.8.3-1"], ["tidewater", "5.0.0-2", "5.0.1-1"]])
    readonly property var aur: root.packages("aur", [["glassbird-bin", "7.1.4-1", "7.2.0-1"], ["nightjar", "0.9.12-1", "0.10.0-1"]])
    readonly property var all: root.repos.concat(root.aur)

    function wait(at) {
        SystemUpdates.pacman.succeed(root.repos, at);
        SystemUpdates.aur.succeed(root.aur, at);
    }
    function apply(step, one = "") {
        SystemUpdates.run = { at: root.now, one, packages: root.all, checked: {} };
        SystemUpdates.alive = true;
        SystemUpdates.step = Object.assign({}, UpdateLog.start, step);
    }
    function end(kind, done, why, one = "") {
        const inNow = update => done.includes(update.name);
        SystemUpdates.outcome = { kind, one, at: root.now - 4 * root.minute, packages: root.all.filter(inNow), left: root.all.filter(update => !inNow(update) && (!one || update.name === one)),
            why: Object.assign({ kind: "", name: "", other: "" }, why), seen: false };
        SystemUpdates.pacman.succeed(root.repos.filter(update => !inNow(update)), root.now - 3 * root.minute);
        SystemUpdates.aur.succeed(root.aur.filter(update => !inNow(update)), root.now - 3 * root.minute);
    }
    readonly property var names: root.all.map(update => update.name)
    property real now: 0
    property bool asking: false // The password's question, which no polkit asks here

    readonly property var shows: ({
        waiting: () => {},
        checking: () => {
            SystemUpdates.pacman.begin();
            SystemUpdates.aur.begin();
        },
        first: () => { // The first check of all
            SystemUpdates.pacman.clear();
            SystemUpdates.aur.clear();
            SystemUpdates.pacman.begin();
            SystemUpdates.aur.begin();
        },
        asking: () => root.apply({}),
        askingAgain: () => root.apply({ kind: "preparing", name: "nightjar", changed: root.repos.map(update => update.name) }),
        applying: () => root.apply({ kind: "installing", name: "lumen-editor", done: 4, total: 8, changed: ["linux", "mesa", "harbor-sync"] }),
        overdue: () => { // Past its time, with pacman at work
            root.shows.applying();
            SystemUpdates.overdue = true;
        },
        failed: () => root.end("failed", root.names.filter(name => name !== "nightjar"), { kind: "build", name: "nightjar" }),
        cancelled: () => root.end("cancelled", []),
        stopped: () => root.end("stopped", root.repos.map(update => update.name)),
        unknown: () => root.end("unknown", root.names.slice(0, 5)),
        done: () => root.end("done", root.names),
        // One package of the AUR alone
        oneAsking: () => root.apply({ kind: "preparing", name: "nightjar" }, "nightjar"),
        oneApplying: () => root.apply({ kind: "preparing", name: "nightjar" }, "nightjar"),
        oneDone: () => root.end("done", ["nightjar"], {}, "nightjar"),
        oneFailed: () => root.end("failed", [], { kind: "build", name: "nightjar" }, "nightjar"),
        oneNeeds: () => root.end("needs", [], { kind: "others", name: "nightjar", other: "lumen-editor" }, "nightjar"),
        restart: () => {
            root.end("done", root.names);
            SystemUpdates.restart = { kind: "kernel", running: "6.11.8-arch1-1", installed: "" };
        },
        settings: () => {
            root.end("done", root.names);
            SystemUpdates.outcome = null;
            SystemUpdates.settingsFiles = ["/etc/pacman.conf.pacnew", "/etc/pacman.d/mirrorlist.pacnew", "/etc/xdg/lumen/lumen.conf.pacnew"];
        },
        unchecked: () => { // The repos' check failed with nothing held, and the AUR's after one that answered
            SystemUpdates.pacman.clear();
            SystemUpdates.pacman.fail("unreachable", "Cannot fetch updates");
            SystemUpdates.aur.succeed(root.aur, root.now - 200 * root.minute);
            SystemUpdates.aur.fail("unreachable", "timed out");
        }
    })

    function show(state) {
        if (!root.shows[state])
            return false;
        root.now = DateTime.clock.date.getTime();
        SystemUpdates.pacmanAvailable = true;
        SystemUpdates.aurAvailable = true;
        SystemUpdates.run = null;
        SystemUpdates.alive = false;
        SystemUpdates.overdue = false;
        SystemUpdates.outcome = null;
        SystemUpdates.restart = null;
        SystemUpdates.settingsFiles = [];
        root.asking = /asking/i.test(state);
        root.wait(root.now - 12 * root.minute);
        root.shows[state]();
        return true;
    }
}
