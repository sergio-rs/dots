import qs.modules.common
import QtQuick

// How a menu comes and goes (DESIGN.md, Motion), for what is drawn in it: it grows out of what opened it (`origin`, in
// its own box) from 95% as it fades in, and only fades out, quicker. Asked for again on its way out, it turns round
// from where it is; the 95% comes back once it's gone. A window of its own stays up while it's `drawn`.
Item {
    id: root
    property bool shown: false
    property bool instant: false // There at once rather than grown: from the keyboard, or moved from another item
    property point origin
    readonly property bool drawn: root.shown || root.opacity > 0
    visible: root.drawn
    enabled: root.shown // Closed, it takes no keys, though something in it had the focus, nor on its way out
    opacity: 0
    transform: Scale {
        id: grow
        origin.x: root.origin.x
        origin.y: root.origin.y
        xScale: 0.95
        yScale: 0.95
    }
    states: State {
        name: "shown"
        when: root.shown
        PropertyChanges { target: root; opacity: 1 }
        PropertyChanges { target: grow; xScale: 1; yScale: 1 }
    }
    transitions: [
        Transition {
            to: "shown"
            enabled: !root.instant
            NumberAnimation {
                target: root
                property: "opacity"
                duration: Tokens.motion.standard.defaultEffects.duration
                easing.type: Tokens.motion.standard.defaultEffects.type
                easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
            }
            NumberAnimation {
                target: grow
                properties: "xScale,yScale"
                duration: Tokens.motion.enter.duration
                easing.type: Tokens.motion.enter.type
                easing.bezierCurve: Tokens.motion.enter.bezierCurve
            }
        },
        Transition {
            from: "shown"
            SequentialAnimation {
                NumberAnimation {
                    target: root
                    property: "opacity"
                    duration: Tokens.motion.exit.duration
                    easing.type: Tokens.motion.exit.type
                    easing.bezierCurve: Tokens.motion.exit.bezierCurve
                }
                PropertyAction {
                    target: grow
                    properties: "xScale,yScale"
                }
            }
        }
    ]
}
