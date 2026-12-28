import qs.modules.common
import qs.modules.common.functions
import QtQuick
import QtQuick.Controls.Material
import QtQuick.Controls

/**
 * Material 3 styled TextField (filled style)
 * https://m3.material.io/components/text-fields/overview
 * Note: We don't use NativeRendering because it makes the small placeholder text look weird
 */
TextField {
    id: root
    Accessible.name: root.placeholderText
    Accessible.description: root.echoMode === TextInput.Password ? root.placeholderText : "" // Qt keeps a hidden password's name to itself
    // Qt's stock Undo/Redo/Cut/Copy/Paste menu; Ctrl+C/V and middle-click paste still work.
    ContextMenu.menu: null
    Material.theme: Material.System
    Material.accent: Tokens.color.primary
    Material.primary: Tokens.color.primary
    Material.background: Tokens.color.surface
    Material.foreground: Tokens.color.onSurface
    Material.containerStyle: Material.Outlined
    renderType: Text.QtRendering

    selectedTextColor: Tokens.color.onSecondaryContainer
    selectionColor: Tokens.color.secondaryContainer
    placeholderTextColor: Tokens.color.subtext
    clip: true
    onActiveFocusChanged: KeyNav.reached(root)

    property var axes: Appearance.font.variableAxes.main // Drawn at the font's size (Appearance.font.keepAtSize)
    Component.onCompleted: Appearance.font.keepAtSize(root)

    font {
        family: Appearance.font.family.main
        pixelSize: Appearance?.font.pixelSize.small ?? 15
        hintingPreference: Font.PreferFullHinting
    }
    wrapMode: TextEdit.Wrap

    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.NoButton
        hoverEnabled: true
        cursorShape: Qt.IBeamCursor
    }
}
