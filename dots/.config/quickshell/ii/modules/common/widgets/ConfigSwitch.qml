import qs.modules.common.widgets
import qs.modules.common
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

RippleButton {
    id: root
    property string buttonIcon
    property string keywords // Other words the search finds it by (modules/settings/options.js)
    property alias iconSize: iconWidget.iconSize
    property real iconSlotWidth: -1
    property bool elideLabel: false

    // In a section's rows (SettingsGroup) it is its row's container, the Pixel's list item at compact density
    // (listRowHeight): a tap anywhere on it flips the switch, and the group draws its fill and state layer
    readonly property bool settingsFillsRow: !!root.parent?.settingsGroupRows
    readonly property real fillSide: root.settingsFillsRow ? root.parent.settingsSidePadding : 0
    readonly property real fillTop: root.settingsFillsRow ? root.parent.settingsVerticalPadding : 0

    Layout.fillWidth: true
    Layout.leftMargin: -root.fillSide
    Layout.rightMargin: -root.fillSide
    Layout.topMargin: -root.fillTop
    Layout.bottomMargin: -root.fillTop
    leftPadding: root.settingsFillsRow ? root.fillSide : root.horizontalPadding
    rightPadding: root.leftPadding
    topPadding: root.settingsFillsRow ? 0 : root.verticalPadding
    bottomPadding: root.topPadding
    implicitHeight: Math.max(contentItem.implicitHeight + 2 * Appearance.sizes.settingsRowVerticalPadding,
        root.settingsFillsRow ? Appearance.sizes.listRowHeight : 0)
    font.pixelSize: Appearance.font.pixelSize.normal
    colBackgroundHover: root.settingsFillsRow ? root.colBackground
        : Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.hover)
    colBackgroundActive: root.settingsFillsRow ? root.colBackground
        : Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.press)
    focusRingInside: root.settingsFillsRow
    
    onClicked: checked = !checked

    contentItem: RowLayout {
        spacing: Appearance.sizes.settingsRowGap
        OptionalMaterialSymbol {
            id: iconWidget
            Layout.preferredWidth: root.iconSlotWidth
            icon: root.buttonIcon
            opacity: root.enabled ? 1 : 0.4
            iconSize: Appearance.font.pixelSize.larger
        }
        StyledText {
            id: labelWidget
            Layout.fillWidth: true
            Layout.minimumWidth: root.elideLabel ? 0 : -1
            Layout.preferredWidth: root.elideLabel ? 0 : -1
            elide: root.elideLabel ? Text.ElideRight : Text.ElideNone
            wrapMode: root.elideLabel ? Text.NoWrap : Text.Wrap // Onto a second line rather than under the switch
            text: root.text
            font.pixelSize: root.font.pixelSize // Not the whole font: a Control's carries the system's family and no axes
            font.weight: root.font.weight
            color: Tokens.color.onSurface
            opacity: root.enabled ? 1 : 0.4
        }
        StyledSwitch {
            id: switchWidget
            row: root
            down: root.down
            Layout.fillWidth: false
            checked: root.checked
            onClicked: root.clicked()
        }
    }
}

