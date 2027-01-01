import qs.modules.common
import qs.modules.common.functions
import qs.services
import Qt5Compat.GraphicalEffects
import QtQuick
import Quickshell
import Quickshell.Io

// A picture in the clipboard's history, decoded into a file of its user's alone while it shows, or a pinned one's file.
// Whole within maxWidth by maxHeight, never larger than it is, or filling them (`crop`). Its size is known from the
// entry, so nothing moves as it loads; it is read and scaled down off the UI's thread, and is there at once, with no fade.
Item {
    id: root
    property string entry
    property real maxWidth
    property real maxHeight
    property bool crop: false
    property real radius: Tokens.shape.small

    readonly property var about: root.entry ? Cliphist.describe(root.entry) : null
    readonly property real imageWidth: root.about?.width ?? 0
    readonly property real imageHeight: root.about?.height ?? 0
    readonly property real scale: Math.min(root.maxWidth / Math.max(1, root.imageWidth), root.maxHeight / Math.max(1, root.imageHeight), 1)
    readonly property string imageDecodePath: Directories.cliphistDecode
    readonly property string decoded: `${root.imageDecodePath}/${Cliphist.idOf(root.entry)}`
    property string source
    readonly property alias status: image.status

    implicitWidth: root.crop ? root.maxWidth : root.imageWidth * root.scale
    implicitHeight: root.crop ? root.maxHeight : root.imageHeight * root.scale

    function load() {
        if (root.about?.kind !== "image")
            return;
        if (Fixture.active)
            root.source = FileUtils.trimFileProtocol(Fixture.copiedPicture);
        else if (Cliphist.isPinned(root.entry)) // Its content is a file already
            root.source = Cliphist.pinFile(root.entry);
        else {
            decodeProc.running = false; // Another's, on its way
            decodeProc.running = true;
        }
    }
    Component.onCompleted: root.load()
    onEntryChanged: Qt.callLater(root.load) // Pinned or unpinned while it shows: once its ID follows
    Component.onDestruction: Quickshell.execDetached(["rm", "-f", root.decoded])

    Process {
        id: decodeProc
        property string file
        command: ["bash", "-c", 'umask 077; [ -f "$1" ] && exit; trap \'rm -f "$1.$$"\' EXIT; printf %s "$2" | cliphist decode > "$1.$$" && mv "$1.$$" "$1"',
            "bash", root.decoded, Cliphist.idOf(root.entry)]
        onStarted: decodeProc.file = root.decoded
        onExited: exitCode => {
            if (exitCode === 0 && decodeProc.file === root.decoded)
                root.source = root.decoded;
        }
    }

    layer.enabled: root.source !== ""
    layer.effect: OpacityMask {
        maskSource: Rectangle {
            width: root.width
            height: root.height
            radius: root.radius
        }
    }

    Image {
        id: image
        anchors.fill: parent
        source: root.source ? Qt.resolvedUrl(root.source) : ""
        fillMode: root.crop ? Image.PreserveAspectCrop : Image.PreserveAspectFit
        asynchronous: true
        retainWhileLoading: true
        cache: false // What is deleted from the history shouldn't stay in memory
        readonly property real ratio: (QsWindow.window as QsWindow)?.devicePixelRatio ?? 1
        sourceSize: Qt.size(root.width * image.ratio, root.height * image.ratio)
    }
}
