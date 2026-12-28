import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

/**
 * Thumbnail image. It currently generates to the right place at the right size, but does not handle metadata/maintenance on modification.
 * See Freedesktop's spec: https://specifications.freedesktop.org/thumbnail-spec/thumbnail-spec-latest.html
 */
StyledImage {
    id: root

    property bool generateThumbnail: true
    required property string sourcePath
    property string thumbnailSizeName: Images.thumbnailSizeNameForDimensions(sourceSize.width, sourceSize.height)
    property string thumbnailPath: {
        if (sourcePath.length == 0) return;
        const resolvedUrlWithoutFileProtocol = FileUtils.trimFileProtocol(`${Qt.resolvedUrl(sourcePath)}`);
        const encodedUrlWithoutFileProtocol = resolvedUrlWithoutFileProtocol.split("/").map(part => encodeURIComponent(part)).join("/");
        const md5Hash = Qt.md5(`file://${encodedUrlWithoutFileProtocol}`);
        return `${Directories.genericCache}/thumbnails/${thumbnailSizeName}/${md5Hash}.png`;
    }
    // The cached thumbnail once it is there: loading it before logs a warning for the missing file
    property string shownPath: ""
    source: shownPath

    asynchronous: true
    smooth: true
    mipmap: false

    // Looks for the cached thumbnail, making it first if `generateThumbnail`, and shows it once it is there; the one
    // shown stays meanwhile
    function refresh() {
        if (thumbnailCheck.busy) { // One look at a time, so each exit is of the path it was started for
            thumbnailCheck.again = true;
            return;
        }
        if (root.sourcePath.length == 0) {
            root.shownPath = "";
            return;
        }
        const thumbnail = FileUtils.trimFileProtocol(root.thumbnailPath);
        const maxSize = Images.thumbnailSizes[root.thumbnailSizeName];
        thumbnailCheck.path = root.thumbnailPath;
        thumbnailCheck.command = root.generateThumbnail
            ? ["bash", "-c", '[ -f "$1" ] || { mkdir -p "${1%/*}" && magick "$2" -resize "$3" "$1"; }', "thumbnail", thumbnail, root.sourcePath, `${maxSize}x${maxSize}`]
            : ["test", "-f", thumbnail];
        thumbnailCheck.busy = true;
        thumbnailCheck.running = true;
    }
    onThumbnailPathChanged: root.refresh()
    Component.onCompleted: root.refresh()
    Process {
        id: thumbnailCheck
        property string path // The one it was started for
        property bool busy: false
        property bool again: false // Asked for while busy: the path may have changed
        onExited: (exitCode, exitStatus) => {
            busy = false;
            if (again) {
                again = false;
                root.refresh();
                return;
            }
            root.shownPath = exitCode === 0 ? path : "";
        }
    }
}
