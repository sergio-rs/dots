import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RippleButton {
    id: root
    required property string materialSymbol
    required property bool current
    horizontalPadding: Appearance.sizes.rowPadding

    implicitHeight: 40
    implicitWidth: implicitContentWidth + horizontalPadding * 2
    buttonRadius: height / 2

    // Clear over the toolbar, the bar's indicator under the current tab, and M3's state layer.
    readonly property color colContent: current ? Tokens.color.onSecondaryContainer : Tokens.color.onSurfaceVariant
    colBackground: Tokens.stateLayer(colContent, 0)
    colBackgroundHover: Tokens.stateLayer(colContent, Tokens.state.hover)
    colBackgroundActive: Tokens.stateLayer(colContent, Tokens.state.press)

    contentItem: Row {
        id: contentRow
        anchors.centerIn: parent
        spacing: Appearance.sizes.sectionSpacing

        MaterialSymbol {
            id: icon
            anchors.verticalCenter: parent.verticalCenter
            iconSize: 22
            text: root.materialSymbol
            color: root.colContent
            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }
        StyledText {
            id: label
            anchors.verticalCenter: parent.verticalCenter
            text: root.text
            color: root.colContent
            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }
    }
}
