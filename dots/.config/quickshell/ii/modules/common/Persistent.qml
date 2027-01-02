pragma Singleton
pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root
    property alias states: persistentStatesJsonAdapter
    property string fileDir: Directories.state
    property string fileName: "states.json"
    property string filePath: `${root.fileDir}/${root.fileName}`

    property bool ready: false
    property string previousHyprlandInstanceSignature: ""
    property bool isNewHyprlandInstance: previousHyprlandInstanceSignature !== states.hyprlandInstanceSignature

    onReadyChanged: {
        root.previousHyprlandInstanceSignature = root.states.hyprlandInstanceSignature
        root.states.hyprlandInstanceSignature = Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE") || ""
    }

    Timer {
        id: fileReloadTimer
        interval: 50 // Before a write: as the shell reloads, the old one's last write comes while the new one's first waits
        repeat: false
        onTriggered: {
            persistentStatesFileView.reload()
        }
    }

    Timer {
        id: fileWriteTimer
        interval: 100
        repeat: false
        onTriggered: {
            if (!root.ready) // Not read yet: the defaults would go over what it says
                return;
            persistentStatesFileView.writeAdapter()
        }
    }

    Process {
        id: makeFileDir
        command: ["mkdir", "-p", root.fileDir.replace(/^file:\/\//, "")]
        onExited: persistentStatesFileView.writeAdapter()
    }

    // Writes now what waits to be written
    function save() {
        if (!fileWriteTimer.running)
            return;
        fileWriteTimer.stop();
        fileWriteTimer.triggered();
    }

    FileView {
        id: persistentStatesFileView
        path: root.filePath

        watchChanges: true
        // Written at once, as Config is: an async write loads what it wrote back into the adapter, over what changed meanwhile.
        blockWrites: true
        onFileChanged: fileReloadTimer.restart()
        onAdapterUpdated: fileWriteTimer.restart()
        onLoaded: root.ready = true
        // The defaults written, read back once they are on disk: a read asked for during a write is dropped, and the
        // file watch, set before its folder existed, never saw it.
        onSaved: if (!root.ready) fileReloadTimer.restart()
        onLoadFailed: error => {
            console.log("Failed to load persistent states file:", error);
            if (error == FileViewError.FileNotFound) {
                // Its folder first: nothing else is sure to have made it by now on a fresh HOME.
                makeFileDir.running = true;
            }
        }

        adapter: JsonAdapter {
            id: persistentStatesJsonAdapter

            property string hyprlandInstanceSignature: ""

            property JsonObject sidebar: JsonObject {
                property JsonObject bottomGroup: JsonObject {
                    property bool collapsed: false
                    property int tab: 0
                }
            }

            property JsonObject library: JsonObject {
                property string seenAt: "" // When the fetch the bar's Library popup last showed started (UTC, ISO)
                property string watchOrder: "newest" // The sidebar's library, in Watch (WatchLibrary.orders)
                property string readOrder: "newest" // And in Read (ReadLibrary.orders)
            }

            property JsonObject calendar: JsonObject {
                property string lastUsed: "" // The address of the calendar the last new event went to, the next one's
            }

            property JsonObject music: JsonObject {
                property string downloadFolder: "" // Where the Music tab downloads playlists; "" is the user's Downloads
                property var playlistsSeen: ({}) // Each playlist as they last saw it (Music.playlistsSeen)
                property var last: ({}) // What the shell's own player played last (Music.last); {} is nothing yet
            }

            property JsonObject idle: JsonObject {
                property bool inhibit: false
                property bool agents: false // Keep awake while the sidebar's agents work
            }

            property JsonObject overlay: JsonObject {
                property list<string> open: ["crosshair", "recorder", "volumeMixer", "resources"]
                property JsonObject crosshair: JsonObject {
                    property bool pinned: false
                    property bool clickthrough: true
                    property real x: 827
                    property real y: 441
                    property real width: 250
                    property real height: 100
                }
                property JsonObject recorder: JsonObject {
                    property bool pinned: false
                    property bool clickthrough: false
                    property real x: 80
                    property real y: 80
                    property real width: 350
                    property real height: 130
                }
                property JsonObject resources: JsonObject {
                    property bool pinned: false
                    property bool clickthrough: true
                    property real x: 1500
                    property real y: 770
                    property real width: 350
                    property real height: 200
                    property int tabIndex: 0
                }
                property JsonObject volumeMixer: JsonObject {
                    property bool pinned: false
                    property bool clickthrough: false
                    property real x: 80
                    property real y: 280
                    property real width: 350
                    property real height: 600
                    property int tabIndex: 0
                }
                property JsonObject notes: JsonObject {
                    property bool pinned: false
                    property bool clickthrough: true
                    property real x: 1400
                    property real y: 42
                    property real width: 460
                    property real height: 330
                }
            }

            property JsonObject filePicker: JsonObject {
                property string sortField: "date" // "name", "date" or "size"
                property bool sortReversed: false
            }

            property JsonObject timer: JsonObject {
                property JsonObject pomodoro: JsonObject {
                    property bool running: false
                    property int start: 0
                    property bool isBreak: false
                    property int cycle: 0
                }
                property JsonObject stopwatch: JsonObject {
                    property bool running: false
                    property int start: 0
                    property list<var> laps: []
                }
            }
        }
    }
}
