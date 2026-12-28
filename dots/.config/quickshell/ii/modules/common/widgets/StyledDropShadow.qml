import QtQuick
import Qt5Compat.GraphicalEffects
import qs.modules.common
import qs.modules.common.functions

DropShadow {
    required property var target
    source: target
    anchors.fill: source
    radius: Appearance.sizes.dropShadowRadius
    samples: radius * 2 + 1
    color: ColorUtils.applyAlpha(Tokens.color.shadow, 0.3)
    transparentBorder: true
}
