import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property string text
    property bool shown: false
    property real horizontalPadding: Appearance.sizes.tooltipHorizontalPadding
    property real verticalPadding: Appearance.sizes.tooltipVerticalPadding
    property alias font: tooltipTextObject.font
    // A long text wraps, and a very long one is cut: a tooltip can't be scrolled.
    property real maximumWidth: Appearance?.sizes.tooltipMaxWidth ?? 420
    property int maximumLines: 12
    // Its longest line once wrapped, not the width it wraps at, so the box fits it.
    readonly property real textWidth: Math.ceil(tooltipTextObject.contentWidth)
    implicitWidth: root.textWidth + 2 * root.horizontalPadding
    implicitHeight: tooltipTextObject.implicitHeight + 2 * root.verticalPadding

    property bool isVisible: backgroundRectangle.opacity > 0
    // Emil Kowalski's tooltips: the first of a run waits (Tokens.motion.tooltipDelay), so a pointer passing over
    // shows none, then grows and fades in; while one is drawn, or a moment after it went, the next is drawn at once,
    // with no motion. The next one's hover can come before the last one's ends.
    property bool drawn: false
    property bool instant: false
    // False for one shown by its own gesture or timer (a slider's value while it's held), which is drawn at once
    property bool waits: true
    // Under what it's for rather than over it: it grows from its top edge
    property bool below: false
    onShownChanged: root.follow()
    Component.onCompleted: root.follow()
    function follow() {
        delay.stop();
        if (!root.shown) {
            root.drawn = false;
            return;
        }
        root.instant = !root.waits || GlobalStates.tooltipsShown > 0 || Date.now() - GlobalStates.tooltipHiddenAt < 300;
        if (root.instant)
            root.drawn = true;
        else
            delay.restart();
    }
    Timer {
        id: delay
        interval: Tokens.motion.tooltipDelay
        onTriggered: root.drawn = true
    }
    onDrawnChanged: root.drawn ? GlobalStates.tooltipsShown++ : root.wentAway()
    function wentAway() {
        GlobalStates.tooltipsShown = Math.max(0, GlobalStates.tooltipsShown - 1);
        GlobalStates.tooltipHiddenAt = Date.now();
    }
    Component.onDestruction: if (root.drawn) root.wentAway()

    Rectangle {
        id: backgroundRectangle
        anchors {
            bottom: root.bottom
            horizontalCenter: root.horizontalCenter
        }
        color: Tokens.color.inverseSurface
        radius: Tokens.shape.small
        implicitWidth: root.implicitWidth
        implicitHeight: tooltipTextObject.implicitHeight + 2 * root.verticalPadding
        opacity: 0
        transform: Scale { // From the edge by what it's for
            id: grow
            origin.x: backgroundRectangle.width / 2
            origin.y: root.below ? 0 : backgroundRectangle.height
            xScale: 0.96
            yScale: 0.96
        }
        states: State {
            name: "drawn"
            when: root.drawn
            PropertyChanges { target: backgroundRectangle; opacity: 1 }
            PropertyChanges { target: grow; xScale: 1; yScale: 1 }
        }
        transitions: [
            Transition {
                to: "drawn"
                enabled: !root.instant
                NumberAnimation {
                    target: backgroundRectangle
                    property: "opacity"
                    duration: Tokens.motion.tooltipFade.duration
                    easing.type: Tokens.motion.tooltipFade.type
                    easing.bezierCurve: Tokens.motion.tooltipFade.bezierCurve
                }
                NumberAnimation {
                    target: grow
                    properties: "xScale,yScale"
                    duration: Tokens.motion.tooltip.duration
                    easing.type: Tokens.motion.tooltip.type
                    easing.bezierCurve: Tokens.motion.tooltip.bezierCurve
                }
            },
            Transition {
                from: "drawn"
                enabled: !root.instant
                SequentialAnimation {
                    NumberAnimation {
                        target: backgroundRectangle
                        property: "opacity"
                        duration: Tokens.motion.tooltipExit.duration
                        easing.type: Tokens.motion.tooltipExit.type
                        easing.bezierCurve: Tokens.motion.tooltipExit.bezierCurve
                    }
                    PropertyAction {
                        target: grow
                        properties: "xScale,yScale"
                    }
                }
            }
        ]

        StyledText {
            id: tooltipTextObject
            anchors {
                left: parent.left
                leftMargin: root.horizontalPadding
                verticalCenter: parent.verticalCenter
            }
            width: Math.min(Math.ceil(implicitWidth), root.maximumWidth - 2 * root.horizontalPadding)
            text: root.text
            font.pixelSize: Appearance?.font.pixelSize.smaller ?? 14
            font.hintingPreference: Font.PreferNoHinting // Prevent shaky text
            color: Tokens.color.inverseOnSurface
            wrapMode: Text.Wrap
            maximumLineCount: root.maximumLines
            elide: Text.ElideRight
        }
    }   
}

