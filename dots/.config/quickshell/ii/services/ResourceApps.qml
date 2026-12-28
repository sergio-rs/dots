pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

// The apps using the most memory (scripts/resources/apps.py), for the Resources card: one list for every copy of the
// card (the pill's, the island's, the Needs card's), read every few seconds while one is open and kept while none is,
// so a card opens on the last answer. End quits an app; the script decides whether it may.
Singleton {
    id: root
    property var apps: []
    // "loading" until a read has answered, then "ready", or "error" when the last read ended with no answer. An
    // error keeps the list it had.
    property string status: "loading"
    property string ending // The app End was pressed on, until a read no longer has it
    property int watchers: 0 // The cards open
    // Under the pointer the rows keep their places, so an End doesn't move to another app as it's aimed at; once the
    // pointer leaves, the next read sorts them by memory again
    property bool keepPlaces: false

    readonly property string script: Quickshell.shellPath("scripts/resources/apps.py")
    Timer {
        running: root.watchers > 0
        repeat: true
        triggeredOnStart: true
        interval: 3000
        onTriggered: if (!reader.running && !ender.running) reader.running = true
    }
    onWatchersChanged: if (root.watchers === 0) {
        reader.running = false;
        root.ending = "";
        root.keepPlaces = false;
    }
    Process {
        id: reader
        command: ["python3", root.script, "list"]
        stdout: StdioCollector {
            onStreamFinished: {
                let fresh = null;
                try {
                    fresh = JSON.parse(text).apps;
                } catch (e) {}
                if (!Array.isArray(fresh)) {
                    if (root.watchers > 0) // Else a read cut short as the card closed
                        root.status = "error";
                    return;
                }
                root.apps = root.inPlace(fresh);
                root.status = "ready";
                if (!root.apps.some(app => app.key === root.ending))
                    root.ending = "";
            }
        }
    }
    Process {
        id: ender
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    if (JSON.parse(text).ended === 0)
                        root.ending = ""; // Refused, or gone already: nothing is on its way
                } catch (e) {}
            }
        }
        onExited: if (root.watchers > 0) reader.running = true // What's left once it's had its say
    }
    function end(app) {
        if (!app.endable || ender.running)
            return;
        root.ending = app.key;
        ender.command = ["python3", root.script, "end", app.key];
        ender.running = true;
    }
    function inPlace(fresh) {
        if (!root.keepPlaces)
            return fresh;
        const place = key => {
            const at = root.apps.findIndex(app => app.key === key);
            return at < 0 ? root.apps.length : at;
        };
        return fresh.slice().sort((a, b) => place(a.key) - place(b.key));
    }
    // An app that doesn't go (one asking to save first) gets its icon and End back
    Timer {
        id: endingTimeout
        interval: 10000
        onTriggered: root.ending = ""
    }
    onEndingChanged: root.ending ? endingTimeout.restart() : endingTimeout.stop()
}
