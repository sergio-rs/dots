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
    readonly property string key: Cliphist.keyOf(root.entry) // The same once it is pinned, so it isn't drawn again
    property string shownKey: ""
    property string source
    property string decoded: "" // A file of its own, which goes as it stops showing
    property bool undecoded: false
    readonly property bool failed: root.undecoded || image.status === Image.Error
    readonly property alias status: image.status

    implicitWidth: root.crop ? root.maxWidth : root.imageWidth * root.scale
    implicitHeight: root.crop ? root.maxHeight : root.imageHeight * root.scale

    function load() {
        const unpinned = root.source !== "" && root.decoded === "" && !Cliphist.isPinned(root.entry); // Its file went with the pin
        if (root.key === root.shownKey && !unpinned)
            return;
        root.forget();
        root.shownKey = root.key;
        if (root.about?.kind !== "image")
            return;
        if (Fixture.active)
            root.source = FileUtils.trimFileProtocol(Fixture.copiedPicture);
        else if (Cliphist.isPinned(root.entry)) // Its content is a file already
            root.source = Cliphist.pinFile(root.entry);
        else {
            root.decoded = Cliphist.newFile();
            decodeProc.running = true;
        }
    }
    function forget() {
        decodeProc.running = false;
        root.source = "";
        root.undecoded = false;
        if (root.decoded !== "")
            Quickshell.execDetached(["rm", "-f", root.decoded]);
        root.decoded = "";
    }
    Component.onCompleted: root.load()
    onEntryChanged: Qt.callLater(root.load) // As it is pinned or unpinned its entry and the pins change one after the other
    Component.onDestruction: root.forget()

    Process {
        id: decodeProc
        property string file
        // One process, so none is left writing the file once it is let go
        command: ["bash", "-c", 'umask 077; exec cliphist decode < <(printf %s "$1") > "$2"', "bash", Cliphist.idOf(root.entry), root.decoded]
        onStarted: decodeProc.file = root.decoded
        onExited: exitCode => {
            if (decodeProc.file !== root.decoded) // Let go for another
                return;
            root.undecoded = exitCode !== 0;
            root.source = exitCode === 0 ? root.decoded : "";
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
        cache: false // What is deleted from the history shouldn't stay in memory
        readonly property real ratio: (QsWindow.window as QsWindow)?.devicePixelRatio ?? 1
        sourceSize: Qt.size(root.width * image.ratio, root.height * image.ratio)
    }
}
