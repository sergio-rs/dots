import qs.services
import QtQuick
import Quickshell.Io

// A camera's live video over its still (HomeStill), while it's `wanted`: homeserver.py ha-live
// fetches and decodes it, and hands over a pipe of pictures, so the address and its token never reach the shell. When the
// video ends, or brings no picture for `stallAfter`, it goes, so the still under it shows, and it's asked for again
// after a wait that doubles each time until one lasts, and from the next decoder on when this one gave no picture of a
// part it was handed (HomeAssistant.cameraDecoder). No longer wanted, it says it's `gone` once the helper has ended: Qt's
// player waits for its pipe as it goes, which held the shell still for as long as something could still write to it.
Item {
    id: root
    required property string entity
    required property int pixels // How wide the pictures are decoded
    property bool wanted: true
    signal gone()
    property bool playing: false // A picture is in
    property string path: ""
    property string decoder: "" // "vaapi", "cuda" or "software"
    property int stallAfter: 5000 // ms
    readonly property int minRetryDelay: 2000
    readonly property int maxRetryDelay: 60 * 1000
    property int retryDelay: root.minRetryDelay
    property real playingSince: 0 // ms
    property int place: 0 // The decoder's, in the order they're tried
    property real partAt: 0 // When its last part of the video came, and its last picture (ms)
    property real pictureAt: 0
    property bool leaving: false // The helper was told to end, as nobody wanted it

    onWantedChanged: {
        if (root.wanted || root.leaving)
            return; // One leaving starts again as it ends
        retry.stop();
        if (!helper.running)
            return root.gone();
        root.leaving = true;
        helper.running = false;
    }

    Process {
        id: helper
        running: true
        stdinEnabled: true // It ends as this closes
        command: HomeAssistant.script(["ha-live", HomeAssistant.settings.url, root.entity, root.pixels, HomeAssistant.cameraDecoder])
        stdout: SplitParser {
            onRead: line => {
                let answer = {};
                try {
                    answer = JSON.parse(line);
                } catch (e) {}
                if (["ok", "part"].includes(answer.state))
                    root.partAt = Date.now();
                if (answer.state !== "ok")
                    return; // It exits, or goes on
                root.pictureAt = 0;
                root.place = answer.place;
                if (answer.decoder === "software" && root.decoder !== answer.decoder)
                    console.warn("No graphics card decodes the camera's video: the processor does");
                root.decoder = answer.decoder;
                root.path = answer.path;
            }
        }
        onExited: {
            if (root.playing && Date.now() - root.playingSince > root.maxRetryDelay)
                root.retryDelay = root.minRetryDelay;
            else if (!root.leaving && root.path.length > 0 && root.partAt > root.pictureAt)
                HomeAssistant.cameraDecoder = root.place + 1;
            root.playing = false;
            root.path = "";
            const left = root.leaving;
            root.leaving = false;
            if (!root.wanted)
                root.gone();
            else if (left)
                helper.running = true;
            else
                retry.restart();
        }
    }
    Timer {
        id: retry
        interval: root.retryDelay
        onTriggered: {
            root.retryDelay = Math.min(root.retryDelay * 2, root.maxRetryDelay);
            helper.running = true;
        }
    }
    Timer { // Each picture starts it again
        id: stalled
        interval: root.stallAfter
        running: root.path.length > 0
        onTriggered: helper.running = false
    }

    Loader {
        id: video
        anchors.fill: parent
        active: root.path.length > 0
        source: "HomeVideo.qml"
        onLoaded: video.item.path = root.path
    }
    Connections {
        target: video.item
        function onFramed() {
            stalled.restart();
            root.pictureAt = Date.now();
            if (root.playing)
                return;
            root.playingSince = Date.now();
            root.playing = true;
        }
        function onFailed() {
            helper.running = false;
        }
    }
}
