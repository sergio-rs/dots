import qs.modules.common
import qs.modules.common.functions
import QtQuick
import QtQuick.Controls.Material
import QtQuick.Controls

/**
 * Material 3 styled TextArea (filled style)
 * https://m3.material.io/components/text-fields/overview
 * Note: We don't use NativeRendering because it makes the small placeholder text look weird
 */
TextArea {
    id: root
    Accessible.name: root.placeholderText
    // Qt's stock Undo/Redo/Cut/Copy/Paste menu; Ctrl+C/V and middle-click paste still work.
    ContextMenu.menu: null
    Material.theme: Material.System
    Material.accent: Tokens.color.primary
    Material.primary: Tokens.color.primary
    Material.background: Tokens.color.surface
    Material.foreground: Tokens.color.onSurface
    Material.containerStyle: Material.Filled
    renderType: Text.QtRendering

    selectedTextColor: Tokens.color.onSecondaryContainer
    selectionColor: Tokens.color.secondaryContainer
    placeholderTextColor: Tokens.color.subtext

    // Drawn as MaterialTextField is (a line around it, no fill), for an area among fields
    property bool outlined: false
    readonly property color lineColor: root.focus ? Tokens.color.primary : root.hovered ? Tokens.color.outline : Tokens.color.outlineVariant

    background: Rectangle {
        implicitHeight: 56
        color: root.outlined ? "transparent" : Tokens.color.surface
        topLeftRadius: Tokens.shape.extraSmall
        topRightRadius: Tokens.shape.extraSmall
        bottomLeftRadius: root.outlined ? Tokens.shape.extraSmall : Tokens.shape.none
        bottomRightRadius: root.outlined ? Tokens.shape.extraSmall : Tokens.shape.none
        border.width: !root.outlined ? 0 : root.focus ? 2 : 1 // The field's outline: thicker with the focus
        border.color: root.lineColor
        Behavior on border.color {
            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
        }
        Rectangle {
            visible: !root.outlined
            anchors {
                left: parent.left
                right: parent.right
                bottom: parent.bottom
            }
            height: 1
            color: root.lineColor

            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }
    }

    property var axes: Appearance.font.variableAxes.main // Drawn at the font's size (Appearance.font.keepAtSize)
    Component.onCompleted: Appearance.font.keepAtSize(root)

    font {
        family: Appearance.font.family.main
        pixelSize: Appearance?.font.pixelSize.small ?? 15
        hintingPreference: Font.PreferFullHinting
    }
    wrapMode: TextEdit.Wrap
    // Tab goes on to the next control, as from any field, rather than into the text; Ctrl+Tab is the window's
    Keys.onTabPressed: event => event.accepted = event.modifiers === Qt.NoModifier && KeyNav.tabOn(root, true)
    Keys.onBacktabPressed: event => event.accepted = !(event.modifiers & ~Qt.ShiftModifier) && KeyNav.tabOn(root, false)
    onActiveFocusChanged: KeyNav.reached(root)
}
