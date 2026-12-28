import qs.modules.common
import QtQuick
import QtQuick.Controls
import QtQuick.Templates as T

/**
 * Does not include visual layout, but includes the easily neglected colors.
 * A bare TextField, as a TextInput doesn't say whether Tab brought it the focus (FocusRing).
 */
T.TextField {
    id: root
    implicitWidth: Math.ceil(root.contentWidth) + root.leftPadding + root.rightPadding
    implicitHeight: root.contentHeight + root.topPadding + root.bottomPadding
    // Qt's stock Undo/Redo/Cut/Copy/Paste menu; Ctrl+C/V and middle-click paste still work.
    ContextMenu.menu: null
    color: Tokens.color.onSurfaceVariant
    renderType: Text.NativeRendering
    selectedTextColor: Tokens.color.onSecondaryContainer
    selectionColor: Tokens.color.secondaryContainer
    property var axes: Appearance.font.variableAxes.main // Drawn at the font's size (Appearance.font.keepAtSize)
    Component.onCompleted: Appearance.font.keepAtSize(root)
    font {
        family: Appearance.font.family.main
        pixelSize: Appearance?.font.pixelSize.small ?? 15
        hintingPreference: Font.PreferFullHinting
    }
}
