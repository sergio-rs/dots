pragma ComponentBehavior: Bound

import qs.services
import QtQuick
import Quickshell
import Quickshell.Io

// A requests service of the user's own as the shell holds it (ReadRequests, MusicRequests), through its script in
// scripts/homeserver: asked while something shows it, its last answer kept for the next start, and what is pressed sent to
// it. What it said is the service's to hold (`told`). With no address nothing is asked.
//
// A press goes through `presses`: undoing (the five seconds one that can't be taken back waits), sending, sent (taken, and
// not done), or failed and why. The service clears it once an answer read after it says how it stands.
Scope {
    id: root
    required property string script // Its name there, with no .py
    required property string reason // Why there is no answer when the script gives none, in English (Translation.said)
    required property string url
    required property string keptAs // Its last good answer's file, in Library.keptFolder
    readonly property bool on: root.url.length > 0
    readonly property int staleAfter: 60 * 1000 // As Library's
    readonly property int undoFor: 5 * 1000
    property bool soon: false // What it took is carried out in moments: followed closer
    required property var stands // (key, press) What one in its five seconds is about is still as it was pressed on
    readonly property string path: Quickshell.shellPath(`scripts/homeserver/${root.script}.py`)
    signal told(var answer)
    signal added(var line) // A line after the answer (covers)
    signal forgotten() // Another service, or none
    signal pretended(string key) // Sent, in the demo

    readonly property LoadState load: LoadState {}
    readonly property bool current: root.load.has && !root.load.stale // Nothing is pressed on what may have changed since
    property real fetchedAt: 0
    property int watchers: 0 // The pages and cards that show it: asked again on a timer only then

    // ---- What it says ----
    function refreshStale() {
        if (Date.now() - root.fetchedAt > root.staleAfter)
            root.refresh();
    }
    function refresh() {
        if (Fixture.active || !root.on || lister.running)
            return;
        lister.answered = false;
        lister.overtaken = false;
        lister.command = ["python3", root.path, "list", root.url];
        root.load.begin();
        lister.running = true;
    }
    // Asked by a run begun now: what one already out says may be from before a press
    function renew() {
        if (!lister.running)
            return root.refresh();
        lister.overtaken = true;
        if (lister.answered) // Still fetching covers, which the cache keeps
            lister.running = false;
    }
    onUrlChanged: {
        if (lister.running) {
            lister.overtaken = true;
            lister.running = false;
        }
        root.fetchedAt = 0;
        root.presses = {};
        root.forgotten();
        root.load.clear();
        if (root.watchers > 0)
            Qt.callLater(root.refresh);
    }
    onWatchersChanged: if (root.watchers > 0) root.refreshStale()
    Timer { // A look that has nothing new costs a 304
        interval: root.soon && root.load.errorKind.length === 0 ? root.staleAfter / 6 : root.staleAfter
        running: root.watchers > 0 && root.on && !Fixture.active
        repeat: true
        onTriggered: root.refresh()
    }
    Process {
        id: lister
        property bool answered: false // Its answer came; lines of covers may follow
        property bool overtaken: false // A press reached the service while it asked
        onExited: {
            if (!lister.answered && !lister.overtaken && root.on && !Fixture.active) {
                root.fetchedAt = Date.now();
                root.load.fail("unreachable", root.reason);
            }
            if (lister.overtaken)
                Qt.callLater(root.refresh);
        }
        stdout: SplitParser {
            onRead: line => {
                if (Fixture.active || !root.on || lister.overtaken)
                    return;
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (answer.state === undefined)
                    return root.added(answer);
                lister.answered = true;
                root.fetchedAt = Date.now();
                if (answer.state !== "ok")
                    return root.load.fail(answer.state, answer.error);
                root.told(answer);
                root.load.succeed(true);
            }
        }
    }
    // The last good answer, shown as the shell starts until a fresh one comes (as Library's keptRead)
    FileView {
        id: kept
        path: `${Library.keptFolder}/${root.keptAs}.json`
        onLoaded: {
            if (Fixture.active || root.load.has)
                return;
            let answer;
            try {
                answer = JSON.parse(kept.text());
            } catch (e) { // Cut short, as a full disk leaves it
                return;
            }
            if (!root.on || answer.base !== root.url)
                return;
            root.told(answer);
            root.load.restore(true, answer.at ?? Date.now());
        }
    }

    // ---- What is pressed ----
    property var presses: ({}) // By a key of the service's: { state, kind (why it failed), at, args (the script's, after the address), and the service's own }
    function setPress(key, press) {
        const next = Object.assign({}, root.presses);
        if (press === null)
            delete next[key];
        else
            next[key] = press;
        root.presses = next;
    }
    function press(key, press, held) { // held: it can't be taken back once it's sent, so it waits
        root.setPress(key, Object.assign({kind: "", at: Date.now()}, press, {state: held ? "undoing" : "sending"}));
        if (!held)
            root.send(key);
    }
    // What a double click's second press lands on, now that the first changed the row: nothing
    function justPressed(key) {
        return Date.now() - (root.presses[key]?.at ?? 0) < Qt.styleHints.mouseDoubleClickInterval;
    }
    function undo(key) {
        if (root.presses[key]?.state === "undoing" && !root.justPressed(key))
            root.setPress(key, null);
    }
    // The time to undo it is over. It goes on with the sidebar closed; a shell that stops or reloads meanwhile sends nothing,
    // and its row asks again.
    Instantiator {
        model: ScriptModel {
            values: Object.keys(root.presses).filter(key => root.presses[key].state === "undoing")
        }
        delegate: Timer {
            id: wait
            required property string modelData
            interval: root.undoFor
            running: true
            onTriggered: {
                const press = root.presses[wait.modelData];
                if (!root.stands(wait.modelData, press))
                    return root.setPress(wait.modelData, null);
                root.setPress(wait.modelData, Object.assign({}, press, {state: "sending"}));
                root.send(wait.modelData);
            }
        }
    }
    property var senders: [] // { key, command }, a process each
    function send(key) {
        if (Fixture.active)
            return root.pretended(key);
        root.senders = root.senders.concat([{key, command: ["python3", root.path, "act", root.url].concat(root.presses[key].args)}]);
    }
    function sent(key, answer) {
        const press = root.presses[key];
        if (press && answer.state === "ok") {
            root.setPress(key, Object.assign({}, press, {state: "sent"}));
        } else if (press) {
            console.warn(`${root.script}: what was pressed didn't go through (${answer.state}): ${answer.error}`);
            root.setPress(key, Object.assign({}, press, {state: "failed", kind: answer.state}));
        }
        root.renew(); // Whatever it said: one that timed out may have arrived
    }
    Instantiator {
        model: ScriptModel {
            values: root.senders
            objectProp: "key"
        }
        delegate: Process {
            id: sender
            required property var modelData
            property bool told: false
            command: sender.modelData.command
            running: true
            function tell(text) {
                if (sender.told)
                    return;
                sender.told = true;
                const key = sender.modelData.key;
                let answer = {state: "unreachable", error: root.reason};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                root.sent(key, answer);
                Qt.callLater(() => root.senders = root.senders.filter(one => one.key !== key));
            }
            stdout: StdioCollector {
                onStreamFinished: sender.tell(text)
            }
            onExited: {
                if (!sender.told) // It gave nothing
                    Qt.callLater(sender.tell, "");
            }
        }
    }
}
