import qs.modules.common
import QtQuick

Text {
    id: root
    property bool animateChange: false
    property real animationDistanceX: 0
    property real animationDistanceY: 6

    renderType: Text.NativeRendering
    // As written, unless a caller asks for rich text by name: left to Qt's guess, a title that holds a tag (a pull
    // request's, an invitation's, a file's name) is drawn as markup, and a picture it names is fetched
    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
    property bool shouldUseNumberFont: /^\d+$/.test(root.text)
    property var defaultFont: shouldUseNumberFont ? Appearance.font.family.numbers : Appearance.font.family.main
    // The font's variable axes, but for its optical size and tracking, which follow its size (Appearance.font.keepAtSize)
    property var axes: shouldUseNumberFont ? ({}) : Appearance.font.variableAxes.main

    font {
        hintingPreference: Font.PreferDefaultHinting
        family: defaultFont
        pixelSize: Appearance?.font.pixelSize.small ?? 15
    }
    color: Tokens.color.onBackground
    linkColor: Tokens.color.primary

    component Anim: NumberAnimation {
        property MotionToken motion: Tokens.motion.moveSmall
        target: root
        duration: motion.duration
        easing.type: Easing.BezierSpline
        easing.bezierCurve: motion.bezierCurve
    }

    Component.onCompleted: {
        Appearance.font.keepAtSize(root);
        textAnimationBehavior.originalX = root.x;
        textAnimationBehavior.originalY = root.y;
    }

    // Where this text rests when the slide-in/out below is not mid-flight: what an outside
    // binding (an aligned neighbour's baseline, e.g.) should measure instead of the live x/y,
    // which this same change swings away from `original` and back for the roll.
    readonly property real restingX: textAnimationBehavior.originalX
    readonly property real restingY: textAnimationBehavior.originalY

    Behavior on text {
        id: textAnimationBehavior
        property real originalX: root.x
        property real originalY: root.y
        // A roll is travel: with Reduce motion the new text is there at once, rather than after the old one's fade
        enabled: root.animateChange && !Tokens.motion.reduced

        SequentialAnimation {
            alwaysRunToEnd: true
            ParallelAnimation {
                Anim {
                    property: "x"
                    to: textAnimationBehavior.originalX - root.animationDistanceX
                    motion: Tokens.motion.release
                }
                Anim {
                    property: "y"
                    to: textAnimationBehavior.originalY - root.animationDistanceY
                    motion: Tokens.motion.release
                }
                Anim {
                    property: "opacity"
                    to: 0
                    motion: Tokens.motion.fadeThroughOut
                }
            }
            PropertyAction {} // Tie the text update to this point (we don't want it to happen during the first slide+fade)
            PropertyAction {
                target: root
                property: "x"
                value: textAnimationBehavior.originalX + root.animationDistanceX
            }
            PropertyAction {
                target: root
                property: "y"
                value: textAnimationBehavior.originalY + root.animationDistanceY
            }
            ParallelAnimation {
                Anim {
                    property: "x"
                    to: textAnimationBehavior.originalX
                }
                Anim {
                    property: "y"
                    to: textAnimationBehavior.originalY
                }
                Anim {
                    property: "opacity"
                    to: 1
                    motion: Tokens.motion.fadeThroughIn
                }
            }
        }
    }
}
