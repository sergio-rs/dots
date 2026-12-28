pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io

// Screenshots and screen recordings, for the bar's capture pill and its card: end-4's region selector, grim and
// his record script, as Super+Shift+S, Super+Shift+R and Ctrl+Alt+R run them. Hyprland says when something starts
// reading the screen, so a recording started from a key shows too: whether that is wf-recorder is asked then, and once a
// second only while one runs, for how long it has.
Singleton {
    id: root
    property bool recording: false
    property int recordingSeconds: 0

    function screenshotArea() {
        Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "region", "screenshot"]);
    }
    function screenshotScreen(screenName) {
        const captureCmd = `grim -o '${StringUtils.shellSingleQuoteEscape(screenName)}' -`;
        const saveDir = Config.options.screenSnip.savePath;
        if (saveDir === "") {
            Quickshell.execDetached(["bash", "-c", `${captureCmd} | wl-copy && notify-send '${StringUtils.shellSingleQuoteEscape(Translation.tr("Screenshot copied to clipboard"))}' -a '${StringUtils.shellSingleQuoteEscape(Translation.tr("Screenshot"))}'`]);
            return;
        }
        Quickshell.execDetached(["bash", "-c",
            `dir='${StringUtils.shellSingleQuoteEscape(saveDir)}' && mkdir -p "$dir" && file="$dir/screenshot-$(date '+%Y-%m-%d_%H.%M.%S').png" && ` +
            `${captureCmd} | tee >(wl-copy) > "$file" && notify-send '${StringUtils.shellSingleQuoteEscape(Translation.tr("Screenshot saved"))}' "$file" -a '${StringUtils.shellSingleQuoteEscape(Translation.tr("Screenshot"))}' -i "$file"`]);
    }
    function recordArea() {
        Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "region", "recordWithSound"]);
    }
    function recordScreen() {
        Quickshell.execDetached([Directories.recordScriptPath, "--fullscreen", "--sound"]);
        root.ask(true); // At once, so a second click stops it rather than starting another
    }
    // The record script stops a recording that runs, and starts one when none does.
    function stop() {
        Quickshell.execDetached([Directories.recordScriptPath, "--sound"]);
        root.ask(false); // At once, so a second click doesn't start another
    }
    // What was asked shows until a read agrees with it: the script takes a moment to start or end wf-recorder, and a read
    // before that would turn the pill back. One that never agrees (it didn't start) is believed once the wait is over.
    function ask(recording) {
        root.recording = recording;
        asked.restart();
    }
    Timer {
        id: asked
        interval: 3000
        onTriggered: root.look()
    }

    readonly property bool watching: Config.ready && (Config.options.bar.utilButtons.showScreenSnip || Config.options.bar.utilButtons.showScreenRecord) && !Fixture.active
    onWatchingChanged: root.look() // One that ran before the shell did
    function look() {
        if (!root.watching)
            return;
        recordingProc.again = recordingProc.running; // Asked before wf-recorder was there, perhaps
        recordingProc.running = true;
    }
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            if (event.name === "screencast" && event.data.startsWith("1"))
                root.look();
        }
    }
    Timer {
        interval: 1000
        repeat: true
        running: root.watching && root.recording
        onTriggered: root.look()
    }
    Process {
        id: recordingProc
        property bool again: false
        command: ["ps", "-o", "etimes=", "-C", "wf-recorder"]
        stdout: StdioCollector {
            onStreamFinished: root.recordingSeconds = parseInt(text.trim().split(/\s+/)[0]) || 0
        }
        onExited: exitCode => {
            const runs = exitCode === 0;
            if (runs === root.recording)
                asked.stop();
            else if (!asked.running)
                root.recording = runs;
            if (recordingProc.again)
                root.look();
        }
    }
}
