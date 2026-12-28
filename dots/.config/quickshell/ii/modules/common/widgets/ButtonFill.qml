import QtQuick
import qs.modules.common
import qs.modules.common.functions

// A button's fill (RippleButton, GroupButton), eased as the pills' is (PillState): from the colour on screen to `goal`,
// premultiplied, so a change mid-way turns round and never passes through a mix that is no state. It presses in on
// Tokens.motion.press when `goal` is one of `pressColours`, and every other change, letting go included, fades on
// Tokens.motion.exit; both are colour, so Reduce motion keeps them.
Rectangle {
    id: root
    required property color goal
    property var pressColours: []
    property bool cut: false // Takes `goal` at once: a change that comes from the keyboard (DESIGN.md, "Motion")
    property color from: root.goal
    property color to: root.goal
    property real progress: 1
    property bool ready: false
    Component.onCompleted: root.ready = true // Before this, the fill has no colour of its own yet to ease from
    color: ColorUtils.premultipliedMix(root.from, root.to, root.progress)
    // Chosen by the colour it goes to, not by the button's `down`, whose other bindings may not have run yet
    onGoalChanged: {
        if (!root.ready)
            return;
        if (root.cut) {
            fade.stop();
            root.from = root.to = root.goal;
            root.progress = 1;
            return;
        }
        root.from = root.color;
        root.to = root.goal;
        fade.duration = root.pressColours.some(colour => Qt.colorEqual(colour, root.goal)) ? Tokens.motion.press.settle : Tokens.motion.exit.duration;
        fade.restart();
    }
    NumberAnimation {
        id: fade
        target: root
        property: "progress"
        from: 0
        to: 1
        easing.type: Tokens.motion.press.type
        easing.bezierCurve: Tokens.motion.easeOut
    }
}
