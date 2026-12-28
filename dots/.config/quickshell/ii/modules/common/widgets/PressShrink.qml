import QtQuick
import QtQuick.Templates as T
import qs.modules.common

// The press feedback's shrink (fork.json's appearance.shrinkOnPress, off by default; instant with Reduce motion):
// while `button` is held, its shape (`target`, else its background) pulls in to 0.97 about its centre on
// Tokens.motion.press and springs back on release. Only the shape: a transform on text stops Qt snapping it to pixels and
// thin strokes break, so the label and icon never scale. The transform is there only while pulled in, so at rest
// nothing carries one. RippleButton has one for every button built on it; a TabButton, which a TabBar needs as
// itself, adds its own.
QtObject {
    id: root
    required property T.AbstractButton button
    property Item target: null
    readonly property real pressedScale: 0.97
    readonly property bool active: ForkConfig.options?.appearance?.shrinkOnPress ?? false
    readonly property bool pulledIn: root.button.down && root.active || pressScale.xScale !== 1
    // Read when the press starts, not bound: a button that sets its own background replaces its base's after this
    // object's bindings have run.
    onPulledInChanged: {
        const shape = root.target ?? root.button.background;
        if (!shape)
            return;
        pressScale.origin.x = Math.round(shape.width / 2);
        pressScale.origin.y = Math.round(shape.height / 2);
        shape.transform = root.pulledIn ? [pressScale] : [];
    }
    readonly property Scale pressScale: Scale {
        id: pressScale
        xScale: root.button.down && root.active ? root.pressedScale : 1
        yScale: xScale
        Behavior on xScale {
            id: scaleMotion
            NumberAnimation {
                duration: scaleMotion.targetValue === root.pressedScale ? Tokens.motion.press.duration : Tokens.motion.release.duration // Lets go quicker than it comes; the target, as down's other bindings may not have run yet
                easing.type: Tokens.motion.press.type
                easing.bezierCurve: Tokens.motion.press.bezierCurve
            }
        }
    }
}
