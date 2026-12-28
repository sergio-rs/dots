import qs.modules.common
import QtQuick

// Something that has just appeared coming in from transparent, on Standard's fast effects spring
// (standard.fastEffects): restart() it when the target shows. Reduce motion keeps it, as a fade isn't travel.
NumberAnimation {
    property: "opacity"
    from: 0
    to: 1
    duration: Tokens.motion.standard.fastEffects.duration
    easing.type: Tokens.motion.standard.fastEffects.type
    easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
}
