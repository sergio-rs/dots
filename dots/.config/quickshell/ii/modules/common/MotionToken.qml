import QtQuick

// One of Tokens.motion's springs, as the bezier and duration a NumberAnimation or ColorAnimation takes:
// `duration: t.duration; easing.type: t.type; easing.bezierCurve: t.bezierCurve`, or for a Behavior
// `animation: t.numberAnimation.createObject(this)`. Reduce motion drops travel and keeps fades and colour (DESIGN.md,
// "Visual language"), so only a spatial token goes to 0.
QtObject {
    id: token
    required property int settle
    required property list<real> bezierCurve
    required property bool spatial
    readonly property int type: Easing.BezierSpline
    readonly property int duration: spatial && Tokens.motion.reduced ? 0 : settle
    readonly property Component numberAnimation: Component {
        NumberAnimation {
            duration: token.duration
            easing.type: token.type
            easing.bezierCurve: token.bezierCurve
        }
    }
    readonly property Component colorAnimation: Component {
        ColorAnimation {
            duration: token.duration
            easing.type: token.type
            easing.bezierCurve: token.bezierCurve
        }
    }
}
