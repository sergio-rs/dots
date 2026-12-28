import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Widgets

// An icon by its theme name or its file's path, and where there is none to draw (no name, a name the theme lacks, a
// file that is gone or has no picture's header) the Material symbol for the kind of thing it stands for, so neither the
// theme's missing-image glyph nor Quickshell's magenta and black placeholder ever shows. Both fill the same box. Never
// `asynchronous`: KDE's icon library isn't made for two threads, and the shell looks names up in it on its own (iconPath),
// so an icon read on the image loader's crashes the shell now and then.
Item {
    id: root
    property string icon
    property string symbol: "apps"
    property real implicitSize: Appearance.sizes.launcherAppIconSize
    property color symbolColor: Tokens.color.onSurfaceVariant
    property color plateColor: "transparent" // A circle behind the symbol, as the launcher's rows draw theirs
    // "" for a name the theme lacks and for a path with no file
    readonly property string source: root.icon.length > 0 ? Quickshell.iconPath(root.icon, true) : ""
    readonly property bool found: source.length > 0
    implicitWidth: implicitSize
    implicitHeight: implicitSize

    IconImage {
        anchors.fill: parent
        visible: root.found
        source: root.source
    }
    Rectangle {
        anchors.centerIn: parent
        width: Math.min(parent.width, parent.height)
        height: width
        radius: Tokens.shape.full
        visible: !root.found
        color: root.plateColor
        MaterialSymbol {
            anchors.centerIn: parent
            text: root.symbol
            // On a plate the symbol sits inside the circle, as a launcher row's does in its own
            iconSize: parent.width * (root.plateColor.a > 0 ? Appearance.font.pixelSize.hugeass / Appearance.sizes.launcherLeadingSize : 1)
            color: root.symbolColor
        }
    }
}
