pragma ComponentBehavior: Bound
import QtQuick
import qs.modules.common
import qs.modules.common.functions

Item {
    id: root

    signal clicked(event: var)
    property alias iconText: fabWidget.iconText
    readonly property alias button: fabWidget // Its hover, press and focus, which the gallery sets
    default property alias fabData: fabWidget.data
    property bool enableShadow: true
    // Nothing to do yet: a solid, quieter button rather than a see-through one
    property bool dimmed: false
    property string tip

    anchors {
        verticalCenter: parent.verticalCenter
    }
    implicitWidth: fabWidget.implicitWidth
    implicitHeight: fabWidget.implicitHeight
    StyledRectangularShadow { // The button's sibling, as a shadow anchors to it
        visible: root.enableShadow
        target: fabWidget
        radius: fabWidget.buttonRadius
    }
    FloatingActionButton {
        id: fabWidget
        Accessible.name: root.tip
        onClicked: e => root.clicked(e)
        baseSize: 48
        colBackground: root.dimmed ? Tokens.color.surfaceContainerHighest : Tokens.color.tertiaryContainer
        colOnBackground: root.dimmed ? Tokens.color.subtext : Tokens.color.onTertiaryContainer
        colBackgroundHover: root.dimmed ? fabWidget.colBackground : ColorUtils.mix(fabWidget.colOnBackground, fabWidget.colBackground, Tokens.state.hover)
        colBackgroundActive: root.dimmed ? fabWidget.colBackground : ColorUtils.mix(fabWidget.colOnBackground, fabWidget.colBackground, Tokens.state.press)
        StyledToolTip {
            extraVisibleCondition: root.tip.length > 0
            text: root.tip
        }
    }
}