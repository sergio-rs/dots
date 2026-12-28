import qs.modules.common
import qs.modules.common.widgets
import QtQuick

RippleButton {
    id: root
    property bool active: false

    horizontalPadding: Appearance.sizes.dialogPadding
    verticalPadding: Appearance.sizes.groupRowVerticalPadding

    clip: true
    pointingHandCursor: !active    
    implicitWidth: contentItem.implicitWidth + horizontalPadding * 2
    implicitHeight: contentItem.implicitHeight + verticalPadding * 2
    Behavior on implicitHeight {
        animation: Tokens.motion.move.numberAnimation.createObject(this)
    }

    colBackgroundHover: active ? colBackground : Tokens.stateLayerOver(colBackground, Tokens.color.onSurface, Tokens.state.hover)
    buttonRadius: Tokens.shape.none
}
