import qs.modules.common
import QtMultimedia
import QtQuick
import Qt5Compat.GraphicalEffects

// The pictures homeserver.py ha-live decodes, each drawn as it comes, in the still's shape. It fades in on the first. It
// has no sound to play. HomeLive loads it only once there is a video, as Qt's player takes a moment to load.
Item {
    id: root
    property string path: "" // The helper's pipe
    signal framed()
    signal failed()

    MediaPlayer {
        source: root.path.length > 0 ? `file://${root.path}` : ""
        autoPlay: true
        videoOutput: output
        // The pipe says at once what it holds. PlaybackIntent.LowLatencyStreaming throws away what it probed.
        playbackOptions.probeSize: 65536
        onErrorOccurred: root.failed()
    }
    VideoOutput {
        id: output
        property bool drawn: false
        anchors.fill: parent
        fillMode: VideoOutput.PreserveAspectCrop
        opacity: output.drawn ? 1 : 0
        Behavior on opacity {
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
        layer.enabled: true
        layer.effect: OpacityMask {
            maskSource: Rectangle {
                width: output.width
                height: output.height
                radius: Tokens.shape.medium
            }
        }
    }
    Connections {
        target: output.videoSink
        function onVideoFrameChanged() {
            if (root.path.length === 0)
                return;
            output.drawn = true;
            root.framed();
        }
    }
}
