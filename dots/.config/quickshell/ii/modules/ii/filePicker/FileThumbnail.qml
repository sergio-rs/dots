import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

/**
 * A file's freedesktop thumbnail (~/.cache/thumbnails, the cache file managers and the wallpaper
 * selector share), made when it isn't there yet: magick for an image, ffmpegthumbnailer for a
 * video's frame a tenth of the way in.
 */
StyledImage {
    id: root

    required property string sourcePath
    property bool isVideo: false
    property string sizeName: "large"
    // The file's URI as GLib and KIO write it (they leave these unescaped), so the hash, and with
    // it the cache file, is the one a file manager uses too
    readonly property string fileUri: "file://" + sourcePath.split("/").map(part => encodeURIComponent(part)
        .replace(/%(21|24|26|27|28|29|2A|2B|2C|3A|3B|3D|40)/gi, (m, hex) => String.fromCharCode(parseInt(hex, 16)))).join("/")
    readonly property string thumbnailUrl: `${Directories.genericCache}/thumbnails/${sizeName}/${Qt.md5(fileUri)}.png`
    readonly property string failUrl: `${Directories.genericCache}/thumbnails/fail/ii-file-picker/${Qt.md5(fileUri)}.png`
    readonly property bool failed: generator.failed

    asynchronous: true
    cache: false
    smooth: true
    fillMode: Image.PreserveAspectCrop
    opacity: status === Image.Ready ? 1 : 0
    Behavior on opacity {
        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
    }

    Component.onCompleted: generator.running = true

    Process {
        id: generator
        property bool failed: false
        // Arguments, not interpolation: a name can hold quotes. At most four run at once (a slot
        // each, by flock), as a folder on a USB drive would start dozens. Newer than the file, or
        // it is made again; a failure is remembered beside the cache, until the file changes.
        // Written beside and moved in, so a tile never shows half a file; a tile scrolled away
        // stops its own (TERM reaches the child, and the half-made file goes).
        command: ["sh", "-c", `
            [ -s "$2" ] && [ "$2" -nt "$1" ] && exit 0
            [ -e "$5" ] && [ "$5" -nt "$1" ] && exit 1
            mkdir -p "\${2%/*}" "\${5%/*}" || exit 1
            tmp="$2.$$.part.png"; child=
            trap '[ -n "$child" ] && kill "$child" 2>/dev/null; rm -f "$tmp"; exit 1' TERM INT
            while :; do
                for slot in 0 1 2 3; do
                    exec 9>"\${5%/*}/.slot$slot"
                    flock -n 9 && break 2
                done
                sleep 0.2
            done
            [ -s "$2" ] && [ "$2" -nt "$1" ] && exit 0
            if [ "$4" = video ]; then
                ffmpegthumbnailer -i "$1" -o "$tmp" -s "$3" -t 10% -c png >/dev/null 2>&1 &
            else
                magick "$1[0]" -auto-orient -thumbnail "$3x$3" "$tmp" >/dev/null 2>&1 &
            fi
            child=$!
            if wait "$child" && [ -s "$tmp" ]; then mv -f "$tmp" "$2"; exit 0; fi
            rm -f "$tmp"; : > "$5"; exit 1`,
            "sh", root.sourcePath, FileUtils.trimFileProtocol(root.thumbnailUrl),
            String(Images.thumbnailSizes[root.sizeName]), root.isVideo ? "video" : "image",
            FileUtils.trimFileProtocol(root.failUrl)]
        onExited: (exitCode, exitStatus) => {
            generator.failed = exitCode !== 0;
            root.source = "";
            if (exitCode === 0)
                root.source = root.thumbnailUrl;
        }
    }
}
