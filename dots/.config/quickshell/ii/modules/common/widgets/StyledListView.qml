import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls

/**
 * A ListView with animations.
 */
ListView {
    id: root
    spacing: Appearance.sizes.listSpacing
    property real removeOvershoot: 20 // Account for gaps and bouncy animations
    property int dragIndex: -1
    property real dragDistance: 0
    property bool popin: true
    // It fades toward an edge with more past it (EdgeFade), top and bottom, or left and right when it scrolls across.
    // Its layer stays on, rather than coming on as the content outgrows it (or as a binding on `interactive` follows
    // it): switching a layer redraws the whole list at once, a pop on a list whose content grows or animates past its
    // edge. One that never scrolls (a list sized to its content, the dock) turns it off with edgeFade.
    property bool edgeFade: true
    readonly property bool scrollsAcross: root.orientation === ListView.Horizontal
    layer.enabled: root.edgeFade
    layer.effect: EdgeFade {
        target: root
        vertical: !root.scrollsAcross
    }
    property bool animateAppearance: true
    // A script's write to contentY eases there; off, it lands at once.
    property bool smoothScroll: true
    // Accumulated scroll destination so wheel deltas stack while animating
    property real scrollTargetY: 0
    // Where it can scroll from and to: a header sits above 0, and the height of rows not made yet is a guess that moves both
    readonly property real startY: root.originY - root.topMargin
    readonly property real endY: Math.max(root.startY, root.originY + root.contentHeight + root.bottomMargin - root.height)

    property real touchpadScrollFactor: Config?.options.interactions.scrolling.touchpadScrollFactor ?? 100
    property real mouseScrollFactor: Config?.options.interactions.scrolling.mouseScrollFactor ?? 50
    property real mouseScrollDeltaThreshold: Config?.options.interactions.scrolling.mouseScrollDeltaThreshold ?? 120

    function resetDrag() {
        root.dragIndex = -1
        root.dragDistance = 0
    }

    maximumFlickVelocity: 3500
    boundsBehavior: Flickable.DragOverBounds
    ScrollBar.vertical: StyledScrollBar {}

    MouseArea {
        visible: Config?.options.interactions.scrolling.fasterTouchpadScroll
        anchors.fill: parent
        acceptedButtons: Qt.NoButton
        onWheel: function(wheelEvent) {
            const delta = wheelEvent.angleDelta.y / root.mouseScrollDeltaThreshold;
            // The angleDelta.y of a touchpad is usually small and continuous,
            // while that of a mouse wheel is typically in multiples of ±120.
            var scrollFactor = Math.abs(wheelEvent.angleDelta.y) >= root.mouseScrollDeltaThreshold ? root.mouseScrollFactor : root.touchpadScrollFactor;

            const base = scrollAnim.running ? root.scrollTargetY : root.contentY;
            var targetY = Math.max(root.startY, Math.min(base - delta * scrollFactor, root.endY));

            root.scrollTargetY = targetY;
            root.contentY = targetY;
            wheelEvent.accepted = true;
        }
    }

    Behavior on contentY {
        enabled: root.smoothScroll
        NumberAnimation {
            id: scrollAnim
            alwaysRunToEnd: true
            duration: Tokens.motion.scroll.duration
            easing.type: Tokens.motion.scroll.type
            easing.bezierCurve: Tokens.motion.scroll.bezierCurve
        }
    }

    // Keep target synced when not animating (e.g., drag/flick or programmatic changes)
    onContentYChanged: {
        if (!scrollAnim.running) {
            root.scrollTargetY = root.contentY;
        }
    }

    // Off rather than empty when nothing animates: an enabled remove with no animations left the
    // removed delegates on screen (index -1), over the rows that replaced them
    add: Transition {
        enabled: root.animateAppearance
        animations: animateAppearance ? [
            Tokens.motion.standard.defaultEffects.numberAnimation.createObject(this, {
                property: "opacity",
                from: 0,
                to: 1,
            }),
            Tokens.motion.move.numberAnimation.createObject(this, {
                property: "scale",
                from: popin ? 0.97 : 1,
                to: 1,
            }),
        ] : []
    }

    // The rows a row arriving or leaving moves, settling one caught mid-arrival
    addDisplaced: Transition {
        enabled: root.animateAppearance
        animations: animateAppearance ? [
            Tokens.motion.move.numberAnimation.createObject(this, {
                property: "y",
            }),
            Tokens.motion.standard.defaultEffects.numberAnimation.createObject(this, {
                property: "opacity",
                to: 1,
            }),
        ].concat(popin ? [
            Tokens.motion.move.numberAnimation.createObject(this, {
                property: "scale",
                to: 1,
            }),
        ] : []) : []
    }

    // A row taken out slides off to the side as it fades, as the Pixel's dismissed notifications do; with Reduce
    // motion it only fades, where it is
    remove: Transition {
        enabled: root.animateAppearance
        animations: animateAppearance ? (Tokens.motion.reduced ? [] : [
            Tokens.motion.move.numberAnimation.createObject(this, {
                property: "x",
                to: root.width + root.removeOvershoot,
            }),
        ]).concat([
            Tokens.motion.exit.numberAnimation.createObject(this, {
                property: "opacity",
                to: 0,
            })
        ]) : []
    }

    removeDisplaced: Transition {
        enabled: root.animateAppearance
        animations: animateAppearance ? [
            Tokens.motion.move.numberAnimation.createObject(this, {
                property: "y",
            }),
            Tokens.motion.standard.defaultEffects.numberAnimation.createObject(this, {
                property: "opacity",
                to: 1,
            }),
        ].concat(popin ? [
            Tokens.motion.move.numberAnimation.createObject(this, {
                property: "scale",
                to: 1,
            }),
        ] : []) : []
    }
}
