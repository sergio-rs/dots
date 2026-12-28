import qs.modules.common
import QtQuick
import QtQuick.Controls

/**
 * Does not include visual layout, but includes the easily neglected colors.
 */
TextArea {
    id: root
    Accessible.name: root.placeholderText
    // Qt's stock Undo/Redo/Cut/Copy/Paste menu; Ctrl+C/V and middle-click paste still work.
    ContextMenu.menu: null
    renderType: Text.NativeRendering
    selectedTextColor: Tokens.color.onSecondaryContainer
    selectionColor: Tokens.color.secondaryContainer
    placeholderTextColor: Tokens.color.subtext
    color: Tokens.color.onBackground
    property var axes: Appearance.font.variableAxes.main // Drawn at the font's size (Appearance.font.keepAtSize)
    Component.onCompleted: Appearance.font.keepAtSize(root)
    font {
        family: Appearance.font.family.main
        pixelSize: Appearance?.font.pixelSize.small ?? 15
        hintingPreference: Font.PreferFullHinting
    }
}
