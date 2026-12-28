import QtQuick
import QtQuick.Effects
import qs.modules.common
import qs.modules.common.functions

RectangularShadow {
    required property var target
    anchors.fill: target
    radius: target.radius
    blur: 0.9 * Appearance.sizes.elevationMargin
    offset: Qt.vector2d(0.0, 1.0)
    spread: 1
    color: ColorUtils.applyAlpha(Tokens.color.shadow, 0.3)
    cached: true
}
