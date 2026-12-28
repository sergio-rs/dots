import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.background

// How bright the wallpaper is, part by part, for the lock to darken it (or, in light mode, lighten it) only as much as its
// words need (LockView). Measured as the wallpaper changes and never as the screen locks. Lock loads it by its address:
// without it, or with a picture ImageMagick can't read, the lock has the scrim it always had.
Scope {
    id: root
    // The blur evens out about a sixteenth of the picture's width
    readonly property int columns: Config.options.lock.blur.enable ? 16 : 64
    WallpaperPlace {
        id: place
        screen: Quickshell.screens[0] ?? null // Its file is every screen's
    }
    property var rows: [] // Of colours, the picture's top first

    readonly property var command: ["nice", "-n", "19", "magick", "-define", "jpeg:size=512x512", `${FileUtils.trimFileProtocol(place.path)}[0]`,
        "-resize", `${root.columns}x`, "-alpha", "off", "-colorspace", "sRGB", "-depth", "8", "txt:-"]
    onCommandChanged: Qt.callLater(root.measure)
    Component.onCompleted: Qt.callLater(root.measure)
    function measure() {
        root.rows = [];
        measuring.running = false;
        if (place.path.length > 0)
            measuring.exec(root.command);
    }
    Process {
        id: measuring
        stdout: StdioCollector {
            onStreamFinished: {
                const rows = [];
                for (const line of text.split("\n")) { // "3,0: (18,52,86)  #123456  srgb(18,52,86)", row after row
                    const [, y, colour] = line.match(/^\d+,(\d+):.*?(#[0-9A-F]{6})/) ?? [];
                    if (colour)
                        (rows[y] = rows[y] ?? []).push(Qt.color(colour));
                }
                root.rows = rows;
            }
        }
    }

    // The least of the surface's colour over the wallpaper, from `least` up, with which `onSurface` reads (WCAG's 4.5:1) over
    // each of these parts of it: rects in fractions of the picture's size
    function scrim(least, parts) {
        let most = least;
        for (const part of parts) {
            for (const row of root.across(root.rows, part.y, part.height)) {
                for (const colour of root.across(row, part.x, part.width)) {
                    while (most < 1 && ColorUtils.contrast(Tokens.color.onSurface, ColorUtils.mix(Tokens.color.surface, colour, most)) < 4.5)
                        most = Math.min(1, most + 0.05);
                }
            }
        }
        return most;
    }
    function across(cells, from, length) {
        return cells.slice(Math.max(0, Math.floor(from * cells.length)), Math.max(0, Math.ceil((from + length) * cells.length)));
    }
}
