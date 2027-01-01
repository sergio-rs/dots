import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common
import qs.modules.common.functions

// A screen's picture, in a file of this capture's own: the last one's may still be being read. It goes with this, unless
// whoever took it deletes it (`taken`)
Process {
    id: root
    running: true
    required property ShellScreen screen
    property string format: "png" // Or ppm, which isn't compressed: there in a quarter of the time
    property bool taken: false
    readonly property double startedAt: Date.now()
    readonly property string screenshotPath: `${Directories.screenshotTemp}/image-${screen.name}-${startedAt}`
    command: ["bash", "-c", `mkdir -p '${StringUtils.shellSingleQuoteEscape(Directories.screenshotTemp)}' && exec grim -t ${format} -o '${StringUtils.shellSingleQuoteEscape(screen.name)}' '${StringUtils.shellSingleQuoteEscape(screenshotPath)}'`]
    Component.onDestruction: {
        if (root.taken) return;
        root.signal(15); // First, or grim could write it after
        Quickshell.execDetached(["rm", "-f", root.screenshotPath]);
    }
}
