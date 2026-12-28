import qs.modules.common
import QtQuick

// One view giving way to another in the same place (Material's fade through): the target fades out
// (Tokens.motion.fadeThroughOut), `swap` changes what it shows, and it fades back in rising `rise` px to its place
// (fadeThroughIn and fadeThroughRise). restart() it when what should show changes after a click; cut() when typing changed it, which
// swaps at once and only fades the next in (FadeIn), as an action from the keyboard doesn't wait on motion.
// Reduce motion keeps the fades and drops the rise. The target carries its offset only while this runs: a transform
// left on at rest takes text off the pixel grid (DESIGN.md).
SequentialAnimation {
    id: root
    required property Item target
    property real rise: 8
    signal swap()

    function cut() {
        root.stop();
        root.swap();
        root.cutIn.restart();
    }
    property FadeIn cutIn: FadeIn {
        target: root.target
    }

    NumberAnimation {
        target: root.target
        property: "opacity"
        to: 0
        duration: Tokens.motion.fadeThroughOut.duration
        easing.type: Tokens.motion.fadeThroughOut.type
        easing.bezierCurve: Tokens.motion.fadeThroughOut.bezierCurve
    }
    ScriptAction {
        script: root.swap()
    }
    ParallelAnimation {
        NumberAnimation {
            target: root.target
            property: "opacity"
            to: 1
            duration: Tokens.motion.fadeThroughIn.duration
            easing.type: Tokens.motion.fadeThroughIn.type
            easing.bezierCurve: Tokens.motion.fadeThroughIn.bezierCurve
        }
        NumberAnimation {
            target: lift
            property: "y"
            from: Tokens.motion.reduced ? 0 : root.rise
            to: 0
            duration: Tokens.motion.fadeThroughRise.duration
            easing.type: Tokens.motion.fadeThroughRise.type
            easing.bezierCurve: Tokens.motion.fadeThroughRise.bezierCurve
        }
    }
    property Translate lift: Translate {}
    onStarted: {
        root.cutIn.stop();
        root.target.transform = [root.lift];
    }
    onStopped: root.target.transform = []
}
