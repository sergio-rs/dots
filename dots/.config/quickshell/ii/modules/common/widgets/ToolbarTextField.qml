import QtQuick
import QtQuick.Layouts
import QtQuick.Controls
import qs.modules.common
import qs.modules.common.widgets

TextField {
    id: filterField
    Accessible.name: filterField.placeholderText
    Accessible.description: filterField.echoMode === TextInput.Password ? filterField.placeholderText : "" // As MaterialTextField's
    // Qt's stock Undo/Redo/Cut/Copy/Paste menu; Ctrl+C/V and middle-click paste still work.
    ContextMenu.menu: null

    property real unit: 1 // As its Toolbar's
    property alias colBackground: background.color

    Layout.fillHeight: true
    implicitWidth: Math.round(200 * filterField.unit)
    padding: Math.round(Appearance.sizes.rowPadding * filterField.unit)

    placeholderTextColor: Tokens.color.subtext
    color: Tokens.color.onSurfaceVariant
    property var axes: Appearance.font.variableAxes.main // Drawn at the font's size (Appearance.font.keepAtSize)
    Component.onCompleted: Appearance.font.keepAtSize(filterField)
    font {
        family: Appearance.font.family.main
        pixelSize: Appearance.font.pixelSize.small
        hintingPreference: Font.PreferFullHinting
    }
    renderType: Text.NativeRendering
    selectedTextColor: Tokens.color.onSecondaryContainer
    selectionColor: Tokens.color.secondaryContainer

    background: Rectangle {
        id: background
        color: Tokens.seeThrough.surfaceContainerLow
        radius: Tokens.shape.full
    }
}
