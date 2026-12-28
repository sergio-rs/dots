import QtQuick
import QtQuick.Effects
import qs.modules.common

MultiEffect {
    property color sourceColor: "transparent"

    colorization: 1
    brightness: 1 - sourceColor.hslLightness

    Behavior on colorizationColor {
        animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
    }
}
