import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common
import qs.modules.common.functions

// From https://github.com/caelestia-dots/shell with modifications.
// License: GPLv3

IconOrSymbol {
    id: root
    required property var fileModelData
    property bool picture: false // `file` says it is an image: its own picture shows, once it has loaded
    symbol: own.status === Image.Ready ? "" : root.picture ? "image" : fileModelData.fileIsDir ? "folder" : "draft"
    icon: {
        if (!fileModelData.fileIsDir)
            return "application-x-zerosize"; // Until `file` says its type

        const own = [Directories.documents, Directories.downloads, Directories.music, Directories.pictures, Directories.videos]
            .some(dir => FileUtils.trimFileProtocol(dir) === fileModelData.filePath) ? `folder-${fileModelData.fileName.toLowerCase()}` : "";
        return [own, "inode-directory"].find(name => name.length > 0 && Quickshell.iconPath(name, true).length > 0) ?? "";
    }

    StyledImage {
        id: own
        anchors.fill: parent
        fillMode: Image.PreserveAspectFit
        source: root.picture ? fileModelData.fileUrl : ""
    }

    Process {
        running: !fileModelData.fileIsDir
        command: ["file", "--mime", "-b", fileModelData.filePath]
        stdout: StdioCollector {
            onStreamFinished: {
                const mime = text.split(";")[0].replace("/", "-");
                root.picture = Images.validImageTypes.some(t => mime === `image-${t}`);
                root.icon = root.picture ? "" : mime;
            }
        }
    }
}
