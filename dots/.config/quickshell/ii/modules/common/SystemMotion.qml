pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common.functions

// Whether the system asks for less motion: GNOME's "Reduce animation", in either of the keys it has had, which GTK
// apps follow too. Qt has the same as Application.styleHints.accessibility, but KDE's platform theme, the one the shell
// runs on, doesn't fill it in. Read once, and again when dconf's file changes. Tokens.motion.reduced is what to read.
Singleton {
    id: root
    property bool reduced: false

    Process {
        id: reader
        running: true
        command: ["sh", "-c", "gsettings get org.gnome.desktop.a11y.interface reduced-motion; gsettings get org.gnome.desktop.interface enable-animations"]
        stdout: StdioCollector {
            onStreamFinished: root.reduced = /^('reduce'|false)$/m.test(this.text)
        }
    }

    Timer {
        id: again
        interval: 50
        onTriggered: reader.running = true
    }

    FileView {
        path: FileUtils.trimFileProtocol(`${Directories.config}/dconf/user`)
        watchChanges: true
        printErrors: false
        onFileChanged: again.restart()
    }
}
