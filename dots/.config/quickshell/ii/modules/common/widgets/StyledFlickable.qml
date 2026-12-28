import QtQuick
import QtQuick.Controls
import qs.modules.common

Flickable {
    id: root
    maximumFlickVelocity: 3500
    boundsBehavior: Flickable.DragOverBounds
    // It fades toward an edge with more past it (EdgeFade), top and bottom, or left and right when it scrolls across.
    // Its layer stays on, rather than coming on as the content outgrows it (or as a binding on `interactive` follows
    // it): switching a layer redraws the whole list at once, a pop on a list whose content grows or animates past its
    // edge. One that never scrolls (a list sized to its content, the dock) turns it off with edgeFade.
    property bool edgeFade: true
    readonly property bool scrollsAcross: root.flickableDirection === Flickable.HorizontalFlick // Said, not guessed from its size, which an animation moves
    layer.enabled: root.edgeFade
    layer.effect: EdgeFade {
        target: root
        vertical: !root.scrollsAcross
    }

    property real touchpadScrollFactor: Config?.options.interactions.scrolling.touchpadScrollFactor ?? 100
    property real mouseScrollFactor: Config?.options.interactions.scrolling.mouseScrollFactor ?? 50
    property real mouseScrollDeltaThreshold: Config?.options.interactions.scrolling.mouseScrollDeltaThreshold ?? 120
    // Accumulated scroll destination so wheel deltas stack while animating
    property real scrollTargetY: 0
    // A script's write to contentY eases there; off, it lands at once.
    property bool smoothScroll: true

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

            const maxY = Math.max(0, root.contentHeight - root.height);
            const base = scrollAnim.running ? root.scrollTargetY : root.contentY;
            var targetY = Math.max(0, Math.min(base - delta * scrollFactor, maxY));

            root.scrollTargetY = targetY;
            root.contentY = targetY;
            wheelEvent.accepted = true;
        }
    }

    Behavior on contentY {
        enabled: root.smoothScroll
        NumberAnimation {
            id: scrollAnim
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

}
